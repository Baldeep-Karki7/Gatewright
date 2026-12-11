"""memory/store.py: read and write MEMORY.md, the project's semantic memory.

The file format:
    # Project memory          <- heading, ignored on load
                              <- blank lines ignored
    - one fact per line       <- only "- " lines are facts

  - load_facts returns a list of facts (without "- "); a missing file is an empty memory
  - load_facts caps the number of facts and the length of each one
  - save_facts writes the heading and one "- " line per fact
  - save_facts makes every fact one clean line, drops empty facts and duplicates
  - save_facts then load_facts gives the same facts back (the round trip)
  - save_facts never leaves a half-written file

Every test uses its own temporary folder: the real ~/.harness memory and the
fixture file are never written.
Run from the repo root: venv/bin/python -m pytest tests/test_memory_store.py -v
"""
import os

from memory.store import load_facts, save_facts

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "MEMORY.md")


def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


# ---------- load_facts --------------------------------------------------------

def test_the_fixture_loads_as_ten_facts():
    facts = load_facts(FIXTURE)

    assert len(facts) == 10
    assert facts[0] == "Tests run with: venv/bin/python -m pytest -q (from the repo root)"
    assert all(not f.startswith("-") for f in facts), "the '- ' is not part of the fact"


def test_a_missing_file_is_an_empty_memory(tmp_path):
    assert load_facts(str(tmp_path / "MEMORY.md")) == []


def test_an_empty_file_is_an_empty_memory(tmp_path):
    path = str(tmp_path / "MEMORY.md")
    write(path, "")

    assert load_facts(path) == []


def test_a_heading_only_file_is_an_empty_memory(tmp_path):
    path = str(tmp_path / "MEMORY.md")
    write(path, "# Project memory\n\n")

    assert load_facts(path) == []


def test_only_dash_lines_are_facts(tmp_path):
    """Headings, blank lines and stray text (e.g. a note added by hand) are not facts."""
    path = str(tmp_path / "MEMORY.md")
    write(path, "# Project memory\n\nsome note\n- fact one\n\n## more\n- fact two\n")

    assert load_facts(path) == ["fact one", "fact two"]


def test_the_first_fact_is_kept_when_there_is_no_heading(tmp_path):
    path = str(tmp_path / "MEMORY.md")
    write(path, "- fact one\n- fact two\n")

    assert load_facts(path) == ["fact one", "fact two"]


def test_dashes_inside_a_fact_are_kept(tmp_path):
    """Only the leading "- " is removed, not every dash or space at the ends."""
    path = str(tmp_path / "MEMORY.md")
    write(path, "- -1 means no limit\n- run pytest -q -\n")

    assert load_facts(path) == ["-1 means no limit", "run pytest -q -"]


def test_at_most_max_facts_are_loaded(tmp_path):
    path = str(tmp_path / "MEMORY.md")
    write(path, "# Project memory\n\n" + "".join(f"- fact {i}\n" for i in range(50)))

    facts = load_facts(path, max_facts=30)

    assert len(facts) == 30
    assert facts[0] == "fact 0" and facts[-1] == "fact 29", "the first ones are kept, in order"


def test_a_long_fact_is_cut_to_max_length(tmp_path):
    path = str(tmp_path / "MEMORY.md")
    write(path, "- " + "x" * 500 + "\n")

    assert load_facts(path, max_length=200) == ["x" * 200]


# ---------- save_facts --------------------------------------------------------

def test_save_writes_the_heading_and_one_line_per_fact(tmp_path):
    path = str(tmp_path / "MEMORY.md")

    save_facts(["fact one", "fact two"], path=path)

    assert read(path) == "# Project memory\n\n- fact one\n- fact two\n"


def test_save_creates_the_memory_folder(tmp_path):
    """On the first save, memory/ does not exist yet."""
    path = str(tmp_path / "memory" / "MEMORY.md")

    save_facts(["fact"], path=path)

    assert os.path.exists(path)


def test_save_makes_every_fact_one_clean_line(tmp_path):
    path = str(tmp_path / "MEMORY.md")

    saved = save_facts(["  run   tests\nwith -q  ", "a\ttab"], path=path)

    assert saved == ["run tests with -q", "a tab"]
    assert read(path) == "# Project memory\n\n- run tests with -q\n- a tab\n"


def test_save_drops_empty_facts_and_duplicates_and_keeps_the_order(tmp_path):
    path = str(tmp_path / "MEMORY.md")

    saved = save_facts(["b", "", "a", "   ", "b", "c"], path=path)

    assert saved == ["b", "a", "c"]


def test_save_replaces_the_old_memory(tmp_path):
    path = str(tmp_path / "MEMORY.md")
    save_facts(["old fact"], path=path)

    save_facts(["new fact"], path=path)

    assert load_facts(path) == ["new fact"]


def test_save_leaves_no_temporary_file(tmp_path):
    path = str(tmp_path / "MEMORY.md")

    save_facts(["fact"], path=path)

    assert os.listdir(tmp_path) == ["MEMORY.md"]


def test_saving_nothing_writes_an_empty_memory(tmp_path):
    path = str(tmp_path / "MEMORY.md")

    save_facts([], path=path)

    assert load_facts(path) == []


# ---------- the round trip ----------------------------------------------------

def test_save_then_load_gives_the_same_facts(tmp_path):
    path = str(tmp_path / "MEMORY.md")
    facts = ["Tests run with pytest -q", "# of retries is 4", "-1 means no limit"]

    save_facts(facts, path=path)

    assert load_facts(path) == facts


def test_a_multi_line_fact_comes_back_as_one_fact(tmp_path):
    path = str(tmp_path / "MEMORY.md")

    save_facts(["multi\nline fact", "next"], path=path)

    assert load_facts(path) == ["multi line fact", "next"]


def test_the_fixture_survives_a_round_trip(tmp_path):
    path = str(tmp_path / "MEMORY.md")
    original = load_facts(FIXTURE)

    save_facts(original, path=path)

    assert load_facts(path) == original
    assert read(path) == read(FIXTURE), "same format as the hand-written file"
