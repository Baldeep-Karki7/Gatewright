import os

EXTRACT_PROMPT = """You maintain the long-term memory of a coding agent for ONE project.

You get:
1. CURRENT FACTS: what the memory holds now.
2. SESSION: a summary of the latest session (user messages, agent answers, tool calls).

Return the FULL updated list of facts.

Keep a fact only if it will still help in a FUTURE session:
- how the project works: language, frameworks, layout, how to run tests or the app
- conventions: code style, naming, where things go
- the user's preferences: how they like to work, what to avoid
- decisions made and the reason, if the reason was given

Do NOT keep:
- one-off task details ("fixed the bug in utils.py line 12")
- anything you can only guess; save only what the session clearly shows
- secrets: API keys, tokens, passwords, emails
- greetings and small talk

Rules:
- Keep the current facts unless the session shows they are wrong or outdated.
- If a new fact contradicts an old one, keep the new one and drop the old one.
- Merge duplicates. One short sentence per fact.
- At most 30 facts. If over, drop the least useful.
- If the session teaches nothing new, return the current facts unchanged.

Reply with JSON only, no other text:
{"facts": ["...", "..."]}"""


USER_TEMPLATE = """CURRENT FACTS:
{facts}

SESSION:
{summary}"""

SUMMARIZER_MODEL_NAME = os.environ.get("GROQ_MODEL_NAME2")