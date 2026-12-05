"""edit_file: replace one exact piece of text, and show the lines around the change.

  - old must match exactly once, unless multiple_replace is set
  - no match: an error with a hint (does the first line of old exist?)
  - old/new with extra blank lines at the ends still match (they are stripped)
  - an empty new deletes the text
  - the result shows the changed lines plus 4 lines before and after, numbered
  - the edited file counts as "read", so write_file may replace it afterwards

Every test runs in its own temporary folder (never in the repo).
Run from the repo root: venv/bin/python -m pytest tests/test_edit_file.py -v
"""
import pytest

from tests.conftest import contents, make_file, numbered_lines
from utils import edit_file, write_file


# ---------- a single edit ---------------------------------------------------

def test_the_text_is_replaced_and_the_result_says_ok(workspace):
    make_file(workspace, "cfg.py", "DEBUG = True\nLEVEL = 1\n")

    result = edit_file("cfg.py", "DEBUG = True", "DEBUG = False")

    assert result.startswith("ok: cfg.py edited")
    assert contents(workspace, "cfg.py") == "DEBUG = False\nLEVEL = 1\n"


def test_an_empty_new_deletes_the_text(workspace):
    make_file(workspace, "p.py", "def keep():\n    pass\n\ndef old():\n    pass\n")

    edit_file("p.py", "\ndef old():\n    pass\n", "")

    assert contents(workspace, "p.py") == "def keep():\n    pass\n"


def test_extra_blank_lines_around_old_still_match(workspace):
    """The model often adds a newline at the end of old; the file may not have one."""
    make_file(workspace, "a.py", "x = 1\ny = 2")              # no newline at the end

    result = edit_file("a.py", "y = 2\n", "y = 3\n")

    assert result.startswith("ok")
    assert contents(workspace, "a.py") == "x = 1\ny = 3"


# ---------- old not found ---------------------------------------------------

def test_old_not_found_is_an_error_and_the_file_is_unchanged(workspace):
    make_file(workspace, "a.py", "x = 1\n")

    result = edit_file("a.py", "z = 9", "z = 0")

    assert result.startswith("error: old text not found")
    assert "first line of old not found either" in result
    assert contents(workspace, "a.py") == "x = 1\n"


def test_the_hint_says_when_only_the_first_line_matches(workspace):
    """The first line is right but a later one is not: usually wrong indentation."""
    make_file(workspace, "a.py", "def f():\n    return 1\n")

    result = edit_file("a.py", "def f():\n  return 1", "def f():\n  return 2")

    assert "first line of old exists in the file" in result


# ---------- old found more than once ----------------------------------------

def test_several_matches_are_refused_without_multiple_replace(workspace):
    make_file(workspace, "a.py", "x = 0\nx = 0\nx = 0\n")

    result = edit_file("a.py", "x = 0", "x = 1")

    assert result.startswith("error: text matches 3 time")
    assert contents(workspace, "a.py") == "x = 0\nx = 0\nx = 0\n", "nothing may change"


def test_multiple_replace_changes_every_match(workspace):
    """A rename inside one file (traj_03): one call instead of one per use."""
    make_file(workspace, "cart.py", "from p import get_price\n\nget_price('a')\nget_price('b')\n")

    result = edit_file("cart.py", "get_price", "price_of", multiple_replace=True)

    assert result.startswith("ok")
    assert "get_price" not in contents(workspace, "cart.py")
    assert contents(workspace, "cart.py").count("price_of") == 3


# ---------- the snippet in the result ----------------------------------------

def test_the_snippet_shows_4_lines_before_and_after(workspace):
    make_file(workspace, "n.txt", numbered_lines(20))

    result = edit_file("n.txt", "line 10\n", "LINE TEN\n")

    assert "    10  LINE TEN" in result
    assert "     6  line 6" in result and "    14  line 14" in result
    assert "     5  line 5" not in result and "    15  line 15" not in result


def test_the_snippet_covers_every_new_line(workspace):
    make_file(workspace, "n.txt", numbered_lines(20))

    result = edit_file("n.txt", "line 10\n", "a\nb\nc\n")      # 1 line becomes 3

    assert "    10  a" in result and "    12  c" in result
    assert "    16  line 14" in result, "4 lines after the last new line"
    assert "    17  line 15" not in result, "the final newline of new is not an extra line"


def test_the_snippet_stops_at_the_start_and_end_of_the_file(workspace):
    make_file(workspace, "n.txt", numbered_lines(3))

    result = edit_file("n.txt", "line 2", "LINE TWO")

    assert "     1  line 1" in result and "     3  line 3" in result
    assert "     0  " not in result and "     4  " not in result


def test_the_line_numbers_are_not_written_to_the_file(workspace):
    make_file(workspace, "n.txt", numbered_lines(5))

    edit_file("n.txt", "line 3", "LINE THREE")

    assert contents(workspace, "n.txt") == "line 1\nline 2\nLINE THREE\nline 4\nline 5\n"


# ---------- safety, and how it works with write_file -------------------------

def test_a_file_outside_the_workspace_cannot_be_edited(workspace):
    with pytest.raises(ValueError, match="outside workspace"):
        edit_file("../../etc/hosts", "a", "b")


def test_an_edited_file_counts_as_read_for_write_file(workspace):
    make_file(workspace, "cfg.py", "DEBUG = False\n")
    edit_file("cfg.py", "DEBUG = False", "DEBUG = True")

    assert not write_file("cfg.py", "DEBUG = True\nLEVEL = 2\n").startswith("error")
