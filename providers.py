"""The one place that talks to the model provider.

llm.py and agent.py only use the names below: complete(), check_model(),
is_request_too_large() and the error classes. To change provider, change
this file only.

Now: Groq through the OpenAI SDK (Groq's API is OpenAI-compatible). The LiteLLM
version is kept, commented out, at the bottom of this file.
"""
import logging
import os

from openai import (
    APIConnectionError,
    AuthenticationError,
    BadRequestError,
    InternalServerError,
    OpenAI,
    RateLimitError,
)
from openai import APITimeoutError as Timeout  # same name the LiteLLM version used

BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
MAX_RETRIES = 4        # the SDK retries 429, 5xx and lost connections itself, with backoff
TIMEOUT = 120.0

logger = logging.getLogger(__name__)

class ContextWindowExceededError(Exception):
    """Kept so llm.py's isinstance check still works.

    The OpenAI SDK has no such class: a too-long conversation comes back as a
    400 BadRequestError, which llm.too_large_kind() recognizes by its code/message.
    So this is never raised.
    """


_client = None


def get_client():
    """One OpenAI client for Groq, made on first use (so importing needs no key)."""
    global _client
    if _client is None:
        _client = OpenAI(
            api_key=os.environ["GEMINI_API_KEY"],
            base_url=BASE_URL,
            max_retries=MAX_RETRIES,
            timeout=TIMEOUT,
        )
    return _client


# def groq_model(model: str) -> str:
#     """LiteLLM needs "groq/openai/gpt-oss-20b"; Groq's own API wants "openai/gpt-oss-20b"."""
#     return model.removeprefix("groq/")


def check_model(model: str):
    """Fail early, with a clear message, if the model name or key is missing."""
    if not model:
        raise SystemExit("MODEL_NAME is empty. Set it in .env")
    if not os.environ.get("OPENROUTER_API_KEY"):
        raise SystemExit(f"Model {model!r} needs OPENROUTER_API_KEY in .env")


def is_request_too_large(exc):
    """True if one request is bigger than the per-minute token limit (Groq's 413).

    The OpenAI SDK keeps Groq's status code, so the 413 is just a 413.
    Waiting doesn't help: the same request is just as big after the wait.
    """
    return getattr(exc, "status_code", None) == 413


def complete(model: str, messages: list, tools: list):
    """One chat completion. Retries are done by the SDK (it logs each one)."""
    return get_client().chat.completions.create(
        model=model,
        messages=messages,
        tools=tools,
    )


# ---------------------------------------------------------------------------
# The LiteLLM version, kept for later (commented out, not used):
# ---------------------------------------------------------------------------
# import logging
# import litellm
# import time
# from litellm import (
#     APIConnectionError,
#     AuthenticationError,
#     BadRequestError,
#     ContextWindowExceededError,
#     RateLimitError,
#     Timeout,
#     InternalServerError,
# )
#
# MAX_RETRIES = 4
# TIMEOUT = 120.0
#
# logger = logging.getLogger(__name__)
#
# RETRYABLE = (RateLimitError, APIConnectionError, Timeout, InternalServerError)
#
# litellm.suppress_debug_info = True
# logging.getLogger("LiteLLM").setLevel(logging.WARNING)
#
#
# def check_model(model:str):
#     try:
#         _, provider, _, _ = litellm.get_llm_provider(model)
#     except Exception:
#         raise SystemExit(
#             f"Unknown model {model!r}. Check the model name"
#         )
#     env = litellm.validate_environment(model = model)
#     if not env["keys_in_environment"]:
#         missing = ", ".join(env["missing_keys"])
#         raise SystemExit(f"Model {model!r} needs {missing} in .env")
#
# def is_request_too_large(exc):
#     """True if one request is bigger than the per-minute token limit (Groq's 413).
#
#     litellm turns that 413 into a RateLimitError with status 429, so only
#     Groq's original message still tells it apart from a normal rate limit.
#     Waiting doesn't help: the same request is just as big after the wait.
#     """
#     return (isinstance(exc, RateLimitError)
#             and "request too large" in str(getattr(exc, "message", exc)).lower())
#
#
# def complete(model: str, messages: str, tools: list):
#
#     for attempt in range(MAX_RETRIES + 1):
#         try:
#             return litellm.completion(
#                 model = model,
#                 messages = messages,
#                 tools = tools,
#                 num_retries = 0,
#                 timeout = TIMEOUT
#             )
#         except RETRYABLE as exc:
#             if attempt == MAX_RETRIES or is_request_too_large(exc):
#                 raise
#             wait = 2 ** (attempt + 1)
#             logger.warning("Retrying in %ds after %s", wait, type(exc).__name__)
#             time.sleep(wait)
