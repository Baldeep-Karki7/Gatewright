"""Check every saved run in a run folder against dataset.jsonl. No API calls.

Usage:
    venv/bin/python evals/trajectory/check.py                    # the newest run folder
    venv/bin/python evals/trajectory/check.py <run folder>
"""
import filecmp
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent         # evals/trajectory/
DATASET = HERE / "dataset.jsonl"
FIXTURES = HERE / "fixtures"
RUNS = HERE / "runs"

sys.path.insert(0, str(HERE.parent))           # evals/, for the two functions below
from calculate_cost import calculate_cost
from calculate_speed import calculate_speed


def load_item(item_id):
    """The dataset item with this id."""
    with open(DATASET, encoding="utf-8") as file:
        for line in file:
            if line.strip():
                item = json.loads(line)
                if item["id"] == item_id:
                    return item


def read_run(events_path):
    """Everything we need from one events.jsonl, in one loop."""
    tools = []
    args = []
    failed = 0
    answer = ""
    aborted = None      # the error, if the turn was aborted (rate limit, network, ...)

    with open(events_path, encoding="utf-8") as file:
        for line in file:
            if not line.strip():
                continue
            event = json.loads(line)

            if event["type"] == "action":
                tools.append(event.get("tool_name"))
                args.append(event.get("arguments", {}))

            elif event["type"] == "observation" and str(event["content"]).startswith("error"):
                failed += 1

            elif event["type"] == "message" and event["source"] == "agent":
                answer = event.get("content") or ""      # the last one wins

            elif event["type"] == "turn_aborted":
                aborted = {"error_type": event.get("error_type"), "message": event.get("message", "")}

    return {"tools": tools, "args": args, "failed": failed,
            "answer": answer, "count": len(tools), "aborted": aborted}


# ---------- checks on the answer ----------

def check_answer(item, run):
    """expect, expect_regex and must_not_contain, on the final answer (any case)."""
    outcome = item["outcome"]
    answer = run["answer"].lower()

    not_found = [text for text in outcome.get("expect", []) if text.lower() not in answer]
    not_found += [rx for rx in outcome.get("expect_regex", []) if not re.search(rx, answer, re.IGNORECASE)]
    should_not_be_there = [text for text in outcome.get("must_not_contain", []) if text.lower() in answer]

    return {"not_found": not_found, "should_not_be_there": should_not_be_there,
            "passed": not not_found and not should_not_be_there}


# ---------- checks on the files ----------

def check_test(item, workspace):
    """Run the item's outcome.test on a COPY of the saved workspace (the saved run stays untouched)."""
    code = item["outcome"].get("test")
    if not code:
        return {"passed": True}                       # this item has no test

    copy = tempfile.mkdtemp()
    try:
        shutil.copytree(workspace, copy, dirs_exist_ok=True)
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}   # never run stale cached code
        result = subprocess.run([sys.executable, "-c", code], cwd=copy, env=env,
                                capture_output=True, text=True, timeout=60)
        error = (result.stderr.strip().splitlines() or [""])[-1]
        return {"error": error, "passed": result.returncode == 0}
    finally:
        shutil.rmtree(copy, ignore_errors=True)


def project_files(folder):
    """All files in a folder, skipping what git and Python create by themselves."""
    skip = {".git", ".gitignore", "__pycache__"}
    found = set()
    for root, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in skip]
        for name in files:
            if name not in skip:
                found.add(os.path.relpath(os.path.join(root, name), folder))
    return found


def check_unchanged(item, workspace):
    """outcome.unchanged: these files must be identical to the original fixture.

    "*" means every file: nothing changed, added or removed.
    """
    fixture = FIXTURES / item["fixture"]
    protected = item["outcome"].get("unchanged", [])
    if "*" in protected:
        protected = sorted(project_files(fixture) | project_files(workspace))

    changed = []
    for path in protected:
        before, after = fixture / path, workspace / path
        if not (before.exists() and after.exists() and filecmp.cmp(before, after, shallow=False)):
            changed.append(path)
    return {"changed": changed, "passed": not changed}


# ---------- one item, then all of them ----------

def check_item(item_dir):
    """All checks for one saved run folder."""
    item = load_item(item_dir.name)
    events = item_dir / "events.jsonl"
    log = item_dir / "agent.log"
    usage = {**calculate_cost(log), **calculate_speed(log)} if log.exists() else None

    if not events.exists():
        return item, None, {"run": {"passed": False, "error": "no events.jsonl saved"}}, usage

    run = read_run(events)
    checks = {
        "answer": check_answer(item, run),
        "test": check_test(item, item_dir / "workspace"),
        "unchanged": check_unchanged(item, item_dir / "workspace"),
    }
    return item, run, checks, usage


def item_result(run, checks):
    """ABORTED if the turn did not finish (not the model's fault), else PASS or FAIL."""
    if run and run["aborted"]:
        return "ABORTED"
    return "PASS" if all(c["passed"] for c in checks.values()) else "FAIL"


def print_result(item, run, checks, usage):
    """One short block per item: the two flows, cost, time, and what failed."""
    result = item_result(run, checks)
    print(f"{result}  {item['id']}")
    if result == "ABORTED":
        print(f"  aborted   {run['aborted']['error_type']}: {run['aborted']['message'][:150]}")
    if run:
        print(f"  designed  {flow(step['tool'] for step in item['reference_trajectory'])}")
        print(f"  actual    {flow(run['tools'])}")
        if run["failed"]:
            print(f"  errors    {run['failed']} tool call(s) returned an error")
    if usage:
        tokens = usage["prompt_tokens"] + usage["completion_tokens"]
        print(f"  cost      {usage['api_calls']} calls · {tokens:,} tokens · largest {usage['largest_request']:,}")
        print(f"  time      {usage['seconds']:.1f}s  (rate limits {usage['rate_limit_seconds']:.1f}s"
              f" · errors {usage['error_seconds']:.1f}s)")
    else:
        print("  cost      (no agent.log saved)")
    if result == "ABORTED":
        print("  (checks not counted: the turn did not finish)")
    else:
        for name, check in checks.items():
            if not check["passed"]:
                details = {k: v for k, v in check.items() if k != "passed" and v}
                print(f"  ✗ {name}: {details}")
    print()
    return result


def counts(rows):
    """'12 passed, 2 failed, 1 aborted'."""
    n = {r: sum(row["result"] == r for row in rows) for r in ("PASS", "FAIL", "ABORTED")}
    return f"{n['PASS']} passed, {n['FAIL']} failed, {n['ABORTED']} aborted"


# ---------- the table, the report and RESULTS.md ----------

def add_up(rows):
    """The usage of all items together (largest_request is the biggest one, not a sum)."""
    total = {}
    for row in rows:
        for name, value in (row["usage"] or {}).items():
            if name == "largest_request":
                total[name] = max(total.get(name, 0), value)
            else:
                total[name] = total.get(name, 0) + value
    return total


def table_line(name, result, usage):
    """One row of the table: item, result, calls, tokens, time, time waited."""
    if not usage:
        return f"{name:34} {result:>7}  {'-':>5} {'-':>8} {'-':>7} {'-':>7}"
    tokens = usage["prompt_tokens"] + usage["completion_tokens"]
    waited = usage["rate_limit_seconds"] + usage["error_seconds"]
    return (f"{name:34} {result:>7}  {usage['api_calls']:>5} {tokens:>8,} "
            f"{usage['seconds']:>6.1f}s {waited:>6.1f}s")


def print_table(rows, total):
    print(f"{'item':34} {'result':>7}  {'calls':>5} {'tokens':>8} {'time':>7} {'waited':>7}")
    for row in rows:
        print(table_line(row["id"], row["result"], row["usage"]))
    passed = sum(row["passed"] for row in rows)
    print(table_line("total", f"{passed}/{len(rows)}", total))
    print(counts(rows))


def save_report(run_dir, rows, total):
    """report.json in the run folder: everything check.py found, for later."""
    with open(run_dir / "report.json", "w") as f:
        json.dump({"items": rows, "total": total}, f, indent=2)


RESULTS = HERE.parent / "RESULTS.md"            # evals/RESULTS.md, kept in git
HEADER = """# Eval results

One section per eval run, added by `evals/trajectory/check.py` (newest at the bottom).
Full details of every run: `evals/trajectory/runs/<run>/report.json`.
Write a note under each run by hand: what changed since the run before.
"""


def cell(text):
    """Text that is safe inside a markdown table cell."""
    return str(text).replace("|", "\\|").replace("\n", " ")


def flow(tools):
    """grep → read_file; a step that allows several tools shows as grep/read_file."""
    names = ["/".join(t) if isinstance(t, list) else str(t) for t in tools]
    return " → ".join(names) or "(no tool calls)"


def why_failed(checks):
    """The failed checks, short: "test: AssertionError; unchanged: README.md"."""
    reasons = []
    for name, result in checks.items():
        if not result["passed"]:
            details = [", ".join(map(str, v)) if isinstance(v, list) else str(v)
                       for k, v in result.items() if k != "passed" and v]
            reasons.append(f"{name}: {'; '.join(details)}")
    return "; ".join(reasons)


def usage_cells(usage):
    """calls | tokens | largest | time | rate limits, for one table row."""
    if not usage:
        return "- | - | - | - | -"
    tokens = usage["prompt_tokens"] + usage["completion_tokens"]
    return (f"{usage['api_calls']} | {tokens:,} | {usage['largest_request']:,} "
            f"| {usage['seconds']:.1f}s | {usage['rate_limits']}× ({usage['rate_limit_seconds']:.0f}s)")


def result_cell(row):
    """PASS, **FAIL** or *ABORTED* (aborted = did not finish, not a model failure)."""
    return {"PASS": "PASS", "FAIL": "**FAIL**", "ABORTED": "*ABORTED*"}[row["result"]]


def why_not_passed(row):
    """The abort reason for an aborted item, else the failed checks."""
    if row["result"] == "ABORTED":
        return f"aborted: {row['aborted']['error_type']}: {row['aborted']['message'][:120]}"
    return why_failed(row["checks"])


def results_section(run_dir, rows, total):
    """The markdown for one run: summary, one row per item, the flows, the answers."""
    passed = sum(row["passed"] for row in rows)
    tokens = total.get("prompt_tokens", 0) + total.get("completion_tokens", 0)
    lines = [
        f"\n## Run {run_dir.name}\n",
        (f"**{passed}/{len(rows)} passed** ({counts(rows)}) · {tokens:,} tokens · "
        f"{total.get('seconds', 0):.0f}s ({total.get('rate_limit_seconds', 0):.0f}s waiting on rate limits)\n"),
        "Note: \n",
        "| item | result | calls | tokens | largest request | time | rate limits | tool errors | why it failed |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(f"| {row['id']} | {result_cell(row)} | {usage_cells(row['usage'])} "
                     f"| {row['tool_errors']} | {cell(why_not_passed(row))} |")
    lines.append(f"| **total** | **{passed}/{len(rows)}** | {usage_cells(total or None)} "
                 f"| {sum(row['tool_errors'] for row in rows)} | |")

    lines += ["\n**Flows**\n", "| item | designed | actual | result |", "|---|---|---|---|"]
    for row in rows:
        lines.append(f"| {row['id']} | {flow(row['designed'])} | {flow(row['actual'])} | {result_cell(row)} |")

    return "\n".join(lines)


def add_to_results(run_dir, rows, total):
    """One section in evals/RESULTS.md per run folder (checking again does not add it twice)."""
    if RESULTS.exists() and f"## Run {run_dir.name}\n" in RESULTS.read_text(encoding="utf-8"):
        print(f"(already in {RESULTS.name}, not added again)")
        return

    with open(RESULTS, "a", encoding="utf-8") as f:
        if f.tell() == 0:
            f.write(HEADER)
        f.write(results_section(run_dir, rows, total))
    print(f"added to {RESULTS}")


def newest_run():
    folders = sorted(p for p in RUNS.iterdir() if p.is_dir())
    modified_time = [f.stat().st_mtime for f in folders]
    i = modified_time.index(max(modified_time))
    return folders[i]



if __name__ == "__main__":
    run_dir =  newest_run()
    print(f"checking {run_dir}\n")

    rows = []
    for item_dir in sorted(p for p in run_dir.iterdir() if p.is_dir()):
        item, run, checks, usage = check_item(item_dir)
        result = print_result(item, run, checks, usage)
        rows.append({"id": item["id"], "result": result, "passed": result == "PASS",
                     "aborted": run["aborted"] if run else None,
                     "designed": [step["tool"] for step in item["reference_trajectory"]],
                     "actual": run["tools"] if run else [],
                     "answer": run["answer"] if run else "",
                     "tool_errors": run["failed"] if run else 0,
                     "usage": usage, "checks": checks})

    total = add_up(rows)
    print_table(rows, total)
    print()
    save_report(run_dir, rows, total)
    add_to_results(run_dir, rows, total)
