"""Mini SWE-bench: run the harness on small coding tasks and grade the outcome.

Each task in tasks/<id>/ has:
  repo/            the starting files (copied to a fresh temporary folder)
  task.json        the prompt (the "issue") and how to grade it
  hidden_test.py   tests the agent never sees; copied in only AFTER the run
  solution/        a reference fix, used by --check to prove the task is fair

Usage (from the repo root):
  venv/bin/python evals/minibench/run.py --check              # validate tasks, no API calls
  venv/bin/python evals/minibench/run.py                      # all 15 tasks, 1 trial each
  venv/bin/python evals/minibench/run.py --task 03_divide_by_zero --trials 3
  venv/bin/python evals/minibench/run.py --json results.json

Safety: every run happens in its own temporary copy; the harness runs in batch
mode (stdin closed) with --mode accept_edits, so file edits are allowed inside
that copy but every shell command is refused.
"""
import argparse
import fnmatch
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
AGENT = os.path.join(REPO, "agent.py")
TASKS = os.path.join(HERE, "tasks")
PYTHON = sys.executable

sys.path.insert(0, os.path.dirname(HERE))          # evals/: your cost and speed functions
from calculate_cost import calculate_cost           # noqa: E402
from calculate_speed import calculate_speed         # noqa: E402

IGNORE = (".git", ".gitignore", "__pycache__", ".pytest_cache")   # made by git / the harness / pytest


# ---------- helpers ------------------------------------------------------------

def load_tasks(only=None):
    tasks = []
    for path in sorted(glob.glob(os.path.join(TASKS, "*", "task.json"))):
        with open(path) as f:
            t = json.load(f)
        t["dir"] = os.path.dirname(path)
        if not only or t["id"] in only:
            tasks.append(t)
    return tasks


def fresh_copy(task):
    ws = os.path.realpath(tempfile.mkdtemp(prefix=f"minibench-{task['id']}-"))
    shutil.copytree(os.path.join(task["dir"], "repo"), ws, dirs_exist_ok=True)
    return ws


def file_hashes(root):
    """{relative path: sha256} for every file, skipping git/harness/pytest leftovers."""
    out = {}
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in IGNORE]
        for name in files:
            if name in IGNORE:
                continue
            path = os.path.join(folder, name)
            with open(path, "rb") as f:
                out[os.path.relpath(path, root)] = hashlib.sha256(f.read()).hexdigest()
    return out


def unchanged_ok(task, before, after):
    """True if every protected file is byte-identical (and, for "*", no file was added)."""
    patterns = task.get("unchanged", [])
    if "*" in patterns:
        return before == after
    protected = [p for p in before if any(fnmatch.fnmatch(p, pat) for pat in patterns)]
    return all(after.get(p) == before[p] for p in protected)


def run_hidden_test(task, ws):
    src = os.path.join(task["dir"], "hidden_test.py")
    if not os.path.exists(src):
        return None
    shutil.copy(src, os.path.join(ws, "_minibench_hidden_test.py"))
    # Never trust cached bytecode: a fix that keeps the file the same size within the
    # same second would otherwise run the OLD code (found with 07_fizzbuzz_order).
    for cache in glob.glob(os.path.join(ws, "**", "__pycache__"), recursive=True):
        shutil.rmtree(cache, ignore_errors=True)
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    r = subprocess.run([PYTHON, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                        "_minibench_hidden_test.py"],
                       cwd=ws, env=env, capture_output=True, text=True, timeout=120)
    return r.returncode == 0


def answer_ok(task, answer):
    if "expect" not in task and "expect_regex" not in task:
        return None
    text = (answer or "").lower()
    ok = all(e.lower() in text for e in task.get("expect", []))
    ok = ok and all(re.search(rx, text, re.I) for rx in task.get("expect_regex", []))
    return ok


def data_dir(ws):
    """Same formula as agent_config.data_dir: where the harness keeps this run's logs."""
    key = hashlib.sha256(ws.encode()).hexdigest()[:12]
    return os.path.join(os.path.expanduser("~/.harness"), "projects", f"{os.path.basename(ws)}-{key}")


def read_session(ddir):
    """(session_id, events) of the single session the harness created in ddir."""
    files = glob.glob(os.path.join(ddir, "sessions", "*.jsonl"))
    if len(files) != 1:
        return None, []
    events = [json.loads(l) for l in open(files[0]) if l.strip()]
    return os.path.basename(files[0])[:-len(".jsonl")], events


# ---------- one trial ----------------------------------------------------------

def run_trial(task, keep=False):
    ws = fresh_copy(task)
    before = file_hashes(ws)
    try:
        proc = subprocess.run(
            [PYTHON, AGENT, "--mode", "accept_edits", "--profile", "development", task["prompt"]],
            cwd=ws, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=900)
        ddir = data_dir(ws)
        session, events = read_session(ddir)

        # grade: protected files first, before pytest creates its own files
        checks = {"unchanged": unchanged_ok(task, before, file_hashes(ws))}
        answers = [e["content"] for e in events
                   if e["type"] == "message" and e["source"] == "agent" and e["content"]]
        answer = answers[-1] if answers else ""
        if (a := answer_ok(task, answer)) is not None:
            checks["answer"] = a
        if (t := run_hidden_test(task, ws)) is not None:
            checks["tests"] = t

        log = os.path.join(ddir, "agent.log")
        cost = calculate_cost(log, session) if session and os.path.exists(log) else {}
        speed = calculate_speed(log, session) if session and os.path.exists(log) else {}
        tools = {}
        for e in events:
            if e["type"] == "action":
                tools[e["tool_name"]] = tools.get(e["tool_name"], 0) + 1

        return {
            "task": task["id"],
            "passed": bool(session) and all(checks.values()),
            "checks": checks,
            "aborted": any(e["type"] == "turn_aborted" for e in events),
            "tools": tools,
            **cost, **speed,
            "answer": answer[:500],
            "exit_code": proc.returncode,
            "workspace": ws if keep else None,
        }
    finally:
        if not keep:
            shutil.rmtree(ws, ignore_errors=True)
            shutil.rmtree(data_dir(ws), ignore_errors=True)


# ---------- --check: prove every task is fair, without the model -------------------

def check_tasks(tasks):
    all_ok = True
    for t in tasks:
        problems = []
        ws = fresh_copy(t)
        try:
            before = file_hashes(ws)
            if os.path.exists(os.path.join(t["dir"], "hidden_test.py")):
                if run_hidden_test(t, ws):
                    problems.append("hidden test already PASSES on the unfixed repo")
                os.remove(os.path.join(ws, "_minibench_hidden_test.py"))
                shutil.copytree(os.path.join(t["dir"], "solution"), ws, dirs_exist_ok=True)
                if not unchanged_ok(t, before, file_hashes(ws)):
                    problems.append("reference solution changes a protected file")
                if not run_hidden_test(t, ws):
                    problems.append("hidden test FAILS with the reference solution")
            if answer_ok(t, t.get("reference_answer")) is False:
                problems.append("reference answer does not meet expect/expect_regex")
            if answer_ok(t, "I could not find it.") is True:
                problems.append("a wrong answer would still pass")
        finally:
            shutil.rmtree(ws, ignore_errors=True)
        all_ok = all_ok and not problems
        print(f"{'ok ' if not problems else 'BAD'} {t['id']:26} {t['category']:13} " + "; ".join(problems))
    print("\nall tasks valid" if all_ok else "\nsome tasks need fixing")
    return all_ok


# ---------- main -----------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description="Mini SWE-bench for the harness")
    ap.add_argument("--task", action="append", help="run only this task id (repeatable)")
    ap.add_argument("--trials", type=int, default=1, help="runs per task (for pass^k)")
    ap.add_argument("--pause", type=int, default=30, help="seconds between runs (rate limits)")
    ap.add_argument("--check", action="store_true", help="validate the tasks; no API calls")
    ap.add_argument("--keep", action="store_true", help="keep the temporary workspaces")
    ap.add_argument("--json", help="write all results to this file")
    args = ap.parse_args()

    tasks = load_tasks(args.task)
    if not tasks:
        sys.exit("no matching tasks")
    if args.check:
        sys.exit(0 if check_tasks(tasks) else 1)

    results, first = [], True
    for t in tasks:
        for trial in range(1, args.trials + 1):
            if not first:
                time.sleep(args.pause)
            first = False
            r = run_trial(t, keep=args.keep)
            results.append(r)
            checks = " ".join(f"{k}={'✓' if v else '✗'}" for k, v in r["checks"].items())
            print(f"{'PASS' if r['passed'] else 'FAIL'} {t['id']:26} trial {trial}  {checks:32} "
                  f"calls={r.get('api_calls', 0):2} tokens={r.get('prompt_tokens', 0):6} "
                  f"{r.get('seconds', 0):5.1f}s 429s={r.get('rate_limits', 0)}"
                  f"{'  ABORTED' if r['aborted'] else ''}", flush=True)

    # ---- summary
    by_task = {}
    for r in results:
        by_task.setdefault(r["task"], []).append(r["passed"])
    n = len(by_task)
    pass_any = sum(any(v) for v in by_task.values())
    pass_all = sum(all(v) for v in by_task.values())

    def avg(key):
        vals = [r.get(key, 0) for r in results]
        return sum(vals) / len(vals)

    print(f"\n=== mini SWE-bench: {n} tasks x {args.trials} trial(s)")
    if args.trials == 1:
        print(f"score               {pass_all}/{n}  ({100 * pass_all / n:.0f}%)")
    else:
        print(f"pass@{args.trials} (any trial) {pass_any}/{n}")
        print(f"pass^{args.trials} (every trial) {pass_all}/{n}   <- the reliability score")
    print(f"avg API calls       {avg('api_calls'):.1f}")
    print(f"avg prompt tokens   {avg('prompt_tokens'):.0f}")
    print(f"avg time            {avg('seconds'):.1f} s   (of which waiting on 429s {avg('seconds_waiting'):.1f} s)")
    print(f"aborted runs        {sum(r['aborted'] for r in results)}/{len(results)}")
    failed = [t for t, v in by_task.items() if not all(v)]
    if failed:
        print("not passed every time:", ", ".join(failed))
    if args.json:
        with open(args.json, "w") as f:
            json.dump(results, f, indent=2)
        print(f"results written to {args.json}")


if __name__ == "__main__":
    main()
