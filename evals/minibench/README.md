# Mini SWE-bench

A small, SWE-bench-style benchmark sized for this harness (a 20B model, 8,000 tokens per
minute). Each task is a tiny repo plus an "issue"; the agent works on a fresh temporary
copy, and the result is graded by **outcome**: hidden tests the agent never sees, or the
final answer for questions, plus a check that protected files were not touched.

```bash
venv/bin/python evals/minibench/run.py --check                        # prove every task is fair (no API calls)
venv/bin/python evals/minibench/run.py                                # all 15 tasks, 1 trial each
venv/bin/python evals/minibench/run.py --trials 3 --json before.json  # reliability run, saved
venv/bin/python evals/minibench/run.py --task 11_rename_across_files  # one task
```

## The 15 tasks

| # | Task | Category | What the agent must do |
|---|---|---|---|
| 01 | `off_by_one` | bug fix | `range(1, n)` → include `n` |
| 02 | `boundary` | bug fix | `> 18` → `>= 18` |
| 03 | `divide_by_zero` | bug fix | return `None` when dividing by 0 |
| 04 | `normalize_email` | bug fix | also strip surrounding spaces |
| 05 | `mutable_default` | bug fix | the classic `items=[]` default |
| 06 | `missing_key` | bug fix | unknown product → `0.0` (file in a package) |
| 07 | `fizzbuzz_order` | bug fix | conditions in the wrong order |
| 08 | `empty_average` | bug fix | empty list → `0` |
| 09 | `add_function` | feature | add `is_palindrome`, keep `word_count` working |
| 10 | `add_parameter` | feature | optional `punctuation` argument, old calls unchanged |
| 11 | `rename_across_files` | multi-file | rename a function and every use of it; old name gone |
| 12 | `broken_import` | multi-file | fix a wrong module name in an import |
| 13 | `find_the_raise` | understanding | answer: which function raises `ValueError`, in which file |
| 14 | `count_functions` | understanding | answer: how many functions in `shop/cart.py` (4) |
| 15 | `targeted_edit` | precision | fix one typo in one file; the same word elsewhere must stay |

## Pass criteria

### One trial of one task passes when **all** of its checks pass

| Check | Applies to | Passes when |
|---|---|---|
| `tests` | tasks with `hidden_test.py` (01–12, 15) | the hidden tests pass (`pytest` exit code 0) |
| `answer` | understanding tasks (13, 14) | the final answer contains every `expect` text / matches every `expect_regex` |
| `unchanged` | every task | files listed in `unchanged` are byte-identical; `"*"` = no file changed or added |

Only the **outcome** counts. Number of calls, tokens and time are reported but never decide
pass/fail; an aborted turn still passes if the work was done (it is reported separately).

### Benchmark scores

| Score | Meaning |
|---|---|
| **score** (1 trial) | tasks passed out of 15 |
| **pass@k** | tasks passed in **at least one** of k trials: "can it do it at all?" |
| **pass^k** | tasks passed in **every one** of k trials: "can I rely on it?" (the main number) |

### Suggested targets (adjust once you have a baseline)

| Level | Score |
|---|---|
| Broken | < 8/15: something in the harness is failing (look at aborted runs and errors first) |
| Baseline | 8–11/15 |
| Good | 12–15/15 with pass^3 ≥ 10 |

### What counts as a regression after a change

- pass^3 drops by **2 or more** tasks, or
- any task that passed every trial before now fails every trial, or
- average prompt tokens or time get **more than 25%** worse at the same score.

Always compare against a saved run (`--json before.json` → change → `--json after.json`).
Run with `--trials 3`: the model's choices vary run to run, so one trial can mislead.

## How it stays fair and safe

- `--check` proves each task: the hidden test **fails** on the original repo and **passes**
  with `solution/`; protected files are not touched by the solution; a wrong answer cannot
  pass an understanding task.
- The hidden test is copied in only **after** the agent finishes, so the agent cannot read or
  edit it.
- Every trial runs in its own temporary folder, deleted afterwards (`--keep` to inspect it).
- The harness runs in batch mode with `--mode accept_edits`: edits are allowed inside the
  temporary copy, **every shell command is refused**. The agent fixes code by reading and
  editing, not by running it.
- Cached Python bytecode is removed before grading (a same-size fix written within the same
  second would otherwise be graded as the old code).

## Adding a task

`tasks/NN_name/` with `repo/`, `task.json` (`prompt`, `category`, `unchanged`, and
`expect`/`expect_regex` for answers), `hidden_test.py`, `solution/`. Run `--check` before
using it.
