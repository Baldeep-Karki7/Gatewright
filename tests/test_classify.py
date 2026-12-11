"""classify_error: every provider error becomes one ProviderError subclass.

The errors are built the way the OpenAI SDK raises them (its own
_make_status_error), with message texts taken from real Groq and Gemini runs.
complete() is tested with a fake client, so nothing here touches the network.

Run from the repo root: venv/bin/python -m pytest tests/test_classify.py -v
"""
import httpx
import openai
import pytest

import providers
import providers.providers as client_module
from providers import classify_error

URL = "https://api.example.com/v1/chat/completions"


def api_error(status, message, code=None, headers=None):
    """The exception the OpenAI SDK raises for this HTTP response."""
    body = {"error": {"message": message, "code": code}}
    response = httpx.Response(status, request=httpx.Request("POST", URL),
                              json=body, headers=headers or {})
    sdk = openai.OpenAI(api_key="dummy", base_url="https://api.example.com/v1")
    return sdk._make_status_error(f"Error code: {status} - {body}", body=body, response=response)


# ---------- each error becomes the right class -------------------------------

@pytest.mark.parametrize("name, exc, expected", [
    ("401 bad key",
     api_error(401, "Invalid API Key", "invalid_api_key"), providers.AuthError),
    ("403 no permission",
     api_error(403, "Permission denied"), providers.AuthError),
    ("Gemini: a bad key is a 400",
     api_error(400, "API key not valid. Please pass a valid API key."), providers.AuthError),
    ("402 no credit",
     api_error(402, "Insufficient credits"), providers.QuotaExceeded),
    ("Groq daily tokens",
     api_error(429, "Rate limit reached on tokens per day (TPD): Limit 200000"), providers.QuotaExceeded),
    ("Gemini daily requests",
     api_error(429, "Quota exceeded for metric: GenerateRequestsPerDayPerProjectPerModel-FreeTier"),
     providers.QuotaExceeded),
    ("Gemini per-minute (says quota, but not per day)",
     api_error(429, "Quota exceeded for metric: GenerateRequestsPerMinutePerProjectPerModel-FreeTier"),
     providers.RateLimited),
    ("Groq per-minute",
     api_error(429, "Rate limit reached on tokens per minute (TPM)", "rate_limit_exceeded"),
     providers.RateLimited),
    ("Groq 413: bigger than the per-minute cap",
     api_error(413, "Request too large for model on tokens per minute (TPM): Limit 8000, Requested 15513"),
     providers.RequestTooLarge),
    ("400 context, by message",
     api_error(400, "This model's maximum context length is 131072 tokens."), providers.ContextTooLong),
    ("400 context, by code only",
     api_error(400, "Request rejected.", "context_length_exceeded"), providers.ContextTooLong),
    ("404 model",
     api_error(404, "The model `gemini-3.5-flash-lte` does not exist"), providers.ModelNotFound),
    ("400 model_not_found code",
     api_error(400, "Unknown model", "model_not_found"), providers.ModelNotFound),
    ("400 bad tool call",
     api_error(400, "tool call validation failed: missing 'file_name'", "tool_use_failed"),
     providers.BadRequest),
    ("422 is a bad request too",
     api_error(422, "Unprocessable entity"), providers.BadRequest),
    ("500", api_error(500, "Internal server error"), providers.ServerError),
    ("503 overloaded", api_error(503, "The model is overloaded"), providers.ServerError),
    ("408 timeout from the server", api_error(408, "Request timeout"), providers.ServerError),
    ("timeout", openai.APITimeoutError(request=httpx.Request("POST", URL)), providers.NetworkError),
    ("lost connection", openai.APIConnectionError(request=httpx.Request("POST", URL)), providers.NetworkError),
    ("not an API error at all", KeyError("oops"), providers.UnknownProviderError),
])
def test_each_error_becomes_the_right_class(name, exc, expected):
    assert type(classify_error(exc)) is expected, name


# ---------- what the error carries -------------------------------------------

def test_every_class_is_a_provider_error():
    for exc in [api_error(401, "x"), api_error(429, "x"), api_error(500, "x"), KeyError("x")]:
        assert isinstance(classify_error(exc), providers.ProviderError)


def test_status_and_detail_are_kept():
    error = classify_error(api_error(413, "Request too large"))

    assert error.status == 413
    assert "Request too large" in error.detail
    assert str(error) == error.detail, "the log line shows the message, not a tuple"


def test_a_long_message_is_cut_to_800_chars():
    error = classify_error(api_error(400, "x" * 5000))

    assert len(error.detail) <= 800


def test_retry_after_is_read_from_the_header():
    error = classify_error(api_error(429, "slow down", headers={"retry-after": "12"}))

    assert error.retry_after == 12.0


def test_no_header_means_no_retry_after():
    assert classify_error(api_error(429, "slow down")).retry_after is None


def test_a_header_that_is_not_a_number_is_ignored():
    """retry-after may also be an HTTP date; we only use seconds."""
    error = classify_error(api_error(429, "slow down",
                                     headers={"retry-after": "Wed, 21 Oct 2026 07:28:00 GMT"}))

    assert error.retry_after is None


def test_only_waitable_errors_are_retryable():
    assert classify_error(api_error(429, "slow down")).retryable
    assert not classify_error(api_error(429, "tokens per day")).retryable
    assert not classify_error(api_error(401, "bad key")).retryable
    assert not classify_error(api_error(404, "no model")).retryable
    assert not classify_error(api_error(400, "bad tool call")).retryable


# ---------- complete(): classify, wait once, raise ---------------------------

class FakeClient:
    """Stands in for the OpenAI client: raises the scripted errors, then answers."""
    def __init__(self, *script):
        self.script = list(script)
        self.calls = 0
        self.chat = self
        self.completions = self

    def create(self, **kwargs):
        self.calls += 1
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


@pytest.fixture
def slept(monkeypatch):
    """Record time.sleep calls instead of sleeping."""
    calls = []
    monkeypatch.setattr(client_module.time, "sleep", calls.append)
    return calls


def use_client(monkeypatch, client):
    monkeypatch.setattr(client_module, "get_client", lambda model: client)


def test_complete_raises_the_classified_error_with_the_original_as_cause(monkeypatch, slept):
    original = api_error(401, "Invalid API Key")
    use_client(monkeypatch, FakeClient(original))

    with pytest.raises(providers.AuthError) as info:
        providers.complete("m", [], [])

    assert info.value.__cause__ is original, "raise ... from exc keeps the SDK error for the logs"
    assert slept == []


def test_complete_waits_retry_after_then_retries_once(monkeypatch, slept):
    client = FakeClient(api_error(429, "slow down", headers={"retry-after": "3"}), "answer")
    use_client(monkeypatch, client)

    assert providers.complete("m", [], []) == "answer"
    assert slept == [3.0], "waits what the provider asked, not MAX_WAIT"
    assert client.calls == 2


def test_complete_retries_only_once(monkeypatch, slept):
    limited = lambda: api_error(429, "slow down", headers={"retry-after": "3"})
    client = FakeClient(limited(), limited(), "never reached")
    use_client(monkeypatch, client)

    with pytest.raises(providers.RateLimited):
        providers.complete("m", [], [])
    assert client.calls == 2
    assert slept == [3.0]


def test_complete_does_not_wait_longer_than_max_wait(monkeypatch, slept):
    too_long = str(client_module.MAX_WAIT + 1)
    client = FakeClient(api_error(429, "slow down", headers={"retry-after": too_long}))
    use_client(monkeypatch, client)

    with pytest.raises(providers.RateLimited):
        providers.complete("m", [], [])
    assert slept == [] and client.calls == 1


def test_complete_does_not_retry_without_retry_after(monkeypatch, slept):
    client = FakeClient(api_error(429, "slow down"))
    use_client(monkeypatch, client)

    with pytest.raises(providers.RateLimited):
        providers.complete("m", [], [])
    assert slept == [] and client.calls == 1


def test_complete_never_retries_a_daily_quota(monkeypatch, slept):
    client = FakeClient(api_error(429, "tokens per day", headers={"retry-after": "3"}))
    use_client(monkeypatch, client)

    with pytest.raises(providers.QuotaExceeded):
        providers.complete("m", [], [])
    assert slept == [] and client.calls == 1
