"""The one place that talks to the model provider.

llm.py and agent.py only use the names below: complete(), check_model(),
is_request_too_large() and the error classes. To change provider, change
this file only.

Now: Groq through the OpenAI SDK (Groq's API is OpenAI-compatible). The LiteLLM
version is kept, commented out, at the bottom of this file.
"""
import logging
import os
import time

from openai import OpenAI

from .classify import classify_error
from .errors import ModelNotFound

BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
MAX_RETRIES = 4        # the SDK retries 429, 5xx and lost connections itself, with backoff
TIMEOUT = 120.0
MAX_WAIT = 60.0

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

def complete(model: str, messages: list, tools: list):
    """One chat completion. Retries are done by the SDK (it logs each one)."""

    #a normal attempt and another attempt in case retryable
    for attempt in range(2):
        try:
            return get_client().chat.completions.create(
                model=model,
                messages=messages,
                tools=tools,
            )
        except Exception as exc:
            error = classify_error(exc) 
            
            wait = error.retry_after

            if attempt == 0 and error.retryable and wait and wait <= MAX_WAIT:
                logger.warning("%s, waiting %.0fs then retrying once", type(error).__name__, wait)

                time.sleep(wait)
                continue
            raise error from exc
