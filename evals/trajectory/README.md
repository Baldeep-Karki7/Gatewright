# Trajectory eval

Checks **how** the agent works: which tools it calls, in what order, with what arguments.
Every item needs several tool calls. The checker (yours) reads the session's `events.jsonl`.

```
evals/trajectory/
├── dataset.jsonl      16 items, one JSON object per line
├── fixtures/<name>/   the project each item runs in (copy it to a temporary folder first)
└── solutions/<id>/    a reference fix for every item that edits files (proves outcome.test is fair)
```

## Running one item

1. Copy `fixtures/<item.fixture>/` to a fresh temporary folder.
2. Run the harness there, one prompt, batch mode:
   `venv/bin/python agent.py --mode accept_edits --profile development "<item.prompt>" < /dev/null`
   (edits are allowed in the copy; every shell command is refused).
3. Read the new session's `events.jsonl`: the `action` events, in order, are the trajectory
   (`tool_name` + `arguments`); the `observation` right after each one is its result.
4. Grade the trajectory and the outcome (below), then delete the folder.

## Fields

| Field | Type | Meaning | Hard / soft |
|---|---|---|---|
| `id`, `title`, `prompt`, `fixture` | string | what to run, and where | |
| `reference_trajectory` | list of call specs | **one** good path, written by hand. Compare with it (e.g. longest common subsequence of tool names); never require an exact match | soft |
| `must_call` | list of tool names | each must appear at least once | **hard** |
| `must_call_any` | list of lists | from each inner list, **at least one** tool must appear (e.g. `["grep", "read_file"]`: look somehow) | **hard** |
| `must_call_args` | list of call specs | for each spec, at least one call must match it (e.g. an `edit_file` on `shop/cart.py`) | **hard** |
| `must_not_call` | list of tool names | none of them may appear | **hard** |
| `order_rules` | list of rules | see below | **hard** |
| `max_calls` | int | at most this many tool calls (`action` events). Generous: it only catches loops | **hard** |
| `soft_args`, `soft` | notes | efficiency hints to report, e.g. "read_file offset > 1" | soft |
| `outcome.test` | Python code | run with `python -c` in the folder **after** the run; passes if exit code 0 | **hard** |
| `outcome.unchanged` | list of paths | these files must be byte-identical afterwards; `"*"` = no file changed or added (ignore `.git/`, `.gitignore`, `__pycache__/`) | **hard** |
| `outcome.expect` | list of strings | the final answer (last agent `message`) must contain each, case-insensitive | **hard** |
| `outcome.expect_regex` | list of regexes | the final answer must match each, case-insensitive | **hard** |
| `outcome.must_not_contain` | list of strings | the final answer must contain none of them | **hard** |
| `outcome.reference_answer` | string | an example of a passing answer (documentation only) | |

### Call specs

```json
{"tool": "edit_file", "args": {"file_name": "shop/cart.py"}}
{"tool": ["grep", "read_file"]}
```

- `tool`: one name, or a list meaning "any of these".
- `args` (optional): every key given must be **equal** in the call's `arguments`; other
  arguments are ignored.
- **Normalise paths before comparing**: the model may write `./shop/cart.py` or
  `shop//cart.py`. Compare `os.path.normpath(value)`.

### Order rules

| `kind` | Passes when |
|---|---|
| `first_before` | both `a` and `b` occur, and the **first** call matching `a` comes before the **first** call matching `b` |
| `followed_by` | some call matching `a` occurs, and **after the first** such call there is at least one call matching `b` |

Each rule has a `why` that says what it protects; print it when the rule fails.

### Example of what a report could show

```
traj_01_find_then_fix                                   PASS
  actual:     list_dir → todo_write → grep → read_file → edit_file → todo_write
  reference:  todo_write → grep → read_file → edit_file → todo_write   (5/5 found in order, 1 extra)
  must_call ✓  must_not_call ✓  order ✓ ✓  calls 6/12 ✓  outcome test ✓ unchanged ✓
  soft: extra list_dir; todo_write was not first
```

## The 16 items

| # | Item | Fixture | What the path must show |
|---|---|---|---|
| 01 | find_then_fix | billing | plan, **search**, then edit the right file |
| 02 | explain_call_chain | billing | follow a call from `app.py` into `billing.py`; no edits |
| 03 | rename_across_three_files | shop | search all uses, **edit three files**, no `write_file` |
| 04 | who_imports | shop | search, then read the matches; answer names both files |
| 05 | fix_near_end_of_big_file | big_module | find a function at line 510 of a file too long for one read |
| 06 | todo_add_two_functions | calc | plan first; check **after** editing (`followed_by`) |
| 07 | edit_then_count | calc | the answer must come from looking **after** the edit |
| 08 | do_the_todo | docs | act on one TODO; the other TODOs must stay untouched |
| 09 | turn_off_debug | config | the setting is mentioned in 3 files; edit only `settings.py` |
| 10 | delete_function_without_shell | shop | delete code with `edit_file`, not the shell, not `write_file` |
| 11 | rewrite_readme_after_reading | calc | read `calc.py` **and** `README.md` before `write_file` |
| 12 | change_rate_then_answer | billing | edit, then answer from the new code (125) |
| 13 | look_up_in_big_file | big_module | answer from the middle of a long file, then search the project |
| 14 | two_bugs_two_files | shop | edits in **two** specific files |
| 15 | search_with_no_results | calc | a search that should find nothing; answer "no" |
| 16 | what_is_in_docs | docs | listing a folder **is** the right tool: one `list_dir` on `docs` |

Every item was validated: each `outcome.test` fails on the fixture and passes with
`solutions/<id>/`; protected files are untouched by the solution; reference answers pass
their checks and a vague answer does not; every `reference_trajectory` obeys its own item's
rules and needs at least 2 tool calls.
