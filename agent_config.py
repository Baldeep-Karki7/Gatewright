import hashlib
import os
import sys

from dotenv import load_dotenv

from context import CHARS_PER_TOKEN

load_dotenv()  # must run before any os.environ read below

INTERACTIVE = sys.stdin.isatty()



def data_dir(root):
    """Return the workspace's data folder under ~/.harness, creating it if needed"""

    base = os.path.expanduser('~/.harness')
    key = hashlib.sha256(root.encode()).hexdigest()[:12]
    name = os.path.basename(root)

    path = os.path.join(base, "projects", f"{name}-{key}")
    os.makedirs(path, mode = 0o700, exist_ok=True)
    return path


def env_int(name, default, minimum = 1):
    raw = os.environ.get(name)
    if raw is None:
        return default

    try:
        value = int(raw)
    except ValueError:
        raise SystemExit(f"{name} must be a whole number, got {raw!r}")
    return max(minimum, value)


SYSTEM = (
    "You are a coding agent working in the user's workspace. "
     "Use todo_write only when the task needs three or more separate edits or "
    "actions; count them first. Two fixes is two steps: do them without a list. "
    "When you use it, call todo_write with the plan before any "
    "other tool. Keep exactly one item in_progress, update the list as you finish "
    "each step, and mark an item completed only after you have checked the work. "
    "Do not add a step for answering the user; the final answer is not a todo item. "
    "Skip the list for a single simple step. "
    "Inspect files before answering questions about them, but go straight to what "
    "you need: if the user names a file, like shop/cart.py, call read_file on that "
    "path first; never call list_dir to find a file the user already named. "
    "Do only what the user asked; don't read extra files or take extra actions. "
    "Be concise. Make the smallest edit that works."
)


#the ROOT resolves to directory from which the harness is called from
ROOT = os.path.realpath(".") 

#DATA_DIR is a directory under '~/.harness' that stores the data
DATA_DIR = data_dir(ROOT)

LOG_PATH = os.path.join(DATA_DIR, 'agent.log')

#the budget of the provider
#Max tokens sent per request. Groq on-demand allows 8000 tokens/min
#2000 for system promopt overhead
CONTEXT_BUDGET = env_int("HARNESS_CONTEXT_BUDGET", 6000, minimum=2000)

#One read_file result may use at most half the request budget, at the same
#chars-per-token rate fit_to_budget uses, so a full-size read always fits in one
#request with room left for the system prompt, tools and history.
#(Before: a fixed 16,000 chars ~ 5,300 tokens, which could never fit in 6,000.)
READ_MAX_CHARS = env_int("HARNESS_READ_MAX_CHARS",
                         (CONTEXT_BUDGET // 2) * CHARS_PER_TOKEN, minimum=1000)

#for rotating file handler, maxBytes for each file
LOG_MAX_BYTES = env_int("HARNESS_LOG_MAX_BYTES", 5 * 1024 * 1024, minimum = 10 * 1024)

#minimum 1 backup, maximum 3 backups
LOG_BACKUPS = env_int("HARNESS_LOG_BACKUPS", 3, minimum=1)



