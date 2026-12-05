"""read_file: what it returns, and the note for lines already sent in this turn.

What comes back:
  - the text exactly as stored, in pages of at most 2,000 lines
  - stops early at the character cap, and cuts very long lines
  - ends with a [truncated: ...] note saying how to read the rest
Lines already sent in this turn:
  - a read whose lines are all inside the last read gets a short [unchanged: ...] note
  - never twice in a row, never after the file changed, never when it reaches new lines

Every test runs in its own temporary folder (never in the repo).
Run from the repo root: venv/bin/python -m pytest tests/test_read_file.py -v
"""
import pytest

import utils
from tests.conftest import changed_by_someone_else, contents, make_file, numbered_lines
from utils import edit_file, forget_reads, forget_recent_reads, read_file, write_file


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


# ---------- read_file: the same read twice in one turn ----------------------

UNCHANGED = "[unchanged:"


def test_the_same_read_twice_gets_the_unchanged_note(workspace):
    make_file(workspace, "calc.py", "a = 1\nb = 2\n")

    assert read_file("calc.py") == "a = 1\nb = 2\n"
    assert read_file("calc.py").startswith(UNCHANGED)


def test_the_note_says_what_was_read_and_how_to_get_it_again(workspace):
    make_file(workspace, "calc.py", "a = 1\n")
    read_file("calc.py", offset=1, limit=10)

    note = read_file("calc.py", offset=1, limit=10)
    assert "calc.py" in note and "lines 1-1" in note, "the lines really sent, not the limit asked for"
    assert "call read_file again" in note
    assert not note.startswith("error"), "a repeat is not an error (check.py counts errors)"


def test_the_third_identical_read_gets_the_text_again(workspace):
    make_file(workspace, "calc.py", "a = 1\n")
    read_file("calc.py")
    read_file("calc.py")                              # the note

    assert read_file("calc.py") == "a = 1\n", "never blocked twice in a row"


def test_another_spelling_of_the_same_path_counts_as_the_same_read(workspace):
    make_file(workspace, "calc.py", "a = 1\n")
    read_file("calc.py")

    assert read_file("./calc.py").startswith(UNCHANGED)


def test_a_read_after_edit_file_gets_the_new_text(workspace):
    make_file(workspace, "calc.py", "a = 1\nb = 2\n")
    read_file("calc.py")
    edit_file("calc.py", "a = 1", "a = 5")

    assert read_file("calc.py") == "a = 5\nb = 2\n"


def test_a_read_after_someone_else_changed_the_file_gets_the_new_text(workspace):
    path = make_file(workspace, "calc.py", "a = 1\n")
    read_file("calc.py")
    changed_by_someone_else(path, "a = 2\n")

    assert read_file("calc.py") == "a = 2\n"


def test_another_part_of_the_file_is_a_real_read(workspace):
    make_file(workspace, "big.txt", numbered_lines(50))
    read_file("big.txt", offset=1, limit=10)

    assert read_file("big.txt", offset=1, limit=20).startswith("line 1\n"), "reaches past line 10"
    assert read_file("big.txt", offset=21, limit=20).startswith("line 21\n"), "after the lines read"


def test_a_smaller_limit_on_a_short_file_gets_the_note(workspace):
    """traj_07: limit=200, then limit=20, on a 9-line file. Both return lines 1-9."""
    make_file(workspace, "calc.py", numbered_lines(9))
    read_file("calc.py", limit=200)

    assert read_file("calc.py", limit=20).startswith(UNCHANGED)


def test_a_part_inside_what_was_read_gets_the_note(workspace):
    make_file(workspace, "big.txt", numbered_lines(50))
    read_file("big.txt", offset=1, limit=20)

    assert read_file("big.txt", offset=5, limit=5).startswith(UNCHANGED)


def test_a_read_starting_before_what_was_read_is_real(workspace):
    make_file(workspace, "big.txt", numbered_lines(50))
    read_file("big.txt", offset=11, limit=10)

    assert read_file("big.txt", offset=5, limit=10).startswith("line 5\n")


def test_lines_cut_off_by_the_character_cap_were_not_read(workspace, monkeypatch):
    """The cap stops the first read at line 7 (7 lines x 7 chars = 49 <= 50)."""
    monkeypatch.setattr(utils, "READ_MAX_CHARS", 50)
    make_file(workspace, "n.txt", numbered_lines(100))
    read_file("n.txt", limit=100)

    assert read_file("n.txt", limit=7).startswith(UNCHANGED), "lines 1-7 were sent"
    read_file("n.txt", limit=100)                     # sent again; remembered again
    assert read_file("n.txt", limit=8).startswith("line 1\n"), "line 8 was never sent"


def test_an_offset_past_the_end_is_an_error_even_after_a_read(workspace):
    make_file(workspace, "calc.py", "a = 1\n")
    read_file("calc.py")

    assert read_file("calc.py", offset=9).startswith("error")


def test_cleaned_values_count_as_the_same_read(workspace):
    """read_file lowers a too-big limit to 2,000 and raises offset 0 to 1 before comparing."""
    make_file(workspace, "calc.py", "a = 1\n")
    read_file("calc.py")                              # defaults: offset=1, limit=2000

    assert read_file("calc.py", offset=0, limit=5000).startswith(UNCHANGED)


def test_errors_are_not_remembered(workspace):
    make_file(workspace, "calc.py", "a = 1\n")

    first = read_file("calc.py", offset=9)
    second = read_file("calc.py", offset=9)
    assert first.startswith("error") and second.startswith("error")


def test_an_empty_file_is_not_remembered(workspace):
    make_file(workspace, "empty.py", "")

    assert read_file("empty.py") == "[empty file]"
    assert read_file("empty.py") == "[empty file]"


def test_a_new_turn_reads_again(workspace):
    make_file(workspace, "calc.py", "a = 1\n")
    read_file("calc.py")

    forget_recent_reads()                             # agent.py: start of every turn

    assert read_file("calc.py") == "a = 1\n"


def test_a_repeated_read_still_counts_as_reading_for_write_file(workspace):
    """The note must not undo the write_file protection: the file was read in this session."""
    make_file(workspace, "notes.md", "old\n")
    read_file("notes.md")
    read_file("notes.md")                             # the note

    assert not write_file("notes.md", "new\n").startswith("error")
