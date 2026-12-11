# Project memory

- Tests run with: venv/bin/python -m pytest -q (from the repo root)
- The provider is Gemini through the OpenAI SDK; the model name comes from GEMINI_MODEL_NAME in .env
- Provider errors are classified in providers/classify.py; llm.py catches only providers.BadRequest
- Never print or log API key values from .env, only the variable names
- Destructive tests run in temporary folders, never in the repo itself
- The user prefers short answers, one step at a time
- The user wants to review changes before any git commit or push
- CONTEXT_BUDGET is 8000 tokens because of the provider's free-tier limits
- Minibench runs refuse every shell command (batch mode, accept_edits)
- gpt-oss-120b skips todo_write-first planning; Gemini and Nemotron follow it
