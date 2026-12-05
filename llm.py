import json
import logging
import os
import time
from uuid import uuid4

import providers
from agent_config import CONTEXT_BUDGET, DATA_DIR
from context import CLEARED, fit_to_budget
from events.event_log import EventLog
from events.types import ActionEvent, MessageEvent, ObservationEvent
from tool_profiles import TOOL_PROFILES
from tools import (
    EDIT_TOOL,
    GREP_TOOL,
    LIST_TOOL,
    READ_TOOL,
    SHELL_TOOL,
    TODO_TOOL,
    WRITE_TOOL,
)

logger = logging.getLogger(__name__)

MAX_STEPS = 20
#.get: importing llm must work without a model set (tests, CI). agent.py's
#providers.check_model() stops the real run with a clear message if it is empty.
MODEL_NAME = os.environ.get("GEMINI_MODEL_NAME", "")

TOOLS = [READ_TOOL, LIST_TOOL, WRITE_TOOL, SHELL_TOOL, EDIT_TOOL, TODO_TOOL, GREP_TOOL]


class RequestTooLarge(Exception):
    """when a request is too large for the model, it has to be made smaller first
    
    Retrying the same request is pointless, so this RequestTooLarge Exception is raised, instead of feeding the error back to the model
    """

    def __init__(self, kind, detail):
        super().__init__(f"{kind} : {detail}")
        self.kind = kind #rate_limit_tokens or context_length
        self.detail = detail


class RepeatedRejection(Exception):
    """The API rejected the same malformed tool call twice in a row
    
    Feeding the error back didnt help so retrying would only repeat it. The turn is stopped instead of using up MAX_STEPS"""


def get_tools_for_profile(profile):
    if profile not in TOOL_PROFILES:
        raise ValueError(f"Unknown tool profile: {profile}")

    allowed = TOOL_PROFILES[profile]

    return [
        tool for tool in TOOLS
        if tool["function"]["name"] in allowed
    ]


def fix_tool_name(name, available_functions):
    """"repo_browser.list_dir" -> "list_dir" when the part after the last dot is a real tool.

    gpt-oss sometimes puts a made-up prefix in front of a real tool name, usually
    right after a search that found nothing. Anything else is returned unchanged
    (a truly unknown name still gets the "unknown tool" error). The fixed name goes
    through the same profile check and permission gate as any other call.
    """
    if name in available_functions or "." not in name:
        return name
    short = name.rsplit(".", 1)[1]
    return short if short in available_functions else name


def too_large_kind(exc):
    """Why the request is too big or None if it'ssome other error"""

    if isinstance(exc, providers.ContextWindowExceededError):
        return "context_length"
    

    status = getattr(exc, "status_code", None)
    code = getattr(exc, "code", None)
    text = str(getattr(exc, "message", exc)).lower()

    #413 : one:request is bigger thatn per-minute token limit (Groq)
    #litellm reports it as a 429 RateLimitError, so check the message too
    if status == 413 or providers.is_request_too_large(exc):
       return "rate_limit_tokens"

   #400: messages list doens't fit in the models' context window
    if status == 400 and (code == "context_length_exceeded" or "context length" in text or "maximum context" in text):
       return "context_length"

    return None
   

def call_llm(messages: list, available_functions: dict,
             event_log: EventLog, session_id: str, tool_profile:str, gate, turn_start=None) -> str:
    """Run the model until it answers, executing tool calls along the way.

    Malformed calls are reported back to the model as tool results instead of
    crashing the turn. An API-level 400 (the provider rejects a bad tool call
    before returning it) is also fed back so the model can correct and retry.
    """

    allowed_tools = TOOL_PROFILES[tool_profile]
    selected_tools = get_tools_for_profile(tool_profile)

    last_rejection = None

    for step in range(MAX_STEPS):

        #calculate if inside budget
        to_send, estimate = fit_to_budget(messages, selected_tools, CONTEXT_BUDGET, turn_start)

        if estimate > CONTEXT_BUDGET:
            raise RequestTooLarge(
                "context_length",
                f"about {estimate} tokens after trimming; budget is {CONTEXT_BUDGET}"
            )

        cleared = sum(1 for m in to_send if m.get("content") == CLEARED)
        dropped = len(messages) - len(to_send)

        if dropped or cleared:
            logger.info("TRIM dropped %d old messages, cleared %d tool outputs, (~%d tokens sent)", dropped, cleared, estimate)
        
        try:
            response = providers.complete(
                model=MODEL_NAME,
                messages=to_send,
                tools=selected_tools,
            )
        except Exception as exc:
            # The whole completion was rejected, so there is no message to
            # append and no tool call to answer. Give the model the reason and
            # let it try again; MAX_STEPS bounds the retries.
            detail = getattr(exc, "message", str(exc))[:800]

            #if req too large, retrying the same req can never work
            kind = too_large_kind(exc)
            if kind:
                logger.warning("Request too large (%s, step %d): %s", kind, step, detail)
                raise RequestTooLarge(kind, detail) from exc

            #401, 429, 5xx: agent.py handles these:
            if not isinstance(exc, providers.BadRequestError):
                raise

            #400 about the models' tool calls
            logger.warning("API rejected the request (step %d): %s", step, detail)

            if detail == last_rejection:
                raise RepeatedRejection(detail) from exc

            last_rejection = detail

            messages.append({
                "role": "user",
                "content": (
                    "Your previous response was rejected before any tool ran:\n"
                    f"{detail}\n"
                    "Call one of the declared tools with every required argument "
                    "present and correctly typed, then try again."
                ),
            })
            continue

        last_rejection = None

        logger.info(
            "MODEL call: model=%s estimated = %d prompt_tokens = %d completion_tokens = %d",
            MODEL_NAME,          # the name actually sent (line 131), not the one agent.py prints
            estimate,
            response.usage.prompt_tokens,
            response.usage.completion_tokens,
        )

        msg = response.choices[0].message
        response_id = uuid4().hex

        if msg.content or not msg.tool_calls:
            event_log.append(MessageEvent(
                response_id=response_id,
                content=msg.content or "",
                source="agent",
                type="message",
            ), project_dir=DATA_DIR, session_id=session_id)

        if not msg.tool_calls:
            return msg.content or ""

        # Assistant message carrying the tool_calls, required by the API.
        # Prefixed tool names are fixed here too, so the history shows the tool that ran.
        assistant = msg.model_dump(exclude_none=True)
        for call in assistant.get("tool_calls", []):
            call["function"]["name"] = fix_tool_name(call["function"]["name"], available_functions)
        messages.append(assistant)

        for tool_call in msg.tool_calls:
            started = time.monotonic()
            name = fix_tool_name(tool_call.function.name, available_functions)
            if name != tool_call.function.name:
                logger.info("TOOL name fixed: %s -> %s", tool_call.function.name, name)
            raw_args = tool_call.function.arguments

            try:
                args = json.loads(raw_args)
            except (json.JSONDecodeError, TypeError):
                args = None

            # Log the action first, even when the call is malformed, so the
            # event log keeps a faithful record of what the model attempted.
            action_event = event_log.append(ActionEvent(
                source="agent",
                type="action",
                response_id=response_id,
                tool_name=name,
                tool_call_id=tool_call.id,
                arguments=args if isinstance(args, dict) else {},
            ), project_dir=DATA_DIR, session_id=session_id)

            if not isinstance(args, dict):
                result = (
                    "error: tool arguments must be a JSON object; got "
                    f"{raw_args!r}"
                )
            elif name not in available_functions:
                result = f"error: unknown tool '{name}'."
            elif name not in allowed_tools:
                result = (
                    f"error: tool '{name}' is not available "
                    f"under the current {tool_profile} profile."
                )
            else:
                verdict = gate.check(name, args) #function name and args

                #if tool call is not allowed return the message else call the tool
                if not verdict.allowed:
                    result = verdict.message
                else:
                    try:
                        result = str(available_functions[name](**args))
                    except Exception as e:
                        logger.exception("TOOL %s failed", name)
                        result = f"error: {type(e).__name__}: {e}"

            ok = not result.startswith("error")
            if name == "run_shell":
                ok = ok and result.startswith("exit=0")
            # logger.info(
            #     "TOOL = %s args = %s ok = %s result = %s",
            #     name, args, ok, result[:300],
            # )

            logger.info("TOOL name=%s call_id=%s ok=%s result_chars=%s ms=%d", name, tool_call.id, ok, len(result), (time.monotonic() - started)* 1000)

            # Every tool_call must get a matching tool result message.
            event_log.append(ObservationEvent(
                source="environment",
                type="observation",
                action_id=action_event.id,
                tool_call_id=tool_call.id,
                tool_name=name,
                content=result,
            ), project_dir=DATA_DIR, session_id=session_id)
            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": result,
            })

    raise RuntimeError(f"Agent hit {MAX_STEPS}-iteration limit")
