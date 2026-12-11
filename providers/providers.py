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


# provider -> (env var with the key, env var with the base URL, default URL if that var is unset)
PROVIDERS = {
    "gemini":     ("GEMINI_API_KEY",     "GEMINI_BASE_URL",     BASE_URL),
    "groq":       ("GROQ_API_KEY",       "GROQ_BASE_URL",       "https://api.groq.com/openai/v1"),
    "openrouter": ("OPENROUTER_API_KEY", "OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
    "ollama":     ("OLLAMA_API_KEY",     "OLLAMA_BASE_URL",     None),
}


def provider_for(model):
    """Which provider serves this model name. None if the name matches no rule."""
    if "gemini" in model:
        return "gemini"
    if model.startswith("openai/"):
        return "groq"
    if model.startswith("qwen/"):
        return "ollama"
    if model.startswith("nvidia/"):
        return "openrouter"
    return None


def provider_settings(model):
    """Return (api_key_name, base_url) for this model, read from .env.

    api_key_name is the NAME of the env var (e.g. "GEMINI_API_KEY"), not the key.
    Raises ValueError if the model matches no provider or has no base URL.
    """
    provider = provider_for(model)
    if provider is None:
        raise ValueError(f"no provider known for model {model!r}")

    key_name, url_name, default_url = PROVIDERS[provider]
    base_url = os.environ.get(url_name) or default_url
    if not base_url:
        raise ValueError(f"model {model!r} needs {url_name} in .env")
    return key_name, base_url


_clients = {}   # one client per (key name, base URL), made on first use

def get_client(model):
    """The OpenAI-compatible client for this model's provider (importing needs no key)."""
    key_name, base_url = provider_settings(model)
    if (key_name, base_url) not in _clients:
        _clients[(key_name, base_url)] = OpenAI(
            api_key=os.environ[key_name],
            base_url=base_url,
            max_retries=MAX_RETRIES,
            timeout=TIMEOUT,
        )
    return _clients[(key_name, base_url)]


def check_model(model: str):
    """Fail early, with a clear message, if the model name or key is missing."""
    if not model:
        raise SystemExit("MODEL_NAME is empty. Set it in .env")
    try:
        key_name, _ = provider_settings(model)
    except ValueError as exc:
        raise SystemExit(str(exc))
    if not os.environ.get(key_name):
        raise SystemExit(f"Model {model!r} needs {key_name} in .env")
    

def complete(model: str, messages: list, tools: list):
    """One chat completion. Retries are done by the SDK (it logs each one)."""

    #a normal attempt and another attempt in case retryable
    for attempt in range(2):
        try:
            return get_client(model).chat.completions.create(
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
