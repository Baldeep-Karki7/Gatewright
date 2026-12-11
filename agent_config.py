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
    "You are a coding agent working in the user's workspace. Do only what the user asked, "
    "with the fewest tool calls that do it well. Be concise.\n"
    "\n"
    "Finding things:\n"
    "- If the user names a file, open it with read_file directly. Do not search for it first.\n"
    "- To find where some text or code is, use grep. grep searches inside files, not file names.\n"
    "- To see which files exist, use list_dir.\n"
    "- A grep with no matches is a final answer: the text is not there. Do not repeat the same search.\n"
    "- Read a file before answering questions about it. Do not read files the task does not need.\n"
    "\n"
    "Changing files:\n"
    "- Use edit_file for changes and copy old exactly from what read_file returned. "
    "Make the smallest edit that works.\n"
    "- edit_file returns the changed lines with the lines around them. "
    "Do not read the file again just to check an edit.\n"
    "- Use write_file only for new files or to replace a whole file.\n"
    "\n"
    "Plans:\n"
    "- When the user asks for a plan, or the task has three or more steps, call todo_write FIRST, "
    "before any other tool. Mark an item in_progress before starting it and completed right after "
    "finishing and checking it. Skip the list for a single simple step.\n"
    "\n"
    "Use tool names exactly as given (read_file, not repo_browser.read_file). "
    "When the task is done, answer the user in plain text."
)

#the ROOT resolves to directory from which the harness is called from
ROOT = os.path.realpath(".") 

#DATA_DIR is a directory under '~/.harness' that stores the data
DATA_DIR = data_dir(ROOT)

LOG_PATH = os.path.join(DATA_DIR, 'agent.log')

#the budget of the provider
#Max tokens sent per request. Groq on-demand allows 8000 tokens/min
#2000 for system promopt overhead
CONTEXT_BUDGET = env_int("HARNESS_CONTEXT_BUDGET", 8000, minimum=2000)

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



MODEL_NAME = os.environ.get("GEMINI_MODEL_NAME")