"""Run the trajectory dataset and save every run for offline checking.

For each item: copy its fixture into a fresh temporary folder, run the harness there with
the item's prompt, then save the session's events.jsonl and the files as the agent left
them. Checking happens afterwards, from the saved runs, so you can change your checker and
re-run it as often as you like without calling the model again.

Usage (from anywhere):
    venv/bin/python evals/trajectory/run.py                       # all 15 items
    venv/bin/python evals/trajectory/run.py --item traj_09_turn_off_debug
    venv/bin/python evals/trajectory/run.py --pause 60

Saved to evals/trajectory/runs/<timestamp>/:
    summary.json                 one entry per item: status and the tool sequence
    <item id>/events.jsonl       the session's events (the trajectory)
    <item id>/workspace/         the project files after the run (for outcome.test / unchanged)
    <item id>/run.json           status, exit code and the end of stderr
"""
import argparse
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent            # evals/trajectory/
HARNESS = HERE.parents[1]                         # the repo
AGENT = HARNESS / "agent.py"
DATASET = HERE / "dataset.jsonl"
FIXTURES = HERE / "fixtures"
RUNS = HERE / "runs"

TIMEOUT = 900                                     # seconds per item
SKIP = shutil.ignore_patterns(".git", "__pycache__")   # not worth saving


def load_items(only=None):
    """The dataset items, as dictionaries (optionally only the given ids)."""
    with open(DATASET, encoding="utf-8") as file:
        items = [json.loads(line) for line in file if line.strip()]
    if only:
        items = [item for item in items if item["id"] in only]
    return items


def make_workspace(item):
    """A fresh temporary copy of the item's fixture (never the fixture itself)."""
    ws = os.path.realpath(tempfile.mkdtemp(prefix=f"{item['id']}-"))
    shutil.copytree(FIXTURES / item["fixture"], ws, dirs_exist_ok=True)
    return ws


def data_dir(ws):
    """The harness's data folder for this workspace (same formula as agent_config.data_dir)."""
    key = hashlib.sha256(ws.encode()).hexdigest()[:12]
    return os.path.join(os.path.expanduser("~/.harness"), "projects", f"{os.path.basename(ws)}-{key}")


def run_agent(ws, prompt):
    """Run the harness once in `ws`.

    Returns (status, events_path, details): status is "ok", "crashed" or "timeout";
    events_path is None if no session file was found.
    """
    details = {}
    try:
        result = subprocess.run(
            [sys.executable, str(AGENT), "--mode", "accept_edits", "--profile", "development", prompt],
            cwd=ws, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=TIMEOUT,
        )
        status = "ok" if result.returncode == 0 else "crashed"
        details = {"exit_code": result.returncode, "stderr_tail": result.stderr[-1000:]}
    except subprocess.TimeoutExpired:
        status = "timeout"

    print(f'agent.log folder = {ws}')
    sessions = glob.glob(os.path.join(data_dir(ws), "sessions", "*.jsonl"))
    events_path = sessions[0] if len(sessions) == 1 else None
    if events_path is None:
        details["problem"] = f"expected 1 session file, found {len(sessions)}"
    return status, events_path, details


def tool_sequence(events_path):
    """The tool names in the order they were called (for the printed summary)."""
    with open(events_path, encoding="utf-8") as file:
        events = [json.loads(line) for line in file if line.strip()]
    return [e["tool_name"] for e in events if e["type"] == "action"]


def run_item(item, out_dir):
    """Run one item and save it. Always cleans up both temporary folders."""
    ws = make_workspace(item)
    try:
        status, events_path, details = run_agent(ws, item["prompt"])

        item_dir = out_dir / item["id"]
        item_dir.mkdir(parents=True)
        log = os.path.join(data_dir(ws), "agent.log")
        shutil.copytree(ws, item_dir / "workspace", ignore=SKIP)

        if os.path.exists(log):
            shutil.copy(log, item_dir / "agent.log")
        tools = []
        if events_path:
            shutil.copy(events_path, item_dir / "events.jsonl")
            tools = tool_sequence(events_path)

        record = {"id": item["id"], "status": status, "tools": tools, **details}
        with open(item_dir / "run.json", "w") as f:
            json.dump(record, f, indent=2)
        return record
    finally:
        shutil.rmtree(ws, ignore_errors=True)
        shutil.rmtree(data_dir(ws), ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(description="Run the trajectory dataset and save each run")
    parser.add_argument("--item", action="append", help="run only this item id (repeatable)")
    parser.add_argument("--pause", type=int, default=30,
                        help="seconds between items, so one item's rate limit does not spill into the next")
    args = parser.parse_args()

    items = load_items(args.item)
    if not items:
        sys.exit("no matching items")

    out_dir = RUNS / datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
    out_dir.mkdir(parents=True)
    print(f"saving runs to {out_dir}\n")

    summary = []

    # record = run_item(item, out_dir)
    # summary.append(record)
    # path = " → ".join(record["tools"]) or "(no tool calls)"
    # print(f"{record['status']:8} {item['id']}")
    # print(f"         {path}")
    # if record["status"] != "ok" or "problem" in record:
    #     print(f"         {record.get('problem', '')} {record.get('stderr_tail', '')[-300:]}")
    for n, item in enumerate(items):
        if n > 0:
            print(f"  (pausing {args.pause}s)")
            time.sleep(args.pause)

        record = run_item(item, out_dir)
        summary.append(record)
        path = " → ".join(record["tools"]) or "(no tool calls)"
        print(f"{record['status']:8} {item['id']}")
        print(f"         {path}")
        if record["status"] != "ok" or "problem" in record:
            print(f"         {record.get('problem', '')} {record.get('stderr_tail', '')[-300:]}")

    with open(out_dir / "summary.json", "w") as f:
        json.dump(summary, f, indent=2)
    ok = sum(r["status"] == "ok" for r in summary)
    print(f"\n{ok}/{len(summary)} runs finished normally; saved to {out_dir}")


if __name__ == "__main__":
    main()
