import logging
import litellm
import time
from litellm import (
    APIConnectionError,
    AuthenticationError,
    BadRequestError,
    ContextWindowExceededError,
    RateLimitError,
    Timeout,
    InternalServerError,
)

MAX_RETRIES = 4
TIMEOUT = 120.0

logger = logging.getLogger(__name__)

RETRYABLE = (RateLimitError, APIConnectionError, Timeout, InternalServerError)

litellm.suppress_debug_info = True
logging.getLogger("LiteLLM").setLevel(logging.WARNING)


def is_request_too_large(exc):
    """True if one request is bigger than the per-minute token limit (Groq's 413).

    litellm turns that 413 into a RateLimitError with status 429, so only
    Groq's original message still tells it apart from a normal rate limit.
    Waiting doesn't help: the same request is just as big after the wait.
    """
    return (isinstance(exc, RateLimitError)
            and "request too large" in str(getattr(exc, "message", exc)).lower())


def complete(model: str, messages: str, tools: list):

    for attempt in range(MAX_RETRIES + 1):
        try:
            return litellm.completion(
                model = model,
                messages = messages,
                tools = tools,
                num_retries = 0,
                timeout = TIMEOUT
            )
        except RETRYABLE as exc:
            if attempt == MAX_RETRIES or is_request_too_large(exc):
                raise
            wait = 2 ** (attempt + 1)
            logger.warning("Retrying in %ds after %s", wait, type(exc).__name__)
            time.sleep(wait)