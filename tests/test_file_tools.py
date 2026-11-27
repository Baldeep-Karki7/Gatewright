"""read_file, and the rule that write_file may only replace a file the model has read.

read_file:
  - returns the text exactly as stored, in pages of at most 2,000 lines
  - stops early at the character cap, and cuts very long lines
  - ends with a [truncated: ...] note saying how to read the rest
write_file on an EXISTING file:
  - refused unless the model read it in this session
  - refused again if the file changed after that read
  - new files, and files the model just wrote or edited, are fine

Every test runs in its own temporary folder (never in the repo).
Run from the repo root: venv/bin/python -m pytest tests/test_file_tools.py -v
"""
import os

import pytest

import utils
from utils import edit_file, forget_reads, read_file, write_file


# ---------- helpers --------------------------------------------------------

@pytest.fixture(autouse=True)
def workspace(tmp_path, monkeypatch):
    """Point the file tools at a fresh empty folder; forget past reads."""
    root = os.path.realpath(tmp_path)          # macOS: /var -> /private/var
    monkeypatch.setattr(utils, "ROOT", root)
    forget_reads()
    yield root
    forget_reads()


def make_file(workspace, name, text):
    """Create a file directly, the way a user or another program would."""
    path = os.path.join(workspace, name)
    with open(path, "w") as f:
        f.write(text)
    return path


def contents(workspace, name):
    with open(os.path.join(workspace, name)) as f:
        return f.read()


def changed_by_someone_else(path, text):
    """Rewrite the file and give it a clearly newer modification time."""
    with open(path, "w") as f:
        f.write(text)
    st = os.stat(path)
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000_000))


def numbered_lines(n):
    return "".join(f"line {i}\n" for i in range(1, n + 1))


# ---------- read_file: what comes back --------------------------------------

def test_a_small_file_is_returned_exactly(workspace):
    make_file(workspace, "a.py", "x = 1\n    y = 2\n")

    assert read_file("a.py") == "x = 1\n    y = 2\n", "text must be unchanged (no line numbers)"


def test_an_empty_file_says_so(workspace):
    make_file(workspace, "empty.txt", "")

    assert read_file("empty.txt") == "[empty file]"


def test_offset_and_limit_return_just_those_lines(workspace):
    make_file(workspace, "n.txt", numbered_lines(10))

    result = read_file("n.txt", offset=4, limit=3)

    assert result.startswith("line 4\nline 5\nline 6\n")
    assert "line 7" not in result.split("[truncated")[0]


def test_a_long_file_stops_at_2000_lines_and_says_where_to_continue(workspace, monkeypatch):
    monkeypatch.setattr(utils, "READ_MAX_CHARS", 1_000_000)   # test the LINE limit, not the size cap
    make_file(workspace, "long.txt", numbered_lines(2500))

    result = read_file("long.txt")

    assert "line 2000\n" in result and "line 2001" not in result.split("[truncated")[0]
    assert "showing lines 1-2000 of 2500" in result
    assert "offset=2001" in result


def test_reading_from_the_given_offset_continues_the_file(workspace):
    make_file(workspace, "long.txt", numbered_lines(2500))

    result = read_file("long.txt", offset=2001)

    assert result.startswith("line 2001\n")
    assert result.endswith("line 2500\n"), "the last page has no truncation note"


def test_the_character_cap_stops_a_read_early(workspace, monkeypatch):
    monkeypatch.setattr(utils, "READ_MAX_CHARS", 50)
    make_file(workspace, "n.txt", numbered_lines(100))

    result = read_file("n.txt")
    text = result.split("\n[truncated")[0]

    assert len(text) <= 50
    assert "[truncated: showing lines 1-" in result


def test_a_very_long_line_is_cut(workspace):
    make_file(workspace, "min.js", "x" * 5000 + "\n")

    result = read_file("min.js")

    assert "[line truncated]" in result
    assert "some long lines were cut" in result
    assert len(result) < 2200


def test_an_offset_past_the_end_is_an_error(workspace):
    make_file(workspace, "n.txt", numbered_lines(3))

    assert read_file("n.txt", offset=10).startswith("error: offset 10 is past the end")


def test_a_file_outside_the_workspace_cannot_be_read(workspace):
    with pytest.raises(ValueError, match="outside workspace"):
        read_file("../../etc/hosts")


# ---------- write_file: new files -------------------------------------------

def test_a_new_file_can_be_written(workspace):
    result = write_file("new.py", "print('hi')\n")

    assert not result.startswith("error")
    assert contents(workspace, "new.py") == "print('hi')\n"


# ---------- write_file: existing files need a read first ---------------------

def test_an_unread_existing_file_is_not_overwritten(workspace):
    # The README accident: the model wrote over a file it had never looked at.
    make_file(workspace, "README.md", "# My real project\n")

    result = write_file("README.md", "# Simple Calculator\n")

    assert result.startswith("error")
    assert "have not read it" in result
    assert contents(workspace, "README.md") == "# My real project\n", "the file must be untouched"


def test_after_reading_a_file_it_can_be_replaced(workspace):
    make_file(workspace, "notes.md", "old\n")
    read_file("notes.md")

    result = write_file("notes.md", "new\n")

    assert not result.startswith("error")
    assert contents(workspace, "notes.md") == "new\n"


def test_a_file_changed_after_reading_must_be_read_again(workspace):
    path = make_file(workspace, "notes.md", "version 1\n")
    read_file("notes.md")
    changed_by_someone_else(path, "version 2, edited by the user\n")

    result = write_file("notes.md", "model's version\n")

    assert result.startswith("error")
    assert "changed since you last read it" in result
    assert contents(workspace, "notes.md") == "version 2, edited by the user\n", \
        "the user's change must not be lost"


def test_reading_again_after_a_change_allows_the_write(workspace):
    path = make_file(workspace, "notes.md", "version 1\n")
    read_file("notes.md")
    changed_by_someone_else(path, "version 2\n")
    read_file("notes.md")

    assert not write_file("notes.md", "version 3\n").startswith("error")


def test_a_file_the_model_just_wrote_can_be_written_again(workspace):
    write_file("draft.md", "first\n")

    result = write_file("draft.md", "second\n")

    assert not result.startswith("error"), "the model knows what it just wrote"
    assert contents(workspace, "draft.md") == "second\n"


def test_a_file_the_model_just_edited_can_be_written(workspace):
    make_file(workspace, "cfg.py", "DEBUG = False\n")
    assert edit_file("cfg.py", "DEBUG = False", "DEBUG = True") == "ok"

    assert not write_file("cfg.py", "DEBUG = True\nLEVEL = 2\n").startswith("error")


def test_a_partial_read_counts_as_reading(workspace):
    # Documented limit of this design: reading one page is enough to replace the file.
    make_file(workspace, "long.txt", numbered_lines(2500))
    read_file("long.txt", offset=1, limit=10)

    assert not write_file("long.txt", "short\n").startswith("error")


def test_the_same_file_by_another_path_is_still_recognised(workspace):
    make_file(workspace, "notes.md", "old\n")
    read_file("./notes.md")

    assert not write_file("notes.md", "new\n").startswith("error"), \
        "./notes.md and notes.md are the same file"


def test_forgetting_reads_requires_reading_again(workspace):
    make_file(workspace, "notes.md", "old\n")
    read_file("notes.md")

    forget_reads()                                   # like a restart or --resume

    assert write_file("notes.md", "new\n").startswith("error")
