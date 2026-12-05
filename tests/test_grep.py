"""The main behaviour of the grep tool.

Each test runs in a fresh temporary git repository (never the real repo):
  app.py          defines and calls greet()
  lib/util.py     calls greet() and mentions GREET in capitals
  notes.md        mentions greet in text
  .env            a fake secret     (gitignored)
  venv/pkg.py     a library file    (gitignored)

Run from the repo root: venv/bin/python -m pytest tests/test_grep.py -v
"""
import os
import subprocess

import pytest

import grep_tool
import utils
from grep_tool import grep


@pytest.fixture(autouse=True)
def repo(tmp_path, monkeypatch):
    root = os.path.realpath(tmp_path)
    files = {
        "app.py": "def greet(name):\n    return 'hi ' + name\n\nprint(greet('bob'))\n",
        "lib/util.py": "from app import greet\nGREET_TWICE = True\nx = greet('amy')\n",
        "notes.md": "Remember to greet people.\n",
        ".env": "GROQ_API_KEY=gsk_FAKE_SECRET\n",
        "venv/pkg.py": "def greet(): pass   # a library, not our code\n",
        ".gitignore": ".env\nvenv/\n",
    }
    for name, text in files.items():
        os.makedirs(os.path.join(root, os.path.dirname(name)), exist_ok=True)
        with open(os.path.join(root, name), "w") as f:
            f.write(text)
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    monkeypatch.setattr(utils, "ROOT", root)
    return root


def test_finds_the_line_where_something_is_defined():
    result = grep("def greet")

    assert result == "app.py:1:def greet(name):"


def test_lists_only_the_files_that_match():
    result = grep("greet\\(", output="files")

    assert result.splitlines() == ["app.py", "lib/util.py"]


def test_counts_matches_per_file():
    result = grep("greet", output="count", file_glob="*.py")

    assert result.splitlines() == ["app.py:2", "lib/util.py:2"]


def test_file_glob_limits_the_search_to_matching_files():
    result = grep("greet", output="files", file_glob="*.md")

    assert result == "notes.md"


def test_path_limits_the_search_to_one_folder():
    result = grep("greet", output="files", path="lib")

    assert result == "lib/util.py"


def test_ignore_case_matches_upper_and_lower_case():
    assert "GREET_TWICE" not in grep("greet_twice")
    assert "GREET_TWICE" in grep("greet_twice", ignore_case=True)


def test_extended_regex_alternatives_work():
    result = grep("def greet|GREET_TWICE")

    assert "app.py:1:" in result and "lib/util.py:2:" in result


def test_no_matches_is_not_an_error():
    assert grep("this_text_is_nowhere").startswith("no matches")


def test_gitignored_files_are_never_searched():
    # The fake API key in .env and the library in venv/ must stay invisible.
    assert grep("GROQ_API_KEY").startswith("no matches"), ".env must never be searched"
    assert "venv/" not in grep("def greet", output="files")


def test_new_untracked_files_are_searched():
    # Nothing in the temp repo is committed or added: all of it is untracked.
    assert grep("Remember", output="files") == "notes.md"


def test_shell_syntax_in_the_pattern_is_just_text(repo):
    result = grep("greet; touch hacked")

    assert result.startswith("no matches")
    assert not os.path.exists(os.path.join(repo, "hacked")), "nothing may be executed"


def test_a_pattern_that_looks_like_an_option_is_searched_as_text(repo):
    with open(os.path.join(repo, "cli.py"), "w") as f:
        f.write("parser.add_argument('--output')\n")

    assert grep("--output") == "cli.py:1:parser.add_argument('--output')"


def test_an_invalid_regex_returns_an_error():
    assert grep("def (").startswith("error")


def test_bad_arguments_return_errors():
    assert grep("").startswith("error")
    assert grep("greet", output="everything").startswith("error")
    assert grep("greet", path="missing_folder").startswith("error")
    assert grep("greet", file_glob="../*.py").startswith("error")


def test_a_path_outside_the_workspace_is_refused():
    with pytest.raises(ValueError, match="outside workspace"):
        grep("root", path="../../etc")


def test_many_results_are_capped_with_a_note(repo, monkeypatch):
    monkeypatch.setattr(grep_tool, "GREP_MAX_RESULTS", 3)
    with open(os.path.join(repo, "many.py"), "w") as f:
        f.write("greet()\n" * 10)

    result = grep("greet", file_glob="many.py")

    lines = result.splitlines()
    assert len(lines) == 4, "3 results plus the truncation note"
    assert lines[-1].startswith("[truncated: 7 more results")


def test_a_very_long_matching_line_is_cut(repo):
    with open(os.path.join(repo, "min.js"), "w") as f:
        f.write("greet();" + "x" * 2000 + "\n")

    result = grep("greet", file_glob="*.js")

    assert result.endswith("[line truncated]")
    assert len(result) < 400

def test_double_star_glob_includes_files_in_the_root():
    # Models usually write **/*.py; it must also match app.py at the top level.
    assert grep("def greet", file_glob="**/*.py") == "app.py:1:def greet(name):"
    assert grep("greet", output="files", file_glob="**/*.py").splitlines() == ["app.py", "lib/util.py"]


# ---------- context lines ---------------------------------------------------

def test_no_context_by_default():
    assert grep("def greet") == "app.py:1:def greet(name):"


def test_context_shows_the_lines_around_a_match():
    # The case that broke: -C was added after "--", so git read it as a file name.
    result = grep("def greet", context=1)

    assert result.splitlines() == [
        "app.py:1:def greet(name):",          # the match uses ':'
        "app.py-2-    return 'hi ' + name",   # context lines use '-'
    ]


def test_context_is_capped(repo):
    with open(os.path.join(repo, "long.py"), "w") as f:
        f.write("".join(f"line{i}\n" for i in range(20)) + "target\n" + "".join(f"after{i}\n" for i in range(20)))

    result = grep("target", file_glob="long.py", context=50)

    assert len(result.splitlines()) == 1 + 2 * grep_tool.GREP_MAX_CONTEXT, "at most 5 lines each side"


def test_context_is_ignored_for_files_and_count_output():
    assert grep("def greet", output="files", context=3) == "app.py"
    assert grep("def greet", output="count", context=3) == "app.py:1"

# ---------- character cap -----------------------------------------------------

def test_long_results_stop_at_the_character_cap(repo, monkeypatch):
    # The 12,451-character case: few enough lines for the line cap, but long ones.
    monkeypatch.setattr(grep_tool, "GREP_MAX_CHARS", 1000)
    with open(os.path.join(repo, "docs.md"), "w") as f:
        f.write(("greet " + "x" * 200 + "\n") * 30)          # 30 lines of ~210 chars

    result = grep("greet", file_glob="docs.md")

    body, note = result.rsplit("\n", 1)
    assert len(body) <= 1000, "the results themselves must fit the cap"
    assert note.startswith("[truncated: ") and "more results not shown" in note
    shown = len(body.splitlines())
    assert note.startswith(f"[truncated: {30 - shown} more results"), "the count must be exact"


def test_a_short_result_is_not_truncated():
    result = grep("def greet")

    assert "[truncated" not in result
