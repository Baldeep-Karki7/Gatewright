import llm
from context import fit_to_budget
from tests.logged_session import MESSAGES, TURN_START

TOOLS = llm.get_tools_for_profile("development")


def test_logged_session_keeps_the_prompt():
    sent, _ = fit_to_budget(MESSAGES, TOOLS, 6000, TURN_START)
    assert MESSAGES[1] in sent, "the user's prompt was dropped"


def test_logged_session_old_behaviour_drops_the_prompt():
    # documents the bug: guessing the turn start from roles loses the prompt
    sent, _ = fit_to_budget(MESSAGES, TOOLS, 6000, None)
    assert MESSAGES[1] not in sent