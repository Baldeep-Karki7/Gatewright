import logging
import os
import signal
import subprocess
from pathlib import Path

from agent_config import READ_MAX_CHARS, ROOT  # READ_MAX_CHARS comes from .env

logger = logging.getLogger(__name__)

READ_MAX_LINES = 2000      # default lines returned per call
READ_MAX_LINE_CHARS = 2000 # longer lines (minified files) are cut
SHELL_TIMEOUT = 30

_seen = {}
_reads = {}

def _mtime(full):
    return os.stat(full).st_mtime_ns

def remember(full):
    #Record that model has seen this file as it is now
    _seen[full] = _mtime(full)

def forget_reads():
    #forget everything the model has seen for tests
    _seen.clear()
    _reads.clear()

def forget_recent_reads():
    _reads.clear()

def safe_path(p):
    full = os.path.realpath(os.path.join(ROOT, p))
    if full != ROOT and not full.startswith(ROOT + os.sep):
        raise ValueError(f"path outside workspace {p}")
    return full

def list_dir(path = '.'):
    full = Path(safe_path(path.strip()))

    if not os.path.exists(full):
        return f"error: path {full} doesn't exist"

    if full.is_file():
        return f"error: {path} is a file not a folder. either use read_file or grep on it"

    try:
        result = subprocess.run(["find", full, "-maxdepth", "2", "-not", "-path", "*/.*"],
                                capture_output=True, text=True, timeout=10)
    except subprocess.TimeoutExpired:
         return f"error: listing {path} took too long. Call list_dir on a smaller subfolder."

    if result.returncode != 0 :
        return f"error: {result.stderr.strip()}"

    lines = []
    for line in sorted(result.stdout.splitlines()):
        if line == str(full):
            continue                                        # find also prints the folder itself
        name = os.path.relpath(line, ROOT)                  # shop/cart.py, not /Users/.../shop/cart.py
        if os.path.isdir(line):
            name += "/"
        lines.append(name)

    return "\n".join(lines) or "(empty folder)"

def write_file(file_name, text):

    full = safe_path(file_name)

    if os.path.exists(full):
        if full not in _seen:
            return (f"error: {file_name} already exists and you have not read it. "
                    "Read it first, or use edit_file to change part of it.")

        if _mtime(full) != _seen[full]:
            return (f"error: {file_name} changed since you last read it. "
                    "Read it again before replacing it.")
    with open(safe_path(file_name), 'w') as file:
        file.write(text)
    remember(full)
    return f"wrote the contents in the file {file_name}\n"

def read_file(file_name, offset=1, limit=READ_MAX_LINES):
    """Return lines offset..offset+limit-1 (1-based), capped in size.

    The text is returned exactly as stored (no line numbers) so it can be
    copied straight into edit_file. A note at the end says when anything was
    left out and how to read the rest.
    """
    offset = max(1, int(offset))
    limit = max(1, min(int(limit), READ_MAX_LINES))

    full = safe_path(file_name)

    with open(full, 'r') as file:
        lines = file.readlines()
    remember(full)

    total = len(lines)
    if total == 0:
        return "[empty file]"
    if offset > total:
        return f"error: offset {offset} is past the end of the file ({total} lines)"

    #lines already sent in this turn, file unchanged since: don't send them again
    want_end = min(offset + limit - 1, total)     #the last line this read would return
    seen = _reads.get(full)                       #(mtime, first line, last line) of the last read
    if seen and seen[0] == _mtime(full) and seen[1] <= offset and want_end <= seen[2]:
        del _reads[full]        #never block twice: asking again gets the real text
        return (f"[unchanged: you already read lines {seen[1]}-{seen[2]} of {file_name} in this turn "
                f"and the file has not changed since. Use that earlier result instead of reading it "
                f"again. If you no longer have it, call read_file again with the same arguments "
                f"and you will get the full text.]")

    out, size, cut_lines = [], 0, False
    end = offset - 1
    for line in lines[offset - 1 : offset - 1 + limit]:
        if len(line) > READ_MAX_LINE_CHARS:
            line = line[:READ_MAX_LINE_CHARS] + " [line truncated]\n"
            cut_lines = True
        if size + len(line) > READ_MAX_CHARS:
            break
        out.append(line)
        size += len(line)
        end += 1

    text = ''.join(out)
    notes = []
    if end < total:
        notes.append(f"showing lines {offset}-{end} of {total}. "
                     f"the file continues at offset={end + 1} if you need more")
    if cut_lines:
        notes.append("some long lines were cut")
    if notes:
        text += f"\n[truncated: {'; '.join(notes)}]"

    _reads[full] = (_mtime(full), offset, end)     #only a read that worked is remembered
    return text
    
def edit_file(file_name, old, new, multiple_replace = False):
    full = safe_path(file_name)
    with open(full,'r') as file:
        content = file.read()

    count = content.count(old)

    if count == 0:
        old_s, new_s = old.strip('\n'), new.strip('\n')
        count = content.count(old_s) if old_s else 0
        if count == 0:
            first = old_s.splitlines()[0] if old_s else ""
            hint = ("first line of old exists in the file"
                    if first and first in content
                    else "first line of old not found either")
            return f"error: old text not found ({hint}). Re-read the file and copy the lines exactly."
        old, new = old_s, new_s

    if count > 1 and not multiple_replace: 
        return f"error: text matches {count} time. Include more surrounding texts so it matches exactly once"

    #get the line number where content is
    position = content.index(old)

    start = content.count("\n", 0, position) + 1 #the position which old starts from

    #replace and write the file
    content = content.replace(old, new)
    with open(full, 'w') as file:
        file.write(content)
    remember(full)

    #get the snippet - start - 4 ---> start + new_lines in new + 4 -1
    new_lines = max(1, len(new.splitlines()))   #"a\nb\n" is 2 lines, not 3; "" (a deletion) is 1
    lines = content.splitlines()

    first = max(1, start - 4)
    last = min(len(lines), start + new_lines - 1 + 4)
    snippet = [f"{n:6}  {lines[n - 1]}" for n in range(first, last + 1)]

    return (f"ok: {file_name} edited. The lines around the change now (line numbers are not part of the file): \n"+ "\n".join(snippet))


#The only environment variables shell command get. Everything else including API kets loaded from the .env is left out
SHELL_ENV_KEYS = ("PATH", "HOME", "USER", "LANG", "LC_ALL", "TERM", "TMPDIR", "SHELL")

def shell_env():
    """A minimal environment for run_shell"""
    env = {k:os.environ[k] for k in SHELL_ENV_KEYS if k in os.environ}
    env.setdefault("PATH", "/usr/bin:/bin:/usr/sbin:/sbin")
    return env


def kill_group(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass # the group is already gone


def run_shell(command):

    # The gate (permissions/gate.py) has already asked the user when needed.
    proc = subprocess.Popen(
        command, shell=True, text=True, cwd=ROOT, env=shell_env(),
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, start_new_session=True
    )

    try:
        out, err = proc.communicate(timeout=SHELL_TIMEOUT)
    except subprocess.TimeoutExpired:
        kill_group(proc)

        try:
            proc.communicate(timeout=2)
        except subprocess.TimeoutExpired:
            pass

        return f"error: command timed out after {SHELL_TIMEOUT}"
    finally:
        kill_group(proc)

    return f"exit={proc.returncode}\nstdout:\n{out[:5000]}\nstderr:\n{err[:5000]}"



AGENT_FILES = ["agent.log", "events.jsonl", "history.json", ".agent/"]

def hide_agent_files(root):
    """Make sure .gitignore lists the agent's own files, creating the file if needed.

    Returns True if it added anything.
    """
    path = os.path.join(root, ".gitignore")
    text = ""
    if os.path.exists(path):
        with open(path) as f:
            text = f.read()

    listed = {line.strip().lstrip("/") for line in text.splitlines()}
    missing = [name for name in AGENT_FILES if name not in listed]
    if not missing:
        return False

    with open(path, "a") as f:
        if text and not text.endswith("\n"):
            f.write("\n")                  # don't glue onto the last existing line
        f.write("# agent files\n" + "\n".join(missing) + "\n")
    return True


def initialize_git():
    """Make sure ROOT is its own git repo and hides the agent's files.

    Returns True if git is usable, False otherwise.
    """
    try:
        # Is ROOT itself the top of a repo? (A parent folder's repo doesn't count.)
        r = subprocess.run(["git", "rev-parse", "--show-toplevel"],
                           capture_output=True, text=True, cwd=ROOT, check=False)
        own_repo = r.returncode == 0 and os.path.realpath(r.stdout.strip()) == ROOT

        if not own_repo:
            subprocess.run(["git", "init"], check=True, capture_output=True,
                           text=True, cwd=ROOT)

        # If the ignore rules changed, drop the snapshot index so it is rebuilt with them.
        if hide_agent_files(ROOT):
            index = os.path.join(ROOT, ".git", "agent-index")
            if os.path.exists(index):
                os.remove(index)

        return True

    except FileNotFoundError:
        logger.error("git is not installed; change reports disabled")
        return False
    except (subprocess.CalledProcessError, OSError) as e:
        logger.error("git setup failed: %s", e)
        return False

def snapshot():
    """Take a snapshot before and after the iteration in a .git/agent-index file"""
    env = {**os.environ, "GIT_INDEX_FILE": os.path.join(ROOT, ".git", "agent-index")}

    #no use using try except in snapshot
    stage_status = subprocess.run(["git", "add", "-A"], capture_output=True, check=True, env=env)

    if stage_status.returncode == 0:
        write_tree_status = subprocess.run(["git", "write-tree"],capture_output=True,text =True, env=env, check=True)
        return write_tree_status.stdout.strip()
    
    return None

def change_report(before, after):
    status = subprocess.run(["git", "diff", "--numstat","--no-renames", before, after], capture_output=True, text=True, check=False)

    if status.returncode != 0:
        logger.error("git diff failed %s", status.stderr)
        return None
    return status.stdout.strip()
   