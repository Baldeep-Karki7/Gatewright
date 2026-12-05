import os
import subprocess

import utils   # read utils.ROOT at call time, so tests can point it at a temporary folder

GREP_MAX_RESULTS = 100     # lines (or files) returned per search
GREP_MAX_LINE = 300        # longer matching lines (minified files) are cut
GREP_MAX_CHARS = 6000      # whole result (~1,500 tokens), whichever cap is hit first
GREP_TIMEOUT = 10          # seconds
GREP_MAX_CONTEXT = 5       # most lines of context allowed on each side of a match

def no_matches(pattern, path, file_glob):
    #did the model search for a file Name?
    name = pattern.replace("\\", "")
    r = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"],
                       cwd = utils.ROOT, env=utils.shell_env(),
                       stdin=subprocess.DEVNULL,
                       capture_output=True, text=True, timeout=GREP_TIMEOUT)

    #the filenames that matched the pattern in the working directory
    files = [f for f in r.stdout.splitlines() if f == name or f.endswith("/" + name)]

    if files:
        return (f"no text matches '{pattern}' inside the files. But a file with that name exists: "
                f"{', '.join(files[:5])}. grep searches file contents, not file names. "
                f"To open it, call read_file(\"{files[0]}\").")

    #if no matching filenames found, this is a real not found
    where = (path or ".") + (f", files: {file_glob}" if file_glob else "")
    return (f"no matches for '{pattern}' (searched: {where}). This search is complete: the text is not "
            f"in those files. Do not repeat it; try a different pattern or answer with what you know.")



def grep(pattern: str, path=".", file_glob=None, ignore_case=False, output="lines", context=0):
    """Search the workspace for a regular expression (git grep, no shell).

    pattern      extended regular expression (POSIX ERE), e.g. "def call_llm"
    path         folder or file to search, relative to the workspace
    file_glob    only search files matching this, e.g. "*.py" or "tests/*.py"
    ignore_case  match upper and lower case alike
    output       "lines" (file:line:text), "files" (names only) or "count"
    context      lines to show before and after each match (lines output only)

    Gitignored files are never searched. Results stop at GREP_MAX_RESULTS lines or
    GREP_MAX_CHARS characters, whichever comes first.
    """

    #default mode is lines
    # validate the arguments
    if not isinstance(pattern, str) or not pattern:
        return "error: pattern must be a non-empty string"

    modes = {"lines": "-n", "files": "-l", "count": "-c"}
    if output not in modes:
        return f"error: output must be one of {', '.join(modes)}"

    # check the path is inside the workspace
    full = utils.safe_path(path)   # raises if outside the workspace
    if not os.path.exists(full):
        return f"error: {path} doesn't exist"
    target = os.path.relpath(full, utils.ROOT)

    if file_glob:
        if file_glob.startswith((":", "/")) or ".." in file_glob:
            return "error: file_glob must be a plain pattern like *.py"
        prefix = "" if target == "." else f"{target}/"
        if "/" not in file_glob:
            # a bare name pattern ("*.py", "utils.py"): match at any depth
            target = f":(glob){prefix}**/{file_glob}"
        else:
            # a path pattern ("tests/*.py", "**/*.py"): as written, ** = any folders
            target = f":(glob){prefix}{file_glob}"

    args = ["git", "--no-pager", "grep", "--untracked", "-I", "--no-color", "-E", modes[output]]
    if ignore_case:
        args.append("-i")
    if output == "lines" and context:
        args.append(f"-C{max(0, min(int(context), GREP_MAX_CONTEXT))}")
    # Must stay LAST: after "--" git reads everything as a path, never as an option.
    args += ["-e", pattern, "--", target]

    try:
        r = subprocess.run(args, cwd=utils.ROOT, env=utils.shell_env(), stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, timeout=GREP_TIMEOUT)
    except subprocess.TimeoutExpired:
        return f"error: search timed out after {GREP_TIMEOUT}s; use a simpler pattern or a narrower path"

    if r.returncode == 1:
        return no_matches(pattern, path, file_glob)
    if r.returncode != 0:
        reason = (r.stderr.strip().splitlines() or ["unknown error"])[-1]
        return f"error: {reason}"

    results = r.stdout.splitlines()
    shown, size = [], 0
    for line in results[:GREP_MAX_RESULTS]:
        if len(line) > GREP_MAX_LINE:
            line = line[:GREP_MAX_LINE] + " [line truncated]"
        if size + len(line) + 1 > GREP_MAX_CHARS:     # +1 for the newline that joins lines
            break
        shown.append(line)
        size += len(line) + 1

    text = "\n".join(shown)
    left = len(results) - len(shown)
    if left:
        text += (f"\n[truncated: {left} more results not shown. "
                 "Narrow the search with path, file_glob or a more specific pattern]")
    return text
