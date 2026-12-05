"""write_file: new files are fine; an EXISTING file may only be replaced after a read.

  - refused unless the model read it in this session
  - refused again if the file changed after that read
  - files the model just wrote or edited are fine

Every test runs in its own temporary folder (never in the repo).
Run from the repo root: venv/bin/python -m pytest tests/test_write_file.py -v
"""
import pytest

import utils
from tests.conftest import changed_by_someone_else, contents, make_file, numbered_lines
from utils import edit_file, forget_reads, forget_recent_reads, read_file, write_file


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
    assert edit_file("cfg.py", "DEBUG = False", "DEBUG = True").startswith("ok")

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
