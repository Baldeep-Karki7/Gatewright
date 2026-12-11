import json
import logging

import providers
from .config import EXTRACT_PROMPT, USER_TEMPLATE, SUMMARIZER_MODEL_NAME

logger = logging.getLogger(__name__)

def short(value, limit):
    """One line, at most `limit` characters."""
    text = " ".join(str(value).split())          # newlines and runs of spaces → single spaces
    return text if len(text) <= limit else text[:limit] + "..."


def session_summary(events, max_chars=6000, answer_chars=500, arg_chars=100):
    """Turn a session's events into a short text for the memory model.

    Keeps user messages, the agent's answers and the tool calls.
    Drops tool outputs, which are large and not needed.
    """
    lines = []
    for e in events:
        if e.type == "message" and e.source == "user":
            lines.append(f"USER: {short(e.content, max_chars)}")
        elif e.type == "message":
            lines.append(f"AGENT: {short(e.content, answer_chars)}")
        elif e.type == "action":
            args = " ".join(f"{k}={short(v, arg_chars)}" for k, v in (e.arguments or {}).items())
            lines.append(f"TOOL: {e.tool_name} {args}".rstrip())
        # observations, todos and turn_aborted are skipped

    text = "\n".join(lines)
    if len(text) > max_chars:
        text = "...(earlier turns cut)\n" + text[-max_chars:]   # keep the most recent part
    return text



def extract_facts(summary, old_facts):
    #call the model

    #messages to send come from session_summary(str) and old_facts is list, 
    
    facts_text = "\n".join(f"- {f}" for f in old_facts) or "(none)"
    user = USER_TEMPLATE.format(facts=facts_text, summary=summary)

    to_send = [
        {"role": "system", "content": EXTRACT_PROMPT},
        {"role": "user", "content": user},
    ]


    try:
        response = providers.complete(
            model = SUMMARIZER_MODEL_NAME,
            messages= to_send,
            tools = None
        )
    except providers.ProviderError as exc:
        #all errors are handled by this block
        logger.warning("memory: model call failed, %s: %s", type(exc).__name__, exc.detail)
        return None


    text = ""
    try:
        text = response.choices[0].message.content or ""

        text = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```")

        facts = json.loads(text)["facts"]
    except (json.JSONDecodeError, KeyError, TypeError, IndexError):
        logger.warning("memory: bad reply from the model: %r", text[:200])
        return None

    if not isinstance(facts, list):
        return None

    return [str(f) for f in facts]