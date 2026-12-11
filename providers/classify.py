#turn any exception from OpenAI SDK to a ProviderError subclass

#status, detail

from openai import APIConnectionError, APITimeoutError

from .errors import (
    AuthError,
    BadRequest,
    ContextTooLong,
    ModelNotFound,
    NetworkError,
    QuotaExceeded,
    RateLimited,
    RequestTooLarge,
    ServerError,
    UnknownProviderError,
)

DAILY = ("per day", "per-day", "perday", "insufficient_quota")   # Groq "tokens per day", Gemini "PerDay"
CONTEXT = ("context_length_exceeded", "context length", "maximum context", "context window")

def retry_after(exc):
    #the time to retry the request in if it is provided by the provider
    response = getattr(exc, "response", None)
    value = response.headers.get("retry-after") if response is not None else None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def classify_error(exc):
    #each exc has a status_code, message

    detail = str(getattr(exc, "message", exc))[:800]

    #no status_code--> request didnt go through
    if isinstance(exc, APITimeoutError):
        return NetworkError(f"timed out: {detail}")

    if isinstance(exc, APIConnectionError):
        return NetworkError(detail)

    status = getattr(exc, "status_code", None)
    text = (str(exc) + "" + str(getattr(exc, "code", "") or " ")).lower()

    #check the status codes and code
    if status in (401, 403) or (status == 400 and "api key" in text):     # Gemini: 400 for a bad key
        return AuthError(detail, status)
    if status == 402 or (status == 429 and any(d in text for d in DAILY)):
        return QuotaExceeded(detail, status)
    if status == 429:
        return RateLimited(detail, status, retry_after(exc))
    if status == 413:
        return RequestTooLarge(detail, status)
    if status == 400 and any(c in text for c in CONTEXT):
        return ContextTooLong(detail, status)
    if status == 404 or "model_not_found" in text:
        return ModelNotFound(detail, status)
    if status is not None and 400 <= status < 500 and status not in (408, 409):
        return BadRequest(detail, status)
    if status in (408, 409) or (status is not None and status >= 500):
        return ServerError(detail, status, retry_after(exc))

    return UnknownProviderError(detail, status)
    