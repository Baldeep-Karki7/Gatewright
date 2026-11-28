import re


def calculate_cost(log_path, session_id = None):
    """Cost of one session, read from the MODEL call lines in agent.log.

    With session_id=None every session in the log is counted (a saved eval run has only one).

    Returns a dictionary:
        api_calls          number of API calls
        prompt_tokens      tokens sent, added up over all calls
        completion_tokens  tokens the model wrote, added up over all calls
        largest_request    the biggest single prompt (how close it came to the limit)
    """
    
    session = f"session={session_id.strip()}" if session_id else ""   # "" is in every line: count them all
    cost = {"api_calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "largest_request": 0}

    with open(log_path, "r", encoding="utf-8") as file:
        for line in file:
            if "MODEL call" not in line or session not in line:
                continue

            cost["api_calls"] += 1

            p = re.search(r"prompt_tokens = (\d+)", line)
            if p:
                prompt = int(p.group(1))
                cost["prompt_tokens"] += prompt
                cost["largest_request"] = max(cost["largest_request"], prompt)

            c = re.search(r"completion_tokens = (\d+)", line)
            if c:
                cost["completion_tokens"] += int(c.group(1))

    return cost


if __name__ == "__main__":
    log_path = "evals/trajectory/runs/2026-11-28T21-06-14/traj_01_find_then_fix/agent.log"
    session_id = None

    for name, value in calculate_cost(log_path, session_id).items():
        print(f"{name:18} {value}")
