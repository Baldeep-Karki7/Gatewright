"""The todo list always has exactly one active item while work remains.

The rule (events/todos.py, choose_active):
  - work left, nothing in_progress    -> the first unfinished item is started
  - work left, several in_progress    -> one is kept, the rest go back to pending
                                         (the one that was already active wins)
  - exactly one in_progress           -> nothing changes
  - nothing left to do                -> nothing changes, nothing is started
completed and cancelled items are never touched.

Run from the repo root: venv/bin/python -m pytest tests/test_todo_active.py -v
"""
import itertools

import pytest

from events.todos import CANCELLED, COMPLETED, IN_PROGRESS, PENDING, TodoStore, choose_active
from events.types import TodoItem

STATUSES = [PENDING, IN_PROGRESS, COMPLETED, CANCELLED]
FINISHED = {COMPLETED, CANCELLED}


# ---------- helpers --------------------------------------------------------

def todos(*statuses):
    """todos("completed", "pending") -> items t1, t2 with those statuses."""
    return [TodoItem(id=f"t{n}", content=f"step {n}", status=s)
            for n, s in enumerate(statuses, start=1)]


def statuses(items):
    return [i.status for i in items]


def active_ids(items):
    return [i.id for i in items if i.status == IN_PROGRESS]


class FakeLog:
    """Stands in for the event log: remembers what was saved."""
    def __init__(self):
        self.saved = []

    def append(self, event, **kw):
        self.saved.append(event)
        return event


@pytest.fixture
def store():
    return TodoStore(FakeLog(), project_dir="unused", session_id="s1", turn_start_id="turn-1")


def as_payload(items):
    """What the model sends: plain dicts, like the todo_write tool arguments."""
    return [{"id": i.id, "content": i.content, "status": i.status} for i in items]


# ---------- nothing active: the first unfinished item is started -----------

def test_a_new_plan_starts_its_first_item():
    items, note = choose_active(todos(PENDING, PENDING, PENDING))

    assert statuses(items) == [IN_PROGRESS, PENDING, PENDING]
    assert "started" in note and "step 1" in note


def test_finishing_a_step_starts_the_next_one():
    items, note = choose_active(todos(COMPLETED, PENDING, PENDING))

    assert statuses(items) == [COMPLETED, IN_PROGRESS, PENDING]
    assert "step 2" in note


def test_cancelled_steps_are_skipped_when_starting_the_next():
    items, _ = choose_active(todos(COMPLETED, CANCELLED, PENDING))

    assert statuses(items) == [COMPLETED, CANCELLED, IN_PROGRESS]


def test_the_first_unfinished_item_in_list_order_is_started():
    # A pending item before a completed one is still "first" in the plan.
    items, _ = choose_active(todos(PENDING, COMPLETED, PENDING))

    assert statuses(items) == [IN_PROGRESS, COMPLETED, PENDING]


def test_a_single_pending_item_is_started():
    items, _ = choose_active(todos(PENDING))

    assert statuses(items) == [IN_PROGRESS]


# ---------- several active: exactly one is kept ----------------------------

def test_with_two_active_and_no_history_the_first_is_kept():
    items, note = choose_active(todos(IN_PROGRESS, IN_PROGRESS, PENDING))

    assert statuses(items) == [IN_PROGRESS, PENDING, PENDING]
    assert "kept" in note and "step 1" in note


def test_the_item_that_was_already_active_is_kept():
    before = todos(COMPLETED, PENDING, IN_PROGRESS)          # step 3 was being worked on
    now = todos(COMPLETED, IN_PROGRESS, IN_PROGRESS)         # model also marks step 2

    items, note = choose_active(now, previous=before)

    assert active_ids(items) == ["t3"], "the step already in progress must stay active"
    assert statuses(items) == [COMPLETED, PENDING, IN_PROGRESS]
    assert "step 3" in note


def test_three_active_become_one():
    items, _ = choose_active(todos(IN_PROGRESS, IN_PROGRESS, IN_PROGRESS))

    assert len(active_ids(items)) == 1


def test_no_history_and_empty_history_behave_the_same():
    plan = todos(IN_PROGRESS, IN_PROGRESS)

    assert statuses(choose_active(plan, previous=None)[0]) == \
           statuses(choose_active(plan, previous=[])[0])


# ---------- already fine: nothing changes ----------------------------------

@pytest.mark.parametrize("plan", [
    (COMPLETED, IN_PROGRESS, PENDING),       # one active, work left
    (IN_PROGRESS,),                          # a single active item
    (COMPLETED, COMPLETED),                  # all done
    (COMPLETED, CANCELLED),                  # done or dropped
    (CANCELLED,),                            # everything dropped
], ids=["one-active", "single-active", "all-completed", "completed-and-cancelled", "all-cancelled"])
def test_a_list_that_is_already_fine_is_left_alone(plan):
    original = todos(*plan)

    items, note = choose_active(original)

    assert statuses(items) == list(plan)
    assert note == "", "nothing changed, so the model should not get a note"


def test_the_models_items_are_not_modified():
    original = todos(PENDING, PENDING)

    choose_active(original)

    assert statuses(original) == [PENDING, PENDING], "choose_active must work on copies"


# ---------- every combination up to 4 items --------------------------------

ALL_PLANS = [plan for n in range(1, 5) for plan in itertools.product(STATUSES, repeat=n)]


@pytest.mark.parametrize("plan", ALL_PLANS, ids=lambda p: "-".join(s[:4] for s in p))
def test_the_rule_holds_for_every_combination(plan):
    original = todos(*plan)

    items, _ = choose_active(original)

    work_left = any(s not in FINISHED for s in plan)
    if work_left:
        assert len(active_ids(items)) == 1, "work is left, so exactly one item must be active"
    else:
        assert active_ids(items) == [], "nothing is left to do, so nothing may be started"

    for before, after in zip(original, items):
        assert (after.id, after.content) == (before.id, before.content), "only statuses may change"
        if before.status in FINISHED:
            assert after.status == before.status, "finished items must never change"
    assert len(items) == len(original), "no item may be added or removed"


# ---------- through todo_write (TodoStore.write) ----------------------------

def test_todo_write_saves_a_list_with_one_active_item(store):
    result = store.write(as_payload(todos(PENDING, PENDING, PENDING)))

    assert not result.startswith("error")
    assert active_ids(store.items) == ["t1"]
    saved = store.event_log.saved[-1].todos
    assert active_ids(saved) == ["t1"], "the transcript must hold the corrected list"
    assert "started" in result, "the model must be told which item was started"


def test_todo_write_tells_the_model_nothing_when_nothing_changed(store):
    result = store.write(as_payload(todos(IN_PROGRESS, PENDING)))

    assert "started" not in result and "kept" not in result


def test_todo_write_follows_the_plan_step_by_step(store):
    # The exact pattern that used to be rejected 8 times in one session.
    store.write(as_payload(todos(PENDING, PENDING, PENDING)))
    assert statuses(store.items) == [IN_PROGRESS, PENDING, PENDING]

    store.write(as_payload(todos(COMPLETED, PENDING, PENDING)))
    assert statuses(store.items) == [COMPLETED, IN_PROGRESS, PENDING]

    store.write(as_payload(todos(COMPLETED, COMPLETED, PENDING)))
    assert statuses(store.items) == [COMPLETED, COMPLETED, IN_PROGRESS]

    store.write(as_payload(todos(COMPLETED, COMPLETED, COMPLETED)))
    assert statuses(store.items) == [COMPLETED, COMPLETED, COMPLETED]
    assert len(store.event_log.saved) == 4, "every step must be accepted and saved"


# ---------- the old protections still reject --------------------------------

def test_a_finished_item_cannot_be_reopened(store):
    store.write(as_payload(todos(COMPLETED, IN_PROGRESS)))

    result = store.write(as_payload(todos(PENDING, IN_PROGRESS)))

    assert result.startswith("error")
    assert statuses(store.items) == [COMPLETED, IN_PROGRESS], "a rejected list must not be saved"


def test_the_active_item_cannot_be_sent_back_to_pending(store):
    store.write(as_payload(todos(IN_PROGRESS, PENDING)))

    result = store.write(as_payload(todos(PENDING, IN_PROGRESS)))

    assert result.startswith("error")
    assert statuses(store.items) == [IN_PROGRESS, PENDING]
    assert len(store.event_log.saved) == 1, "only the first, valid list was saved"
