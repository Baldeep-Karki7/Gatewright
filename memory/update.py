import logging
import os

from agent_config import DATA_DIR
from events.replay import drop_aborted, load_events
from events.sessions import mark_memory_done, session_needing_memory

from .extract import extract_facts, session_summary
from .store import load_facts, save_facts

MEMORY_PATH = os.path.join(DATA_DIR, "memory","MEMORY.md")

logger = logging.getLogger(__name__)

def update_memory(session_id):
    """Learn facts from one session and save them to MEMORY.md. Never raises."""
    try:
        #load the messages from jsonl file
        path = os.path.join(DATA_DIR, "sessions", f"{session_id}.jsonl")
        events  = load_events(path)
        events = drop_aborted(events) #list

        summary = session_summary(events)

        #nothing to learn (empty session, or only aborted turns): mark it so it isn't checked again
        if not summary:
            mark_memory_done(DATA_DIR, session_id)
            return

        #load the memory.md to lists
        old_facts = load_facts(MEMORY_PATH) #list

        #extract facts from old_facts and summary
        new_facts = extract_facts(summary, old_facts)

        if new_facts is None:
            return      #model call failed: no mark, so it is retried at the next start

        save_facts(new_facts, path=MEMORY_PATH)
        # mark only after the save worked
        mark_memory_done(DATA_DIR, session_id)

        print(f'Updated Memory.md at {MEMORY_PATH}')
    except Exception:
        #a bug in memory must never crash the harness
        logger.exception("memory: update failed for session %s", session_id)


def catch_up_memory(skip_id = None, limit = 3):
    ids = session_needing_memory(DATA_DIR, skip_id)

    for session_id in ids[-limit:]:
        update_memory(session_id)

    