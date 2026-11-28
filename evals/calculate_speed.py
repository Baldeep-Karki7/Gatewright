import re
from datetime import datetime

TIMESTAMP = re.compile(r"^(\d{4}-\d\d-\d\dT[\d:.]+)Z ")             # 2026-11-27T09:26:56.888Z
HTTP_STATUS = re.compile(r'HTTP Request: .* "HTTP/[\d.]+ (\d{3})')    # ... "HTTP/1.1 429 Too Many Requests"
RETRY_WAIT = re.compile(r"Retrying request .* in (\d+(?:\.\d+)?) seconds")
TOOL_MS = re.compile(r"TOOL name=\S+ .* ms=(\d+)")


def calculate_speed(log_path, session_id=None):
    """Where the time of one session went, read from agent.log.

    Returns a dictionary:
        seconds             last timestamp minus first timestamp: the whole task
        rate_limits         number of HTTP 429 (Too Many Requests) responses
        rate_limit_seconds  time spent waiting before retrying after a 429
        errors              other retried failures (500s, 503s, lost connections)
        error_seconds       time spent waiting before retrying after those
        tool_seconds        time spent running tools (the TOOL lines' ms=)
        model_seconds       the rest: the model thinking, plus the harness itself
    """
    session = f"session={session_id.strip()}" if session_id else ""   # "" is in every line
    first = last = None
    status = None               # the status of the last HTTP response: tells why a retry happened
    speed = {"seconds": 0.0, "rate_limits": 0, "rate_limit_seconds": 0.0,
             "errors": 0, "error_seconds": 0.0, "tool_seconds": 0.0, "model_seconds": 0.0}

    with open(log_path, "r", encoding="utf-8") as file:
        for line in file:
            if session not in line:
                continue

            t = TIMESTAMP.match(line)
            if t:
                when = datetime.fromisoformat(t.group(1))
                if first is None:
                    first = when        # remembered once: the start
                last = when             # overwritten every time: the end

            s = HTTP_STATUS.search(line)
            if s:
                status = s.group(1)
                if status == "429":
                    speed["rate_limits"] += 1

            w = RETRY_WAIT.search(line)
            if w:
                if status == "429":
                    speed["rate_limit_seconds"] += float(w.group(1))
                else:                   # a 5xx, or no response at all (connection error)
                    speed["errors"] += 1
                    speed["error_seconds"] += float(w.group(1))
                status = None

            ms = TOOL_MS.search(line)
            if ms:
                speed["tool_seconds"] += int(ms.group(1)) / 1000

    if first is not None:
        speed["seconds"] = (last - first).total_seconds()
    waiting = speed["rate_limit_seconds"] + speed["error_seconds"] + speed["tool_seconds"]
    speed["model_seconds"] = max(speed["seconds"] - waiting, 0.0)

    for name in ("seconds", "rate_limit_seconds", "error_seconds", "tool_seconds", "model_seconds"):
        speed[name] = round(speed[name], 3)
    return speed


if __name__ == "__main__":
    log_path = "evals/trajectory/runs/2026-11-28T21-06-14/traj_01_find_then_fix/agent.log"
    session_id = None

    for name, value in calculate_speed(log_path, session_id).items():
        print(f"{name:18} {value}")
