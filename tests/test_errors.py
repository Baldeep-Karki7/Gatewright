"""How llm.py and agent.py react to provider errors.

Which raw error becomes which class is tested in test_classify.py. Here
providers.complete is faked to raise the classified errors directly, so every
path runs without a network call:

  - llm.call_llm feeds a BadRequest back to the model once, and stops with
    RepeatedRejection when the same one comes back; every other error goes
    up to agent.py unchanged, after a single call
  - agent.run_turn catches each error, undoes the turn and records it;
    ModelNotFound also exits, because every later turn would fail the same way

Run from the repo root: venv/bin/python -m pytest tests/test_errors.py -v
"""
import types
import unittest
from unittest import mock

import agent
import llm
import providers


def ok_response(text="done"):
    msg = types.SimpleNamespace(content=text, tool_calls=None)
    return types.SimpleNamespace(
        choices=[types.SimpleNamespace(message=msg)],
        usage=types.SimpleNamespace(prompt_tokens=1, completion_tokens=1))


class FakeComplete:
    """Stands in for providers.complete: raises/returns scripted items in order."""
    def __init__(self, *script):
        self.script = list(script)
        self.calls = 0

    def __call__(self, model, messages, tools):
        self.calls += 1
        item = self.script.pop(0) if self.script else self.last
        self.last = item
        if isinstance(item, Exception):
            raise item
        return item


class FakeLog:
    def __init__(self):
        self.events = []

    def append(self, event, **kw):
        self.events.append(event)
        return event


def run_call_llm(fake, messages):
    with mock.patch.object(providers, "complete", fake):
        return llm.call_llm("test-model", messages, {}, event_log=FakeLog(),
                            session_id="s", tool_profile="development", gate=None)


# Every error that llm.py must NOT handle: only a person (or agent.py) can.
NOT_FOR_THE_MODEL = [
    providers.AuthError("Invalid API Key", 401),
    providers.QuotaExceeded("tokens per day", 429),
    providers.RateLimited("slow down", 429, 5),
    providers.ContextTooLong("maximum context length", 400),
    providers.RequestTooLarge("Request too large", 413),
    providers.ModelNotFound("model not found", 404),
    providers.ServerError("overloaded", 503),
    providers.NetworkError("Connection error."),
    providers.UnknownProviderError("???"),
]


class CallLlmTests(unittest.TestCase):
    def test_bad_request_is_fed_back_then_succeeds(self):
        fake = FakeComplete(providers.BadRequest("tool call validation failed", 400),
                            ok_response("fixed"))
        messages = [{"role": "user", "content": "hi"}]

        self.assertEqual(run_call_llm(fake, messages), "fixed")
        self.assertEqual(fake.calls, 2)
        self.assertIn("rejected before any tool ran", messages[-1]["content"])
        self.assertIn("tool call validation failed", messages[-1]["content"])

    def test_the_same_bad_request_twice_stops_the_turn(self):
        rejected = providers.BadRequest("tool call validation failed", 400)
        fake = FakeComplete(rejected, rejected, ok_response("never reached"))

        with self.assertRaises(llm.RepeatedRejection):
            run_call_llm(fake, [{"role": "user", "content": "hi"}])
        self.assertEqual(fake.calls, 2)

    def test_two_different_bad_requests_are_both_fed_back(self):
        fake = FakeComplete(providers.BadRequest("missing 'file_name'", 400),
                            providers.BadRequest("missing 'old'", 400),
                            ok_response("fixed"))

        self.assertEqual(run_call_llm(fake, [{"role": "user", "content": "hi"}]), "fixed")
        self.assertEqual(fake.calls, 3)

    def test_every_other_error_goes_up_unchanged_after_one_call(self):
        for error in NOT_FOR_THE_MODEL:
            with self.subTest(type(error).__name__):
                fake = FakeComplete(error)
                messages = [{"role": "user", "content": "hi"}]

                with self.assertRaises(type(error)) as cm:
                    run_call_llm(fake, messages)
                self.assertIs(cm.exception, error)
                self.assertEqual(fake.calls, 1, "llm.py must not retry it")
                self.assertEqual(len(messages), 1, "nothing is fed back to the model")


class RunTurnTests(unittest.TestCase):
    def setUp(self):
        self._snapshot = agent.snapshot
        self._call_llm = agent.call_llm
        agent.snapshot = lambda: None          # no git in this test

    def tearDown(self):
        agent.snapshot = self._snapshot
        agent.call_llm = self._call_llm

    def run_with_error(self, exc):
        def boom(*a, **kw):
            raise exc
        agent.call_llm = boom
        # kept on self, so a test can still check them if run_turn exits
        self.log = log = FakeLog()
        self.messages = messages = [{"role": "system", "content": "sys"},
                                    {"role": "user", "content": "read big.txt"},
                                    {"role": "tool", "content": "x" * 50}]
        todo = types.SimpleNamespace(items=[], active=False)
        with mock.patch("builtins.print"):     # keep the test output clean
            finished = agent.run_turn("test-model", messages, "start-id", 1, log, "/tmp", "s", todo,
                                      "development", gate=None)
        return finished, messages, log

    def assert_rolled_back(self, messages, log, error_type):
        self.assertEqual(messages, [{"role": "system", "content": "sys"}])
        self.assertEqual([e.type for e in log.events], ["turn_aborted"])
        self.assertEqual(log.events[0].error_type, error_type)

    def test_each_provider_error_rolls_back_the_turn(self):
        for error in NOT_FOR_THE_MODEL:
            if isinstance(error, providers.ModelNotFound):
                continue                       # exits; tested below
            with self.subTest(type(error).__name__):
                finished, messages, log = self.run_with_error(error)

                self.assertFalse(finished)
                self.assert_rolled_back(messages, log, type(error).__name__)

    def test_harness_errors_roll_back_the_turn(self):
        for error in [llm.OverBudget("about 9000 tokens after trimming, budget is 8000"),
                      llm.RepeatedRejection("tool call validation failed"),
                      providers.BadRequest("rejected", 400)]:
            with self.subTest(type(error).__name__):
                finished, messages, log = self.run_with_error(error)

                self.assertFalse(finished)
                self.assert_rolled_back(messages, log, type(error).__name__)

    def test_a_bug_in_the_harness_rolls_back_and_keeps_the_session(self):
        finished, messages, log = self.run_with_error(KeyError("oops"))

        self.assertFalse(finished)
        self.assert_rolled_back(messages, log, "KeyError")

    def test_model_not_found_rolls_back_then_exits(self):
        with mock.patch.object(agent, "MODEL_NAME", "no-such-model", create=True):  # set in __main__
            with self.assertRaises(SystemExit) as cm:
                self.run_with_error(providers.ModelNotFound("model not found", 404))

        self.assertEqual(cm.exception.code, 1)
        self.assert_rolled_back(self.messages, self.log, "ModelNotFound")


if __name__ == "__main__":
    unittest.main(verbosity=2)
