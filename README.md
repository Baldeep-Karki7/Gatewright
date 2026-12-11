# Coding Agent Harness

[![tests](https://github.com/Baldeep-Karki7/Gatewright/actions/workflows/tests.yml/badge.svg)](https://github.com/Baldeep-Karki7/Gatewright/actions/workflows/tests.yml)

A small terminal coding agent. It sends your prompt to a Groq-hosted model, lets the
model call tools (read, list, write, edit, shell), and routes **every** tool call
through a permission gate that answers `allow`, `ask`, or `deny`.

The gate is deterministic and fail-closed: if the permission check crashes, the call
is refused. The model never gets to skip it.

Default mode: **`accept_edits`**: reads and edits run silently, shell commands ask.

> **Status: work in progress.** Built as a learning project and being hardened step by
> step toward production quality. CLI flags, permission semantics and file formats may
> still change between commits. Every bug found and fixed along the way is recorded in
> [`FIXLOG.md`](FIXLOG.md).

---

## Requirements

- Python **3.12+** (CI tests 3.12 and 3.13)
- `git` on `PATH` (the harness checks for it at startup)
- A Groq API key
- Python packages: pinned in `requirements.txt` (`openai`, `pydantic`, `python-dotenv`,
  `httpx`); test tools in `requirements-dev.txt` (`pytest`)

---

## Setup after cloning

```bash
git clone https://github.com/Baldeep-Karki7/Gatewright.git harness
cd harness

python3.12 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -U pip
pip install -r requirements.txt
pip install -r requirements-dev.txt   # only needed to run the tests
```

Create a `.env` in the repo root (it is gitignored):

```dotenv
GROQ_API_KEY=your_key_here
GROQ_MODEL_NAME=openai/gpt-oss-20b
```

Both variables are required. `GROQ_MODEL_NAME` is read in `llm.py`; the API base URL
(`https://api.groq.com/openai/v1`) is set in `agent.py`.

The commands below use `./venv/bin/python`; if you activated the venv, plain
`python agent.py` is equivalent.

---

## Configuration

Optional settings. Put them in `.env`, or set them for one run
(`HARNESS_CONTEXT_BUDGET=4000 ./venv/bin/python agent.py`). A value set in the shell
wins over `.env`. Invalid values (e.g. `16k`) stop the harness at startup with a clear
message; values below the minimum are raised to it.

| Variable | Default | Minimum | What it controls |
|---|---|---|---|
| `HARNESS_READ_MAX_CHARS` | `16000` | `1000` | Max characters one `read_file` call returns (~4–5k tokens) |
| `HARNESS_CONTEXT_BUDGET` | `6000` | `2000` | Max estimated tokens sent per API request |
| `HARNESS_LOG_MAX_BYTES` | `5242880` (5 MiB) | `10240` | Size at which `agent.log` is rotated |
| `HARNESS_LOG_BACKUPS` | `3` | `1` | Rotated log files kept (`agent.log.1` … `.N`) |

The defaults fit Groq's on-demand tier, which allows **8,000 tokens per minute**: a
single request larger than that is rejected outright (HTTP 413). Raise
`HARNESS_CONTEXT_BUDGET` and `HARNESS_READ_MAX_CHARS` if your tier allows more.

---

## Run

Interactive session:

```bash
./venv/bin/python agent.py
User : read the files in this repo and summarise them
```

One prompt, one turn, then exit:

```bash
./venv/bin/python agent.py "read agent.py and explain the tool loop"
```

Resume a previous session:

```bash
./venv/bin/python agent.py --continue
./venv/bin/python agent.py --resume
```

The workspace is the directory you start the harness from. The harness runs `git init`
there if it is not already its own repository.

### Interactive vs batch

The harness decides interactivity with `sys.stdin.isatty()`:

- **Interactive (stdin is a terminal):** approval questions are asked in the terminal.
- **Batch (stdin is a pipe or `/dev/null`):** no `input()` is ever called; approvals
  are handled by an automatic approver (see flags below).

A positional prompt does **not** by itself make the run batch. On a terminal, this
still prompts:

```bash
./venv/bin/python agent.py "run ls"
```

To force batch:

```bash
./venv/bin/python agent.py "Call run_shell with command 'ls'." < /dev/null
```

---

## Tool profiles

A profile decides which tools the model is **offered** at all. Select it with
`--profile`:

| Profile | Tools offered |
|---|---|
| `development` *(default)* | `read_file`, `list_dir`, `write_file`, `edit_file`, `run_shell`, `todo_write` |
| `readonly` | `read_file`, `list_dir` |

Profiles and permission modes are two separate layers. The profile removes tools from
the model's tool list; a call to a tool outside the profile is refused before it
reaches the gate. The permission mode then decides what happens to calls that are
offered.

```bash
./venv/bin/python agent.py --profile readonly "summarise this repo"
```

---

## Permission modes

Select with `--mode`. The mode is fixed when the process starts.

```bash
./venv/bin/python agent.py --mode plan
./venv/bin/python agent.py --mode default "read README.md"
./venv/bin/python agent.py --mode dont_ask "list the files"
```

| Mode | `read_file`, `list_dir`, `todo_write` | `write_file`, `edit_file` | `run_shell` | Unknown tool |
|---|---|---|---|---|
| `plan` | allow | **deny** | allow only the read-only allowlist | **deny** |
| `default` | allow | ask | ask | ask |
| `accept_edits` *(default)* | allow | **allow** | ask | ask |
| `dont_ask` | allow | **deny** (ask → deny) | **deny** (ask → deny) | **deny** |
| `bypass` | allow | allow | allow | allow |

`bypass` still respects explicit deny rules. `plan` denies edits and any shell
command that is not on its read-only allowlist.

### What "ask" means

"Ask" is answered by the approver, which depends on how the process was started:

| Situation | "ask" becomes |
|---|---|
| Interactive terminal | `Allow? (y/n)` prompt; only `y`/`yes` allows |
| Batch, no flags | **denied** (`no approval available`) |
| Batch, `--yes` | allowed |
| Batch, `--allow-shell` | allowed only for `run_shell`; other asks are denied |

Consequences worth remembering:

- `--allow-shell` and `--yes` are **ignored interactively**: the terminal always asks.
- `--yes` auto-approves every ask, but **deny rules still win**, and `plan` mode still
  denies edits.
- `--allow-shell` does **not** bypass `plan` mode's shell allowlist or any deny rule.

### Plan mode shell allowlist

Only a single, plain, read-only command is allowed. The command must match one of:

```
ls, ls *
cat *, head *, tail *, wc *, grep *
git status, git status *, git diff, git diff *, git log, git log *
```

and must also satisfy all of:

- no shell syntax: `;`, `&`, `|`, backtick, `<`, `>`, newline, or `$(...)`
- no argument starting with `/` or `~`, and no argument containing `..`
- no `--output`, `--ext-diff`, or `--textconv`
- exactly one simple command (no `&&`, no pipes, no wrappers)

Example, allowed:

```bash
./venv/bin/python agent.py --mode plan \
  "Call run_shell with command 'git status'. Do not use any other tool." < /dev/null
```

Example, denied:

```bash
./venv/bin/python agent.py --mode plan \
  "Call run_shell with command 'touch x'. Do not use any other tool." < /dev/null
# error: this call was refused (plan mode only allows a short list of read-only commands)
```

Note: prompts like "run ls" are often satisfied with `list_dir` (always allowed).
To exercise the shell path, explicitly ask for `run_shell` and forbid other tools.

---

## CLI reference

```bash
./venv/bin/python agent.py --help
```

| Flag / argument | Meaning |
|---|---|
| `prompt` (positional) | Run one turn with this prompt, then exit |
| `--mode {plan,default,accept_edits,dont_ask,bypass}` | Permission mode (default `accept_edits`) |
| `--profile {development,readonly}` | Which tools the model is offered (default `development`) |
| `--allow-shell` | Batch only: auto-approve `run_shell` asks |
| `--yes` | Batch only: auto-approve every ask |
| `--continue` | Continue the most recently active session |
| `--resume [ID]` | Pick a previous session or resume a given session id |

---

## Permission rules

Rules are supported by the policy engine, with this precedence (highest first):

1. **deny rules**: always win, and see through `&&`, `;`, `sudo`, `VAR=1`,
   and `$(...)`
2. **plan mode override**: can deny even when an allow rule matches
3. **ask rules**: an explicit ask outranks an allow
4. **allow rules**: deliberately narrow: a single plain command, whole-string match
5. **mode fallback**: the table above

Rule syntax:

```
read_file
run_shell(git push*)
write_file(.env)
write_file(docs/*)
```

Paths are normalised (`./a/../.env` matches `.env`). Shell commands are
whitespace-collapsed, and deny/ask rules also test each simple command inside a
compound string.

**Current limitation:** there is no CLI or config-file source for rules yet.
`build_gate()` creates `Policy(mode=args.mode)` with empty rule lists, so only the
mode table is active. To use rules today, construct the policy in Python, e.g.:

```python
from permissions.approver import TerminalApprover
from permissions.gate import Gate
from permissions.policy import Policy

gate = Gate(
    Policy(mode="default", deny=["run_shell(git push*)"]),
    TerminalApprover(),
)
```

Tests show the full rule behaviour (`tests/test_policy.py`).

---

## Tools the model can call

| Tool | Arguments | Permission category |
|---|---|---|
| `read_file` | `file_name`, optional `offset`, `limit` | read (always allowed) |
| `list_dir` | optional `path` | read (always allowed) |
| `grep` | `pattern`, optional `path`, `file_glob`, `ignore_case`, `output`, `context` | read (always allowed) |
| `write_file` | `file_name`, `text` | edit |
| `edit_file` | `file_name`, `old`, `new` | edit |
| `run_shell` | `command` | shell |
| `todo_write` | `todos` | internal (always allowed) |

File paths are confined to the directory the harness is started from by
`utils.safe_path()` (`realpath` + prefix check).

**`read_file` is paged.** One call returns at most 2,000 lines and at most
`HARNESS_READ_MAX_CHARS` characters; lines longer than 2,000 characters (minified files)
are cut. Text is returned exactly as stored, so it can be copied into `edit_file`. When
anything was left out the result ends with a note such as
`[truncated: showing lines 1-1710 of 5000. the file continues at offset=1711 if you need more]`.

**`read_file` does not resend lines already sent in this turn.** If the requested lines
are all inside the previous read of the same file, and the file has not changed since,
the result is a short `[unchanged: you already read lines 1-9 of calc.py in this turn ...]`
note instead of the text. It never happens twice in a row (asking again returns the
text, in case the earlier result was trimmed away), and it resets at every new turn.

**`list_dir` lists two levels deep**: the folder's files and folders, and what is inside
those. Paths are relative to the workspace (`shop/cart.py`), folders end with `/`, and
hidden files and folders (`.git`, `.env`) are left out.

**`grep` searches file contents** (`git grep`, no shell). Gitignored files are never
searched. `output` is `lines` (default, `path:line:text`), `files` (names only) or
`count`; `context` adds up to 5 lines around each match. Results stop at 100 lines or
6,000 characters. When nothing matches, the result says what was searched and that the
search is complete, and if the pattern is actually a file name that exists, it says so
and points to `read_file`.

**`edit_file` replaces one exact piece of text.** `old` must match exactly once (extra
blank lines at its ends are tolerated); an empty `new` deletes the text. On success it
returns the changed lines with 4 lines before and after, numbered, so the model does not
need to read the file again to check the edit. When `old` is not found, the error says
whether at least its first line exists (usually a sign of wrong indentation).

**Tool names are forgiving about one known model habit.** Some models (notably
gpt-oss) call `repo_browser.read_file` instead of `read_file`. When the part after the
last dot is a real tool, the harness uses it and logs `TOOL name fixed: ...`.

**`run_shell`** runs with a 30-second timeout and output capped at 5,000 characters per
stream. Commands get a **minimal environment** (`PATH`, `HOME`, `USER`, `LANG`,
`LC_ALL`, `TERM`, `TMPDIR`, `SHELL`), so API keys loaded from `.env` are not visible to
them. A command that needs another variable will not see it; add it to
`SHELL_ENV_KEYS` in `utils.py` deliberately.

---

## Context and request size

Before **every** API call the harness fits the conversation into
`HARNESS_CONTEXT_BUDGET` (`context.py`):

1. The system prompt is always sent.
2. The oldest whole turns are dropped first (a turn = one user message up to the next),
   so an assistant tool call and its tool results are never separated.
3. If the current turn alone is still too big, older tool outputs inside it are replaced
   with `[old tool output removed to save space; call the tool again if you need it]`;
   the newest one is kept.
4. If it still does not fit, the turn is aborted before anything is sent.

Only the copy that is **sent** is trimmed: the in-memory history and the session
transcript stay complete. Tokens are estimated as characters ÷ 3, which errs on the
safe side; `agent.log` records the estimate next to the provider's real count
(`MODEL call: estimated = … prompt_tokens = …`) so it can be calibrated.

API errors are handled by kind:

| Error | Meaning | What the harness does |
|---|---|---|
| 413 (tokens) | One request is larger than the per-minute token limit | Aborts the turn with a clear message; no retry |
| 400 context length | Larger than the model's context window | Aborts the turn with a clear message; no retry |
| 400 other | The model produced a bad tool call | Tells the model why and lets it retry (up to 20 steps) |
| The same 400 twice in a row | The model is repeating the same bad call, or the request itself is wrong | Stops the turn ("the model kept sending the same malformed tool call") instead of looping |
| 404 | The model name does not exist at this provider | Aborts the turn; the provider's message is in `agent.log` |
| 429 | Per-minute budget used up | The SDK waits as long as the provider says and retries (4 times) |
| 401 / network | Bad key, or no connection | Aborts the turn with a clear message |

An aborted turn is rolled back: its messages are removed from the conversation and a
`turn_aborted` event is written, so the next message starts from a clean state.

Providers do not all use the same codes. Gemini, for example, answers a bad API key with
**400** `Please pass a valid API key`, not 401, so it shows up as "the same 400 twice"
above. When a turn stops for no visible reason, `grep WARNING agent.log` shows the
provider's own message.

---

## Sessions, data, and logs

State lives under `~/.harness/projects/<dirname>-<hash>/`, where the hash is derived
from the workspace path:

```
~/.harness/projects/harness-30bd341d393b/
├── sessions.json                 list of sessions (titles, update times, memory_at)
├── sessions/<session-id>.jsonl   transcript: one file per session
├── memory/MEMORY.md              semantic memory: facts learned across sessions
└── agent.log                     diagnostic log, shared by all sessions in this workspace
    agent.log.1 … agent.log.3     older parts after rotation
```

**The transcript** (`sessions/<id>.jsonl`) holds every message, tool call and tool
result. Resume and replay are rebuilt from it. Each event has a UTC ISO 8601
`timestamp` and a `schema_version`.

**The diagnostic log** (`agent.log`) records what happened and how it went, never the
data itself:

```
2026-11-25T11:59:18.984Z INFO session=9406fa4f-… turn=482ec1f0-… llm TOOL name=read_file call_id=call_g88q ok=True result_chars=3088 ms=1
2026-11-25T11:59:18.990Z INFO session=9406fa4f-… turn=482ec1f0-… permissions.gate PERMISSION tool=run_shell action=ask source=user allowed=True reason=user approved
2026-11-25T11:59:19.120Z INFO session=9406fa4f-… turn=482ec1f0-… httpx HTTP Request: POST … "HTTP/1.1 429 Too Many Requests"
```

- Times are UTC, the same clock as the transcript.
- Every line carries `session=` and `turn=` (`-` outside a session or between turns),
  including lines from the `openai` and `httpx` libraries. `turn=` is the id of the user
  message that started the turn in the transcript.
- Tool arguments and results are **not** logged (they can contain secrets); use
  `call_id` to find the full call in the transcript.
- The file rotates at `HARNESS_LOG_MAX_BYTES`, keeping `HARNESS_LOG_BACKUPS` older parts.

Useful searches:

```bash
cd ~/.harness/projects/harness-*/
grep "session=9406fa4f" agent.log*          # one session
grep "turn=482ec1f0" agent.log*             # one turn
grep PERMISSION agent.log | tail -20        # recent permission decisions
grep call_g88q sessions/*.jsonl             # full arguments and result of one tool call
```

`source` in a `PERMISSION` line is the quickest diagnosis:

- `mode`: the mode fallback decided (read, edit in `accept_edits`, plan rules)
- `rule`: a deny/ask/allow rule matched
- `user`: the approver answered (terminal, auto-yes, or auto-deny)
- `error`: the check crashed and the call was refused (fail-closed)

---

## Semantic memory

Each session starts with a fresh conversation. The transcript remembers what
happened (episodic memory); `MEMORY.md` keeps what was **learned**: how the project
works, its conventions, and the user's preferences. One file per workspace:

```markdown
# Project memory

- Tests run with: venv/bin/python -m pytest -q (from the repo root)
- The user prefers short answers, one step at a time
```

> **Status:** facts are written after every session, but they are **not yet loaded
> into the model's prompt**. That is the next step.

**When it is updated**

| When | What happens |
|---|---|
| Session end (`exit`, Ctrl+D, Ctrl+C, an error) | `update_memory(session_id)` runs in a `finally` block |
| Session start | `catch_up_memory()` processes up to 3 earlier sessions that were never processed (the process was killed, or the model call failed) |

**How one session becomes facts** (`memory/update.py`)

1. Read the session's transcript and drop aborted turns.
2. `session_summary()` turns it into short text: user messages, the agent's answers
   (cut to 500 characters) and one line per tool call. Tool **outputs** are left out:
   they are large and hold no lasting facts. Capped at 6,000 characters, newest kept.
3. `extract_facts()` makes **one** model call with the current facts and the summary.
   The model returns the full updated list as JSON: `{"facts": [...]}`.
4. `save_facts()` writes `MEMORY.md` (temporary file, then rename: never half-written).
5. `mark_memory_done()` sets `memory_at` on the session in `sessions.json`.

A session needs processing when it has no `memory_at`, or when `updated_at` is newer
(it was resumed). A session with nothing to learn is marked without a model call.

**Failures never stop the harness.** If the model call fails, the session is not
marked and is retried at the next start. Any other error is logged to `agent.log`
with a `memory:` prefix.

**Limits:** at most 30 facts, 200 characters each, loaded from `MEMORY.md`.

**Model:** memory uses the model in `GROQ_MODEL_NAME2` (`memory/config.py`), not the
agent's model. The prompt asks the model to leave out secrets, but `MEMORY.md` is
built from your messages: treat it like the transcript.

`MEMORY.md` is plain text: you can read, edit or delete it. Deleting it starts an
empty memory; already-marked sessions are not processed again.

| File | Contents |
|---|---|
| `memory/store.py` | `load_facts`, `save_facts`: read and write `MEMORY.md` |
| `memory/extract.py` | `session_summary`, `extract_facts`: summary and the model call |
| `memory/update.py` | `update_memory`, `catch_up_memory`: the whole pipeline |
| `memory/config.py` | The extraction prompt and the memory model |
| `events/sessions.py` | `mark_memory_done`, `session_needing_memory` |

---

## Examples

```bash
# default: edits ask, shell asks (batch -> refused without a flag)
./venv/bin/python agent.py --mode default "create a file notes.txt with hello" < /dev/null

# accept_edits (default): edits run silently, shell asks
./venv/bin/python agent.py "create a file notes.txt with hello" < /dev/null

# shell refused in batch with no flags
./venv/bin/python agent.py "Call run_shell with command 'ls'. Do not use list_dir." < /dev/null

# shell auto-approved in batch for this run only
./venv/bin/python agent.py --allow-shell \
  "Call run_shell with command 'ls'. Do not use list_dir." < /dev/null

# auto-approve every ask in batch (deny rules and plan mode still apply)
./venv/bin/python agent.py --yes \
  "Call run_shell with command 'pwd'. Do not use list_dir." < /dev/null

# read-only plan mode: edits are denied
./venv/bin/python agent.py --mode plan \
  "Call write_file to create plan_check.txt with hi." < /dev/null

# dont_ask: every ask becomes a denial, nothing blocks
./venv/bin/python agent.py --mode dont_ask \
  "Call run_shell with command 'ls'. Do not use list_dir." < /dev/null

# readonly profile: the model is only offered read_file and list_dir
./venv/bin/python agent.py --profile readonly "summarise this repo"

# interactive: you answer the prompt
./venv/bin/python agent.py
User : run ls
```

---

## Tests

Run the whole suite from the repo root:

```bash
./venv/bin/python -m pytest -v
```

One file:

```bash
./venv/bin/python -m pytest tests/test_context.py -v
```

One test file per tool:

| File | Covers |
|---|---|
| `test_read_file.py` | Paging, character cap, long lines, the `[unchanged]` note for lines already sent |
| `test_write_file.py` | New files; an existing file only after it was read, and not if it changed since |
| `test_edit_file.py` | Exact match, not-found hints, several matches, deletion, the numbered snippet |
| `test_list_dir.py` | Two levels deep, relative paths, hidden files left out, errors |
| `test_grep.py` | Patterns, globs, output modes, gitignored files, shell syntax is just text |
| `test_run_shell.py` | Timeout, output caps, process cleanup |
| `test_todo_active.py` | Exactly one item in progress while work remains |

And the rest of the harness:

| File | Covers |
|---|---|
| `test_rules.py`, `test_modes.py`, `test_policy.py`, `test_gate.py` | Permission rules, modes, precedence, fail-closed gate |
| `test_agent.py` | Agent loop basics |
| `test_errors.py` | 413 / 400 / 429 handling and turn rollback |
| `test_context.py`, `test_split_turns.py` | Token-budget trimming; tool call/result pairs never split |
| `test_logging.py` | No tool arguments or output (secrets) in `agent.log` |
| `test_log_context.py` | `session=` / `turn=` on every log line, including library lines |
| `test_rotation.py` | Log rotation, file count and size limits |
| `test_shell_env.py` | Shell commands cannot see API keys |
| `test_memory_store.py` | `MEMORY.md` format, limits, save/load round trip |
| `test_memory.py` | Session summary, fact extraction, marking sessions, catch-up |
| `test_provider_settings.py` | Which key and base URL each model name uses |

Shared helpers for the file-tool tests (a temporary workspace, `make_file`, ...) are in
`tests/conftest.py`. Every file test runs in its own temporary folder, never in the repo.

The tests never call the API: they use fake clients, so they run offline and need no
`.env` and no real key.

Tracebacks printed during the run (`RuntimeError: approver crashed`,
`RuntimeError: boom`) are expected: those tests check that failures are handled.

**CI:** GitHub Actions runs the suite on every push and pull request, on Python 3.12
and 3.13, with dummy keys (`.github/workflows/tests.yml`). It can also be started by
hand from the Actions tab (**Run workflow**). CI uses a fresh clone, so a test must
only depend on files that are committed; to check that locally before pushing:

```bash
git clone . /tmp/harness-ci-check && cd /tmp/harness-ci-check
~/Desktop/harness/venv/bin/python -m pytest -q
cd - && rm -rf /tmp/harness-ci-check
```

---

## Evals

Unit tests check each piece. Evals check whether a **real model** can use the harness
to finish real tasks. They live in `evals/`.

### Trajectory evals (`evals/trajectory/`)

16 small tasks (`dataset.jsonl`), each on its own tiny fixture project: find and fix a
bug, rename a function across three files, look something up in a big file, plan with
`todo_write` and make two edits, answer "is there any code that writes a file?", and so
on. See `evals/trajectory/README.md` for the full list.

Each item is graded **only on the outcome**:

- `test`: a Python check run on the files the agent left (e.g. `multiply(3, 4) == 12`)
- `expect` / `expect_regex`: words the final answer must contain
- `unchanged`: files that must not be touched

The **tool flow** is not graded, it is shown: each item has a designed flow (the ideal
sequence of tool calls), and the report puts it next to what the model actually did.
That makes wasted calls, wrong tool choices and skipped steps visible without failing
an item that got the right result another way.

A result is `PASS`, `FAIL`, or `ABORTED` (the turn never finished: a rate limit, a daily
quota, a request too large). Aborted items are counted separately, not as failures.

### Running them

```bash
# all items (the model is the one configured in .env)
caffeinate -i ./venv/bin/python evals/trajectory/run.py --name gemini_flash_lite_all_1

# only some items
./venv/bin/python evals/trajectory/run.py --name my_check \
  --item traj_06_todo_add_two_functions --item traj_07_edit_then_count

# grade the newest run and add it to evals/RESULTS.md
./venv/bin/python evals/trajectory/check.py
```

- `--name` names the run folder (`evals/trajectory/runs/<name>/`); use the model and
  the change being tested, e.g. `120b_grep_result_1`.
- `--pause` (default 30 s) waits between items so one item's rate limit does not spill
  into the next. Lower it for providers with high limits; raise it for free tiers
  (Gemini's free tier allows 15 requests per minute).
- Shell commands are refused (batch mode), and each item runs in a fresh temporary copy
  of its fixture, so the repo is never touched.
- A daily quota stops the run early; the items not run are listed.
- `caffeinate -i` (macOS) keeps the machine awake during long runs.

Each run folder keeps everything needed to look at it later: per item the
`events.jsonl` transcript, the `agent.log`, the workspace as the agent left it, and a
`run.json` with the status, the tool sequence and the **model that actually ran** (read
from the `MODEL call: model=...` lines in `agent.log`). `check.py` writes `report.json`
and adds a section to `evals/RESULTS.md` with the summary, a per-item table (calls,
tokens, time, time spent waiting on rate limits, why it failed) and the designed vs
actual flows. `evals/calculate_cost.py` and `evals/calculate_speed.py` do the token and
time sums from `agent.log`.

### What the evals have shown so far

- **Models differ more in following process rules than in tool mechanics.** On
  traj_06 ("use todo_write to plan this, then do it"), gpt-oss-120b wrote the plan first
  in 0 of 4 runs (it wrote the list at the end, all items already done), Qwen in 1 of 3,
  Nemotron 3 Ultra in 3 of 3, and Gemini 3.5 Flash-Lite in 4 of 4. Every run that
  finished produced correct code.
- **Gemini 3.5 Flash-Lite, all 16 items:** 12 passed; of the other 4, one was a real
  miss (traj_02: it answered without opening the file the function was in), one a
  too-strict test, and two aborted on settings (the context budget and the free tier's
  per-minute limit) and passed when re-run.
- **On Groq's on-demand tier, 85-90% of a run was spent waiting on rate limits**
  (8,000 tokens per minute), which is why run times are recorded next to the time spent
  waiting.
- Several tool changes came straight from eval traces: `list_dir` going two levels deep,
  the edit snippet, the `[unchanged]` read note, the clearer grep messages and the tool
  name fix.

Every run's numbers are in `evals/RESULTS.md`.

---

## Security model (read this)

The permission layer is a **deterministic approval gate, not a sandbox.**

- `run_shell` uses `subprocess.run(..., shell=True)`. Once approved, a command can do
  anything the current user can do: read files outside the workspace (including
  `~/.ssh`), use the network, and `cd /`. It does run with a minimal environment, so
  API keys from `.env` are not in its environment variables. OS-level sandboxing is
  planned.
- The model can still **read `.env` as a file** (reads are always allowed and `.env`
  is inside the workspace). Its contents then reach the provider and the transcript.
  A deny rule for `.env*` is planned once rules can be configured.
- File tools are confined by `utils.safe_path()`, but that is a best-effort check
  (`realpath` + prefix), not a kernel sandbox. There is a small TOCTOU window between
  the path check and the file open.
- `agent.log` never contains tool arguments or results, so secrets read by the model
  are not copied into the log. The transcript (`sessions/*.jsonl`) does contain them,
  because replay needs them: treat it as sensitive.
- Rule matching is textual and biased toward over-matching. Known gaps:
  - `bash -c "git push"` and `sh -c 'git push'` are not seen as `git push`
  - `env -i git push` is not seen as `git push`
  - `git -C . push` is a different spelling of `git push`
  - plan mode does not reject environment expansion such as `cat $HOME/secret`
  - `fnmatch`'s `*` matches `/`, so `docs/*` also covers `docs/a/b.md`
- A deny rule is a speed bump, not a guarantee. The approver is the real control for
  shell commands. Do not run `--yes` or `bypass` against untrusted prompts.

---

## Troubleshooting

**`ModuleNotFoundError: No module named 'openai'`**
You are using the system Python. Use `./venv/bin/python` or activate the venv.

**`KeyError: 'GROQ_API_KEY'` or `KeyError: 'GROQ_MODEL_NAME'`**
No `.env` in the repo root (or the variable is missing). Recreate it as shown above.
For tests only, dummy values are enough (see Tests).

**"This request is bigger than your provider's per-minute token limit"**
One request exceeded your tier's tokens-per-minute limit (HTTP 413). Ask about a
smaller part of the code, lower `HARNESS_READ_MAX_CHARS` / `HARNESS_CONTEXT_BUDGET`, or
use a higher provider tier.

**"The conversation no longer fits in the model's context window"**
Even after trimming, the current turn is larger than `HARNESS_CONTEXT_BUDGET`. Start a
new session or ask about a smaller part of the code.

**Long pauses between steps**
Usually rate limiting: `agent.log` shows `429 Too Many Requests` followed by
`Retrying request … in N seconds`. The harness waits and continues on its own.

**A shell command says a tool or variable is missing that works in your terminal**
`run_shell` only passes a minimal environment. Add the variable to `SHELL_ENV_KEYS` in
`utils.py` if the command really needs it.

**`AttributeError: 'Namespace' object has no attribute 'mode'`**
`parseArgs.py` is missing the `--mode` argument. Add it (see CLI reference above).

**"run ls" showed a directory listing but never prompted**
The model used `list_dir` (a read tool), not `run_shell`. Ask explicitly:
`"Call run_shell with command 'ls'. Do not use list_dir."`.

**A batch run says the user denied a call, but nobody was asked**
That is the unattended approver refusing because no approval was possible. Use
`--allow-shell` (shell only) or `--yes` (all asks) if that is intended.

**`--allow-shell` seems to do nothing interactively**
By design: interactive runs always use the terminal approver. The flag only affects
batch runs.
