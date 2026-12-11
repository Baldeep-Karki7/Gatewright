"""The memory pipeline: a finished session becomes facts in MEMORY.md.

    session jsonl --session_summary--> short text --extract_facts--> facts
                  --save_facts--> MEMORY.md --mark_memory_done--> sessions.json

What is tested:
  - session_summary keeps user messages, agent answers and tool calls, and drops tool outputs
  - extract_facts reads the model's JSON reply, and returns None when anything goes wrong
  - update_memory saves the facts and marks the session, but only when the call worked
  - catch_up_memory processes the sessions that were never marked
  - mark_memory_done and session_needing_memory keep track of what is done

The model is always fake and every test uses its own temporary folder:
no API calls, and the real ~/.harness is never touched.
Run from the repo root: venv/bin/python -m pytest tests/test_memory.py -v
"""
import json
import os
from types import SimpleNamespace

import pytest

import providers
import memory.update as update
from events.sessions import mark_memory_done, session_needing_memory
from events.types import ActionEvent, MessageEvent, ObservationEvent
from memory.extract import extract_facts, session_summary


# ---------- helpers: build events ---------------------------------------------

def user(text):
    return MessageEvent(source="user", content=text)


def agent(text):
    return MessageEvent(source="agent", content=text)


def tool(name, **arguments):
    return ActionEvent(response_id="r1", tool_call_id="c1", tool_name=name, arguments=arguments)


def output(text):
    return ObservationEvent(action_id="a1", tool_call_id="c1", tool_name="read_file", content=text)


# ---------- helpers: a fake model ---------------------------------------------

class FakeModel:
    """Stands in for providers.complete. Replies with `reply`, or raises `error`."""

    def __init__(self, reply=None, error=None):
        self.reply = reply
        self.error = error
        self.calls = []          # the messages sent on each call

    def __call__(self, model, messages, tools):
        self.calls.append(messages)
        if self.error:
            raise self.error
        message = SimpleNamespace(content=self.reply)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def facts_reply(*facts):
    return json.dumps({"facts": list(facts)})


@pytest.fixture
def use_model(monkeypatch):
    """use_model(FakeModel(...)) makes every model call go to that fake."""
    def install(fake):
        monkeypatch.setattr(providers, "complete", fake)
        return fake
    return install


# ---------- helpers: a temporary data dir -------------------------------------

@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    """An empty data dir that memory/update.py uses instead of ~/.harness."""
    monkeypatch.setattr(update, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(update, "MEMORY_PATH", str(tmp_path / "memory" / "MEMORY.md"))
    (tmp_path / "sessions").mkdir()
    (tmp_path / "sessions.json").write_text(json.dumps({"sessions": []}))
    return tmp_path


def add_session(data_dir, session_id, events, updated_at="2026-12-01T10:00:00+00:00", memory_at=None):
    """Write a session's jsonl file and its entry in sessions.json."""
    with open(data_dir / "sessions" / f"{session_id}.jsonl", "w") as f:
        for event in events:
            f.write(event.model_dump_json() + "\n")

    entry = {"id": session_id, "updated_at": updated_at}
    if memory_at:
        entry["memory_at"] = memory_at

    metadata = json.loads((data_dir / "sessions.json").read_text())
    metadata["sessions"].append(entry)
    (data_dir / "sessions.json").write_text(json.dumps(metadata))


def is_marked(data_dir, session_id):
    metadata = json.loads((data_dir / "sessions.json").read_text())
    session = next(s for s in metadata["sessions"] if s["id"] == session_id)
    return "memory_at" in session


def memory_file(data_dir):
    return data_dir / "memory" / "MEMORY.md"


# ---------- session_summary ---------------------------------------------------

def test_summary_has_one_line_per_message_and_tool_call():
    events = [
        user("fix the bug, we use pytest"),
        tool("read_file", path="utils.py"),
        agent("Fixed it."),
    ]

    assert session_summary(events) == (
        "USER: fix the bug, we use pytest\n"
        "TOOL: read_file path=utils.py\n"
        "AGENT: Fixed it."
    )


def test_summary_drops_tool_outputs():
    events = [user("read it"), output("SECRET FILE CONTENTS"), agent("done")]

    assert "SECRET FILE CONTENTS" not in session_summary(events)


def test_summary_of_an_empty_session_is_empty():
    assert session_summary([]) == ""


def test_a_long_agent_answer_is_cut():
    summary = session_summary([agent("x" * 1000)], answer_chars=10)

    assert summary == "AGENT: xxxxxxxxxx..."


def test_a_long_summary_keeps_the_most_recent_part():
    events = [user("old message " * 50), user("NEWEST MESSAGE")]

    summary = session_summary(events, max_chars=100)

    assert summary.startswith("...(earlier turns cut)")
    assert summary.endswith("NEWEST MESSAGE")


# ---------- extract_facts -----------------------------------------------------

def test_extract_returns_the_facts_from_the_reply(use_model):
    use_model(FakeModel(reply=facts_reply("Uses pytest.", "Likes short answers.")))

    assert extract_facts("USER: hi", []) == ["Uses pytest.", "Likes short answers."]


def test_extract_handles_a_reply_wrapped_in_a_code_fence(use_model):
    use_model(FakeModel(reply="```json\n" + facts_reply("Uses pytest.") + "\n```"))

    assert extract_facts("USER: hi", []) == ["Uses pytest."]


def test_extract_sends_the_old_facts_and_the_summary(use_model):
    fake = use_model(FakeModel(reply=facts_reply()))

    extract_facts("USER: hello there", ["Uses pytest."])

    sent = fake.calls[0][1]["content"]       # the user message
    assert "- Uses pytest." in sent
    assert "USER: hello there" in sent


def test_extract_says_none_when_there_are_no_old_facts(use_model):
    fake = use_model(FakeModel(reply=facts_reply()))

    extract_facts("USER: hi", [])

    assert "(none)" in fake.calls[0][1]["content"]


def test_extract_returns_none_when_the_model_call_fails(use_model):
    use_model(FakeModel(error=providers.RateLimited("slow down")))

    assert extract_facts("USER: hi", []) is None


def test_extract_returns_none_when_the_reply_is_not_json(use_model):
    use_model(FakeModel(reply="Sure! Here are the facts: ..."))

    assert extract_facts("USER: hi", []) is None


def test_extract_returns_none_when_facts_is_missing(use_model):
    use_model(FakeModel(reply='{"something": []}'))

    assert extract_facts("USER: hi", []) is None


# ---------- update_memory -----------------------------------------------------

def test_update_writes_the_facts_and_marks_the_session(data_dir, use_model):
    use_model(FakeModel(reply=facts_reply("Uses pytest.")))
    add_session(data_dir, "s1", [user("we use pytest"), agent("ok")])

    update.update_memory("s1")

    assert memory_file(data_dir).read_text() == "# Project memory\n\n- Uses pytest.\n"
    assert is_marked(data_dir, "s1")


def test_update_does_not_mark_when_the_model_call_fails(data_dir, use_model):
    use_model(FakeModel(error=providers.NetworkError("offline")))
    add_session(data_dir, "s1", [user("we use pytest")])

    update.update_memory("s1")

    assert not memory_file(data_dir).exists()
    assert not is_marked(data_dir, "s1")          # so it is retried at the next start


def test_an_empty_session_is_marked_without_a_model_call(data_dir, use_model):
    fake = use_model(FakeModel(reply=facts_reply()))
    add_session(data_dir, "s1", [])

    update.update_memory("s1")

    assert fake.calls == []
    assert is_marked(data_dir, "s1")


def test_update_never_raises_even_on_a_bug(data_dir, use_model):
    use_model(FakeModel(error=RuntimeError("a bug in the harness")))
    add_session(data_dir, "s1", [user("hi")])

    update.update_memory("s1")                    # must not raise

    assert not is_marked(data_dir, "s1")


# ---------- catch_up_memory ---------------------------------------------------

def test_catch_up_processes_only_unmarked_sessions(data_dir, use_model):
    fake = use_model(FakeModel(reply=facts_reply("A fact.")))
    add_session(data_dir, "done", [user("old")], memory_at="2026-12-02T00:00:00+00:00")
    add_session(data_dir, "todo", [user("new")])

    update.catch_up_memory()

    assert len(fake.calls) == 1
    assert is_marked(data_dir, "todo")


def test_catch_up_skips_the_current_session(data_dir, use_model):
    fake = use_model(FakeModel(reply=facts_reply()))
    add_session(data_dir, "current", [user("hi")])

    update.catch_up_memory(skip_id="current")

    assert fake.calls == []
    assert not is_marked(data_dir, "current")


def test_catch_up_does_at_most_limit_sessions_the_newest_ones(data_dir, use_model):
    use_model(FakeModel(reply=facts_reply()))
    for session_id in ["s1", "s2", "s3", "s4"]:
        add_session(data_dir, session_id, [user("hi")])

    update.catch_up_memory(limit=2)

    assert [is_marked(data_dir, s) for s in ["s1", "s2", "s3", "s4"]] == [False, False, True, True]


# ---------- mark_memory_done and session_needing_memory -----------------------

def test_mark_sets_memory_at(data_dir):
    add_session(data_dir, "s1", [])

    mark_memory_done(str(data_dir), "s1")

    assert is_marked(data_dir, "s1")


def test_marking_an_unknown_session_raises(data_dir):
    with pytest.raises(ValueError):
        mark_memory_done(str(data_dir), "no-such-session")


def test_an_unmarked_session_needs_memory(data_dir):
    add_session(data_dir, "s1", [])

    assert session_needing_memory(str(data_dir)) == ["s1"]


def test_a_marked_session_does_not_need_memory(data_dir):
    add_session(data_dir, "s1", [], updated_at="2026-12-01T10:00:00+00:00",
                memory_at="2026-12-01T11:00:00+00:00")

    assert session_needing_memory(str(data_dir)) == []


def test_a_session_resumed_after_marking_needs_memory_again(data_dir):
    add_session(data_dir, "s1", [], updated_at="2026-12-05T10:00:00+00:00",   # newer than the mark
                memory_at="2026-12-01T11:00:00+00:00")

    assert session_needing_memory(str(data_dir)) == ["s1"]


def test_skip_id_is_left_out(data_dir):
    add_session(data_dir, "s1", [])
    add_session(data_dir, "s2", [])

    assert session_needing_memory(str(data_dir), skip_id="s1") == ["s2"]
