# Fix log

Bugs found and fixed while hardening the harness. Each entry says what broke, where,
how it was fixed, and how the fix was verified.

Status: **Fixed** = fix applied and tests pass · **Open** = found, not yet fixed.

---

## 2026-11-24 — Step 2: context and request-size handling

| # | Error | Description | Function | Fix | Status |
|---|---|---|---|---|---|
| 1 | Unbounded tool output | `read_file` returned the whole file, so one read of a large file could fill the model's context or exceed the provider's token limit. | `utils.read_file` | Added `offset` / `limit` paging (max 2,000 lines), a 2,000-char cap per line (minified files), a total size cap, and a `[truncated: ... offset=N]` note telling the model how to read the rest. Text returned verbatim (no line numbers) so it stays usable by `edit_file`. | **Fixed** — tested on a 5,000-line file: stops at the cap, `offset` continues, offset past the end returns a clear error. |
| 2 | HTTP 413 "Request too large" from Groq | A single request was 15,513 tokens against an 8,000 tokens-per-minute limit on the on-demand tier. The 60,000-char read cap (~15k tokens) was itself larger than the whole per-request budget. | `utils.read_file`, `agent_config` | Lowered the default cap to 16,000 chars (~4–5k tokens) and made it configurable through `HARNESS_READ_MAX_CHARS` in `.env`. | **Fixed** — default stops at 16,086 chars; `HARNESS_READ_MAX_CHARS=3000` stops at 3,088. |
| 3 | `NameError` on import | `READ_MAX_LINES` and `READ_MAX_LINE_CHARS` were deleted while moving the size cap to config. `read_file` uses one as a default argument, which Python evaluates at import, so the harness could not start. | `utils.py` (module level) | Restored both constants in `utils.py`; only the env-driven cap moved to config. | **Fixed** — module imports; existing test suite passes. |
| 4 | `.env` settings silently ignored | `agent.py` imports `agent_config` (line 10) before calling `load_dotenv()` (line 41), so config read the environment before `.env` was loaded and always fell back to defaults. | `agent_config.py` | Call `load_dotenv()` at the top of `agent_config.py`, before any `os.environ` read. | **Fixed** — value set in the environment changes the cap. |
| 5 | Bad config value crashes later, far from the cause | A value like `HARNESS_READ_MAX_CHARS=16k` would only fail inside a tool call. | `agent_config.env_int` | Parse and validate at startup; exit with `HARNESS_READ_MAX_CHARS must be a whole number, got '16k'`; enforce a minimum of 1,000. | **Fixed** — verified with `16k`. |
| 6 | Program crash instead of turn rollback | The new `except RequestTooLarge` handler called `abort_turn(...)` with one string instead of its 7 arguments. The resulting `TypeError` was raised inside the `except` block, escaped `run_turn` and killed the session, and the turn was never rolled back. | `agent.run_turn` | Pass the real arguments: `abort_turn(messages, checkpoint, start_id, event_log, e, project_dir, session_id)`. | **Fixed** — both rollback tests pass: history restored to the checkpoint, one `turn_aborted` event logged. |
| 7 | Context overflow blamed on the model (20-call loop) | Every HTTP 400 was fed back to the model as "your response was rejected, try again". A context-length 400 can never succeed on retry, and each retry made the request bigger, so it burned all 20 steps and then aborted. A 413 is a plain `APIStatusError`, not a `BadRequestError`, so it skipped the handler entirely. | `llm.call_llm`, `llm.too_large_kind` | Catch `APIStatusError`, classify with `too_large_kind()` (413 → `rate_limit_tokens`, 400 context length → `context_length`), raise `RequestTooLarge` without retrying; still feed genuine tool-call 400s back to the model; re-raise 401/429/5xx for `agent.py`. | **Fixed** — 413 and context-length errors each end after exactly 1 API call, with nothing fed back to the model; genuine tool-call 400s are still fed back and recover; 429 is re-raised. |
| 9 | Context-length error not recognised by its code | The check compares `code == "context"`; the API sends `context_length_exceeded`, so a 400 with a short message is not caught. | `llm.too_large_kind` | Compare against `"context_length_exceeded"` as its own condition. A first attempt, `code == "context_length_exceeded" in text`, was a Python chained comparison: it means `(code == ...) and (... in text)`, so it required both and still missed code-only errors. | **Fixed** — code-only test passes. |
| 10 | Test runs crash at Python startup | `abc.py` (the script that generates `big.txt`) shadows Python's standard-library `abc` module whenever the repo is on `PYTHONPATH`: `NameError: name 'open' is not defined`. | repo root | Renamed to `make_big.py`; deleted the generated 12 MB `big.txt`. | **Fixed** — tests run with the repo on `PYTHONPATH`. |

### Test results
- `test_2b.py`: 10 tests that feed real OpenAI-SDK error objects (413 body taken from `agent.log`) through `call_llm` and `run_turn` with a fake client, so no API calls are made.
  - First run: **5/10**
  - After fix #6: **7/10**.
  - After fix #8: **9/10**.
  - After fixes #9 and #10: **10/10**.
- Existing suite (`test_rules`, `test_modes`, `test_policy`, `test_gate`, `test_agent`): passing throughout.

---

## 2026-11-25 — Step 2c: token-budget trimming before every API call

| # | Error | Description | Function | Fix | Status |
|---|---|---|---|---|---|
| 11 | History grew without limit during a session | `trim_messages` ran once at session start (`agent.py`), so every later turn and tool result was sent on every call until the request exceeded the provider limit. | `agent.run_agent`, `llm.call_llm` | New `context.fit_to_budget()` runs before every API call and sends a trimmed copy that fits `HARNESS_CONTEXT_BUDGET` (default 6,000 tokens, under Groq's 8,000 TPM). | **Fixed** — test 7: an oversized old turn is not sent, yet stays in memory. |
| 12 | Trimming counted messages, not tokens; could drop the system prompt and orphan tool results | `trim_messages` kept the last 10 messages. If those held no user message it returned them as-is: no system prompt, possibly starting with a `tool` message whose `tool_calls` were cut off, which the API rejects. | `utils.trim_messages` (removed) | Replaced with token estimation (`chars / 3`) and turn-aware trimming: the system prompt is always kept, and only whole turns (user message → next user message) are dropped, so call/result pairs stay together. | **Fixed** — tests 1, 2, 3, 8. |
| 13 | Trimming must not shift saved list positions | `run_turn` stores positions (`checkpoint` for rollback, `nudge_at` for nudge cleanup). Trimming `messages` in place from the front would shift them and make rollback delete the wrong messages. | `context.fit_to_budget` (design) | Never mutate `messages`; build `to_send` from copies and send that. | **Fixed** — test 6: original list identical after trimming *and* tool-output clearing. |
| 14 | Overflow found only after the API rejected it | A too-large history was sent and failed at the provider. | `llm.call_llm` | If the estimate still exceeds the budget after trimming, raise `RequestTooLarge` **before** sending; reuses the 2b rollback. | **Fixed** — tests 5b and 5c: 0 API calls, turn rolled back, one `turn_aborted` event. |
| 15 | `TypeError: list indices must be integers or slices, not dict` | `tool_positions = [m for i, m in enumerate(current) ...]` collects the messages, not their positions, so `current[i]` fails as soon as old tool outputs need clearing — any turn with several large tool results crashes. | `context.fit_to_budget` | `[i for i, m in enumerate(current) if m["role"] == "tool"]`. | **Fixed** — tests 4 and 6 pass on the real code; live run: 6 file reads in one turn held `prompt_tokens` flat at ~2,000 instead of ~4,500. |
| 16 | Wrong error kind recorded | `RequestTooLarge("context_lenght", ...)` — typo. The user still sees the right message (it falls into the `else` branch), but logs and the `turn_aborted` event carry a misspelled kind, so filtering on `context_length` would miss it. | `llm.call_llm` | Spell it `"context_length"`. | **Fixed** — test 5b passes; live log shows `request too large: context_length`. |

### Test results (`test_2c.py`, 11 tests)
1. Short history sent unchanged · 2. Oldest turns dropped first, system prompt and latest turn kept · 3. Tool call/result pairs never split (5 budgets) · 4. Old tool outputs cleared, newest kept · 5a/5b/5c. Nothing fits → over-budget estimate, `RequestTooLarge("context_length")` with 0 API calls, clean rollback · 6. Original `messages` never modified · 7. `call_llm` sends the trimmed copy, keeps the full history · 8. `trim_messages` removed · plus tool definitions counted in the estimate.

- First run: **6/11**. Two failures were wrong expectations in the tests themselves (test 2 assumed turn 2 would also be dropped; the estimate test ignored that an empty tool list counts as 1 token). Corrected the tests, not the code.
- After correcting the tests: **8/11**. The 3 remaining failures are #15 and #16.
- With #15 and #16 applied in memory (source files untouched): **11/11**.
- After #15 and #16 fixed in the code: **11/11**.
- Regression: 2b tests 10/10, existing suite passing.

### Live run (real Groq API, practice workspace, `HARNESS_CONTEXT_BUDGET=4000`, `HARNESS_READ_MAX_CHARS=3000`)

| # | Finding | Evidence (agent.log) | Status |
|---|---|---|---|
| 17 | Token estimate is ~1.8× too high on this content | `estimated` vs real `prompt_tokens`: 1101/636, 1349/769, 2496/1399, 3797/2068 (real ≈ 0.56× estimate). At budget 2,500 a request of ~1,400 real tokens was refused before sending: safe, but a false positive. Test files were long runs of `x`, which tokenize unusually compactly, so calibration should be redone on real code before changing `CHARS_PER_TOKEN` (likely 3 → 4). | **Open** — calibrate on real source files |
| 18 | Trimming holds the request size flat inside one long turn | One prompt, 6 paged `read_file` calls: `prompt_tokens` 645 → 1326 → 1962 → 2007 → 2068 → 1912 → 1996, versus ~4,500 without clearing. | **Verified** |
| 19 | Rate limits (429) recovered automatically | Three `429 Too Many Requests` (≈12k tokens in 5 s against 8,000 TPM); the SDK waited 2 s, 13 s and 11 s as instructed by Groq and the turn completed with no loss. | **Verified** |
| 20 | Clearing of old tool outputs is not logged | `TRIM` is logged only when whole turns are dropped (message count changes); clearing inside a turn keeps the count, so the log was silent while it happened. | **Open** — log a `CLEARED n` count |
| 21 | Model pages sequentially to reach the end of a file | 8 calls for one prompt (`list_dir`, reads at offsets 1, 34, 66, 98, 130, 150, answer) although the note gave the total (`of 150`). Mostly caused by the low test cap; at the 16,000 default the file fits in one read. | **Open (optional)** — support negative `offset` to read the last N lines |

---

## 2026-11-25 — Step 3a: no secrets or content in agent.log

| # | Error | Description | Function | Fix | Status |
|---|---|---|---|---|---|
| 22 | API keys and file contents written to `agent.log` (CWE-532, Insertion of Sensitive Information into Log File) | Every tool call logged its full arguments and the first 300 chars of its result. Reads are always allowed and `.env` is inside the workspace; the 178-byte `.env` fits in 300 chars, so one `read_file(".env")` would write both API keys to the log in plain text. `write_file` / `edit_file` text and shell commands (which can carry tokens, e.g. `curl -H "Authorization: Bearer ..."`) were logged in full too. | `llm.call_llm` | Log only metadata: `TOOL name call_id ok result_chars ms`. Content stays in the event log, which replay needs; `call_id` links each log line to its full event. Chose this over an allowlist of "safe" arguments: less code, and a tool added later cannot leak by default. Duration uses `time.monotonic()` (never jumps with clock changes). | **Fixed** |

### Test results (`tests/test_logging.py`, 4 tests)
Captures every log record from every module, including exception tracebacks, while `call_llm` runs real tool calls: 1. fake `.env` keys never logged, yet still present in the event log · 2. `write_file` text, `edit_file` old/new, shell command and output never logged · 3. `name`, `call_id`, `ok`, size and `ms` logged · 4. malformed JSON, profile block and permission denial each log one clean line with no content.

- With the fix: **4/4**.
- Mutation check — old log line restored in memory: **0/4**; the failure output showed `result = OLLAMA_API_KEY=sk-FAKE-OLLAMA-111 GROQ_API_KEY=gsk_FAKE_GROQ_222`, confirming both the leak and that the tests detect it.
- Regression: all other suites passing.
- Not covered by 3a: the model can still read `.env`, so its contents still reach the provider and `events.jsonl`. Blocking that is a permissions rule (Step 4).

---

## 2026-11-25 — Step 3b: session and turn ids on every log line

| # | Error | Description | Function | Fix | Status |
|---|---|---|---|---|---|
| 23 | Log lines could not be traced to a session or turn | All sessions in a workspace share one `agent.log` and lines carried no ids, so concurrent or past sessions were indistinguishable; library lines (httpx `HTTP 429`, openai `Retrying request`) could never be tagged by hand. | `agent.py` logging setup, `agent.run_turn`, new `log_context.py` | A `logging.Filter` on the **handler** (a logger-level filter would miss records from child and library loggers) adds `session=` and `turn=` from `contextvars` to every record. Session set after `get_session`; turn set at the start of `run_turn` to the user message's event id and reset in its `finally`, so it is cleared even when a turn fails. `-` before a session exists / between turns keeps every line the same shape. Kept one shared log (not one per session): startup lines happen before a session exists, and rate limits span sessions. | **Fixed** |

### Test results (`tests/test_log_context.py`, 5 tests)
End-to-end: a real one-shot `run_agent` session in a temporary project folder with a fake API client, captured through agent.py's own filter and format (the real `agent.log` is detached during tests: 0 lines added). 1. Before a session: `session=- turn=-` · 2. Every line in the turn carries the session id and the turn id, including lines from `httpx`, `openai._base_client`, `llm` and `agent` · 3. `turn=-` after a normal **and** after a failed turn · 4. `turn=` equals the user message `id` in the session `.jsonl` · 5. The filter never drops a record.

- Result: **5/5**. Mutation check — `reset_turn` disabled in memory: the 2 "turn cleared" tests fail, as they should.
- Regression: all 9 test files passing.

---

## 2026-11-25 — Step 3c: size-capped log with rotation

| # | Error | Description | Function | Fix | Status |
|---|---|---|---|---|---|
| 24 | `agent.log` grew without limit | A plain `FileHandler` appends forever; every workspace's log only ever grows. | `agent.py` logging setup, `agent_config` | `RotatingFileHandler` with `HARNESS_LOG_MAX_BYTES` (default 5 MiB) and `HARNESS_LOG_BACKUPS` (default 3): at most 4 files, ~20 MiB per workspace. Backups have a minimum of 1 because Python disables rotation entirely when `backupCount` is 0. Explicit `encoding="utf-8"` instead of the platform default. Known limit: Python's logging does not support several **processes** rotating one file; fine for one session at a time, a `QueueHandler` with a single writer is the fix for multi-process agents. | **Fixed** |

### Test results (`tests/test_rotation.py`, 3 tests)
0. `agent.handler` is a `RotatingFileHandler` using the configured size, backups and UTF-8 · 1–3. In a fresh process inside a throwaway workspace, agent.py's real logging setup with a 10 KiB limit and 2,000 lines: exactly `agent.log` + `.1`–`.3`, every file ≤ 10 KiB, every line in every file still carries `session=` / `turn=`, newest lines in `agent.log` and older in `.1` · 4. `HARNESS_LOG_BACKUPS=0` raised to 1, a tiny size raised to the 10 KiB minimum, `abc` stops with a clear error.

- Result: **3/3**. Temporary workspaces and their `~/.harness` folders are removed after the test.
- Regression: all 10 test files passing.

---

## 2026-11-25 — Step 1: trustworthy event timestamps

| # | Error | Description | Function | Fix | Status |
|---|---|---|---|---|---|
| 25 | Every event timestamped `"Today"` | `Event.timestamp` defaulted to the literal string `"Today"`, so events could not be ordered, timed or audited. | `events/base.py` `Event` | `default_factory` producing UTC ISO 8601 (`datetime.now(timezone.utc).isoformat()`); added `schema_version: int = 1` so future shape changes can be migrated on load. Note for the first migration: read the version from the raw JSON with a default of 0, because pydantic fills the default `1` into old lines. | **Fixed** — real session file shows `"timestamp":"2026-11-25T11:59:19.343426+00:00"`, `"schema_version":1`. |
| 26 | `agent.log` and the event log used different clocks | The same turn appeared as `11:59:18+00:00` in the event log and `17:44:17` in `agent.log` (local time, +05:45, no zone marker), so the two files could not be lined up by time. | `agent.py` log formatter | `Formatter.converter = time.gmtime` and an ISO format with milliseconds and `Z`: `2026-11-25T11:59:18.984Z`. | **Fixed** — not covered by a test (by choice). |

---

## 2026-11-26 — Step 4: shell and terminal input

| # | Error | Description | Function | Fix | Status |
|---|---|---|---|---|---|
| 27 | Typed-ahead text answered the approval prompt | The terminal input is one shared queue. Text typed or pasted while the model was working stayed in it, and `input("Allow? (y/n)")` read that line as the answer, so a shell command was denied (anything but `y` means no) and the typed message was lost. Reproduced in a pseudo-terminal: with `then fix the bug` typed ahead, a real `y` gave `ANSWER False user said no`. | `permissions/approver.TerminalApprover.ask` | `discard_typeahead()` runs `termios.tcflush(stdin, TCIFLUSH)` after the question is printed and right before `input()`, so only keys pressed after the question count. No-op on Windows or when stdin is not a terminal. Trade-off: typed-ahead text is dropped, not kept. Applied to the approval prompt only; `agent.ask()` (resume questions at startup) left unchanged by choice. Longer term, production TUIs avoid the problem with one input loop that routes keys to the focused component and menu-style approvals. | **Fixed** — verified in a pseudo-terminal: typed-ahead line plus `y` gives `ANSWER True` (was `False`). No automated test (by choice). |

| 28 | Shell commands could read the API keys | `load_dotenv()` copies `.env` into the harness environment and `run_shell` inherited all of it, so `env` or `echo $GROQ_API_KEY` exposed the key to the model, the transcript and the provider. Proven: `env \| grep -c "GROQ_API_KEY\|OLLAMA_API_KEY"` returned `2`. | `utils.run_shell`, `utils.shell_env` | Commands get a minimal allowlisted environment (`PATH`, `HOME`, `USER`, `LANG`, `LC_ALL`, `TERM`, `TMPDIR`, `SHELL`); anything not listed, including every secret, is left out by default. The harness's own `os.environ` keeps its keys. | **Fixed** — `tests/test_shell_env.py`. The test for a missing `PATH` also caught a typo in the fallback (`/user/sbin` → `/usr/sbin`). |
| 29 | A timeout left the command's child processes running | With `shell=True`, `subprocess.run(timeout=…)` kills only `/bin/sh`; anything it started survives. Proven: with a 1 s timeout, a background `sleep` was still running afterwards. A command that finished normally could also leave a background process (e.g. a server) running forever. | `utils.run_shell`, `utils.kill_group` | `Popen(start_new_session=True)` puts the command in its own process group; `os.killpg(proc.pid, SIGKILL)` kills the whole group on timeout **and** in `finally` after a normal exit. While writing it, three typos in `kill_group` (`killopg`, `proc.id`, `SIGKIL`) made every shell call fail with `AttributeError`; caught before the tests were added. | **Fixed** — `tests/test_run_shell.py`; with the old behaviour exactly the 2 background-process tests fail. |
| 30 | A shell command could read the harness's own input | `stdin` was inherited, so a command shared the terminal input queue: `head -1` consumed a line meant for the harness (proven with piped input), and interactive commands (`python`, `npm init`) could hang until the timeout or swallow the user's next message. | `utils.run_shell` | `stdin=subprocess.DEVNULL`: commands read from an empty input of their own and return at once. | **Fixed** — `test_a_command_cannot_read_the_harness_input`. |
| 31 | The shell's working folder was implicit | Commands ran in whatever folder the harness process happened to be in, while the file tools used `ROOT`. | `utils.run_shell` | `cwd=ROOT`: shell commands and file tools always agree on the workspace. (A starting folder, not a jail: confining commands needs the OS sandbox.) | **Fixed** — `test_every_command_starts_in_the_workspace`. |
| 32 | A multi-line paste was split into several messages | `input()` stops at the first line break, so only the first pasted line became the message; the rest stayed in the input queue and was read later as separate messages or as answers to yes/no prompts. | `agent.run_agent`, `agent.make_message_reader` | Interactive input uses `prompt_toolkit.PromptSession`, which turns on bracketed paste: a paste arrives as one message and only a typed Enter sends it. Batch mode keeps plain `input()`. Empty messages are no longer sent to the model. | **Fixed** — verified by feeding a bracketed 3-line paste through `PromptSession`: 1 message with 3 lines; typed lines still arrive separately. |
| 33 | Trimming dropped the user's prompt in the middle of a turn | The harness's own feedback after a 400 has `role: "user"`, and `split_turns` started a new turn at every user message. The real turn start, with the user's instructions, looked like an old turn and was dropped first. Seen in a real run: `TRIM sending 26 of 29 messages`, after which the model worked without the user's prompt or rules. | `context.fit_to_budget`, `llm.call_llm`, `agent.run_turn` | The current turn is now defined by **position**: `run_turn` passes `turn_start=checkpoint` (the same index `abort_turn` uses for rollback). Messages from `turn_start` on are never dropped, only their older tool outputs may be blanked; only earlier turns are dropped, oldest first. While writing it: `turn_start` had no default (broke existing callers) and `.pop()` dropped the newest old turn instead of the oldest (`.pop(0)`). | **Fixed** — `tests/logged_session.py` (37 messages rebuilt from the real transcript): old behaviour sends 34 of 37 and loses the prompt; fixed version keeps it. |
| 34 | `todo_write` rejected normal plan updates | The rule "exactly one item in_progress while work remains" rejected a new plan (all pending) and every "step done, rest pending" update. One real session: 8 of 15 `todo_write` calls rejected, 18 API calls, 16 rate-limit waits (~215 s), aborted before finishing. | `events/todos.validate_todos`, `events/todos.choose_active`, `TodoStore.write` | Validation keeps rejecting what is genuinely wrong (reopening finished items, in_progress back to pending, duplicates). The new `choose_active` then fixes the active item instead of rejecting: nothing active → the first unfinished item is started; several active → the one that was already active is kept, the rest go back to pending. The tool result tells the model what changed (`(started: …)`), and the transcript stores the corrected list. | **Fixed** — `tests/test_todo_active.py` (360 tests, incl. every status combination up to 4 items). Same prompt afterwards: 0 rejected, 13 API calls, 4 rate-limit waits, finished. |
| 35 | `write_file` silently overwrote existing files | The tool was described as "Write to a new file" but never checked. In two test runs started from the repo itself, the model replaced the real `README.md` with a 517-byte "Simple Calculator" file without having read it (and without approval, in `accept_edits` mode). | `utils.write_file`, `utils.read_file`, `utils.edit_file` | Read-before-overwrite (the same rule Claude Code's own Write tool follows): the harness records each file the model reads, writes or edits, with its modification time. `write_file` may replace an existing file only if it is recorded and unchanged since; otherwise it returns an error telling the model to read it first or use `edit_file`. New files are unaffected. Known limits: a partial read counts as a read, and `run_shell` can still overwrite files (needs the sandbox). | **Fixed** — `tests/test_file_tools.py` (19 tests, run in temporary folders). With the old `write_file`, 3 tests fail; ignoring the modification time makes exactly the "changed since read" test fail. |

## 2026-11-26 — CI (GitHub Actions)

| # | Error | Description | Function | Fix | Status |
|---|---|---|---|---|---|
| 36 | The workflow never ran | The file was in `.github/workflow/` (singular); GitHub only reads `.github/workflows/`, and ignores any other folder silently. | `.github/workflows/tests.yml` | Renamed the folder. | **Fixed** |
| 37 | The workflow was invalid YAML | `${{ }}` written as `$({…})`, `cache:pip` without a space, and list items written as `-run` instead of `- run:`. GitHub showed the runs as failed with 0 jobs. | `.github/workflows/tests.yml` | Corrected the syntax; checked with a YAML parser before pushing. | **Fixed** |
| 38 | Python 3.9 is not available on the CI machine | `ubuntu-latest` became Ubuntu 26.04, which has no Python 3.9 (checked against GitHub's version list), so the 3.9 job failed and `fail-fast` cancelled the 3.12 job before any test ran. Python 3.9 is also past end of life (October 2025). | `.github/workflows/tests.yml`, local venv | Test on 3.12 and 3.13 with `fail-fast: false`; local venv recreated with Python 3.12. Added `workflow_dispatch` for a manual "Run workflow" button. | **Fixed** |
| 39 | A test passed locally but failed in CI | `test_normal_command_still_work` ran `cat fixes.txt`; the file exists on the laptop but is not in the repo (`*.txt` is gitignored), so CI's fresh clone did not have it. | `tests/test_shell_env.py` | Use commands that need no local file. Rule: a test may only depend on files that are committed or that it creates itself; checked by running the suite in a fresh `git clone`. | **Fixed** — CI: 52/52 at the time. |
| 40 | 11 Step 2c tests were deleted by accident | Commit `45b39e3` replaced the contents of `tests/test_context.py` with the 2 new logged-session tests instead of adding them, so the file went from 11 tests to 2. The suite still passed, because deleted tests cannot fail, which left the trimming fixes (#11–#16) unprotected without any warning. | `tests/test_context.py` | Restored the 11 tests from git (`45b39e3^`) and kept the 2 new ones in the same file (the real tool list renamed `REAL_TOOLS` to avoid clashing with the old `TOOLS`). | **Fixed** — 13/13 pass against the new `fit_to_budget`; reintroducing the `.pop()` mistake from #33 makes `test_2_old_turns_dropped_system_kept` fail again. Full suite 431 → 442. |

## 2026-11-27 — grep tool

| # | Error | Description | Function | Fix | Status |
|---|---|---|---|---|---|
| 41 | `file_glob="**/*.py"` skipped every file in the repo root | In git's normal pathspec mode `**/*.py` requires a `/`, so `llm.py`, `agent.py` and `utils.py` were never searched. In a real run the model searched `def call_llm` and got `no matches`, repeated the search 3 times, then fell back to reading the whole 8.4k-char `llm.py`. | `grep_tool.grep` | Pass globs to git in `:(glob)` mode, where `**` means any folders including none; a pattern without `/` (e.g. `*.py`) gets `**/` added so it matches at any depth, like ripgrep. The model still cannot write `:` magic itself. | **Fixed** — `test_double_star_glob_includes_files_in_the_root`; checked all common patterns in a scratch repo. |
| 42 | The `context` option did nothing | `-C` was appended after `--`, and git reads everything after `--` as a path, so it searched an extra file named `-C2` and showed no context. The model asked for `context: 2`, got a one-line, cut-off signature, and read the whole file to see the rest. | `grep_tool.grep` | Add `-C` before `-e`; `["-e", pattern, "--", target]` is always appended last. Context capped at 5 lines each side; default changed from 2 to 0 so ordinary searches stay small. | **Fixed** — 4 context tests; moving `-C` after `--` again makes 2 of them fail. |
| 43 | Moving `grep` to `grep_tool.py` broke its tests and their isolation | `tests/test_grep.py` still imported `grep` from `utils`, so the file failed to load and all 17 grep tests silently stopped running (CI would turn red). Also `from utils import ROOT` copied the value at import, so tests that point `utils.ROOT` at a temporary folder would still run git in the real repo. | `grep_tool.py`, `tests/test_grep.py` | `grep_tool` reads `utils.ROOT`, `utils.safe_path` and `utils.shell_env` at call time; tests import from `grep_tool` and patch `grep_tool.GREP_MAX_RESULTS`. | **Fixed** — 22/22 grep tests; full suite 464. |

---

## CV-ready summary (use a bullet only once every item it relies on is Fixed)

- Replaced count-based history trimming with a token-budgeted context manager that runs before every model call: drops whole turns oldest-first, clears stale tool output, never splits tool-call/result pairs, and never mutates the canonical history, so rollback stays correct. (Relies on #11–#16, all Fixed.)

- Diagnosed production API failures from logs (HTTP 413 token-rate limit vs. 400 context overflow) and built an error classifier so oversized requests abort cleanly instead of retrying 20 times.
- Bounded tool output with paginated file reads and an environment-configurable size budget, keeping each tool result within an 8k tokens-per-minute provider limit.
- Added transactional turn rollback on failure, so a failed turn leaves conversation history and the event log consistent.
- Wrote fault-injection tests that replay real provider error payloads through the agent loop without network calls.
- Closed a secret-leak path (CWE-532) where API keys read by the agent were written to plain-text logs; switched to metadata-only logging linked to an event log by call id, and proved it with mutation-tested fault-injection tests. (Relies on #22.)

- Added request correlation to logging: every line, including third-party HTTP/SDK lines, carries session and turn ids via a contextvars-based handler filter, linking diagnostic logs to the session transcript. (Relies on #23.)
