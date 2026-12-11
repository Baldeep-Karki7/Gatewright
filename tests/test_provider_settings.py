"""providers/providers.py: which key and URL a model name uses.

What is tested:
  - each model name goes to the right provider, key name and default URL
  - a <PROVIDER>_BASE_URL in .env replaces the default URL
  - an unknown model, or Ollama without a URL, gives a clear error
  - check_model stops the harness when the model's key is missing
  - get_client makes one client per provider and reuses it

Only env var NAMES are used; fake key values are set for the test and removed after.
Run from the repo root: venv/bin/python -m pytest tests/test_provider_settings.py -v
"""
import pytest

import providers.providers as p

URL_VARS = ["GEMINI_BASE_URL", "GROQ_BASE_URL", "OPENROUTER_BASE_URL", "OLLAMA_BASE_URL"]


@pytest.fixture(autouse=True)
def no_urls_in_env(monkeypatch):
    """Start every test with no base URLs set, so the defaults are what we see."""
    for name in URL_VARS:
        monkeypatch.delenv(name, raising=False)


# ---------- provider_settings -------------------------------------------------

@pytest.mark.parametrize("model, key_name, url", [
    ("gemini-2.5-flash",      "GEMINI_API_KEY",     p.BASE_URL),
    ("openai/gpt-oss-20b",    "GROQ_API_KEY",       "https://api.groq.com/openai/v1"),
    ("nvidia/nemotron-nano",  "OPENROUTER_API_KEY", "https://openrouter.ai/api/v1"),
])
def test_each_model_gets_its_key_name_and_default_url(model, key_name, url):
    assert p.provider_settings(model) == (key_name, url)


def test_a_base_url_in_env_replaces_the_default(monkeypatch):
    monkeypatch.setenv("GROQ_BASE_URL", "https://my-proxy.example/v1")

    assert p.provider_settings("openai/gpt-oss-20b") == ("GROQ_API_KEY", "https://my-proxy.example/v1")


def test_an_unknown_model_raises():
    with pytest.raises(ValueError, match="no provider known"):
        p.provider_settings("made-up-model")


def test_ollama_needs_a_base_url():
    with pytest.raises(ValueError, match="OLLAMA_BASE_URL"):
        p.provider_settings("qwen/qwen3-8b")


def test_ollama_works_once_the_url_is_set(monkeypatch):
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")

    assert p.provider_settings("qwen/qwen3-8b") == ("OLLAMA_API_KEY", "http://localhost:11434/v1")


# ---------- check_model -------------------------------------------------------

def test_check_model_stops_on_an_empty_name():
    with pytest.raises(SystemExit):
        p.check_model("")


def test_check_model_stops_on_an_unknown_model():
    with pytest.raises(SystemExit, match="no provider known"):
        p.check_model("made-up-model")


def test_check_model_names_the_missing_key(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)

    with pytest.raises(SystemExit, match="GROQ_API_KEY"):
        p.check_model("openai/gpt-oss-20b")


def test_check_model_passes_when_the_key_is_set(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "fake-key")

    p.check_model("openai/gpt-oss-20b")       # no SystemExit


# ---------- get_client --------------------------------------------------------

@pytest.fixture
def fake_keys(monkeypatch):
    """Fake keys and an empty client cache (making a client sends no request)."""
    monkeypatch.setenv("GEMINI_API_KEY", "fake-gemini-key")
    monkeypatch.setenv("GROQ_API_KEY", "fake-groq-key")
    monkeypatch.setattr(p, "_clients", {})


def test_the_same_provider_reuses_one_client(fake_keys):
    assert p.get_client("openai/gpt-oss-20b") is p.get_client("openai/gpt-oss-120b")


def test_each_provider_gets_its_own_client(fake_keys):
    gemini = p.get_client("gemini-2.5-flash")
    groq = p.get_client("openai/gpt-oss-20b")

    assert gemini is not groq
    assert str(groq.base_url).startswith("https://api.groq.com")
