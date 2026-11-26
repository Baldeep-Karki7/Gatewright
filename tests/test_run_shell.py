"""How run_shell behaves as a process.

What we expect:
  - a command's output and exit code come back to the model
  - every command starts in the workspace folder
  - a command that runs too long is stopped at the timeout
  - nothing a command started is left running afterwards,
    whether it timed out or finished normally

Run from the repo root: venv/bin/python -m pytest tests/test_run_shell.py -v
"""
import random
import subprocess
import time

import pytest

import utils
from agent_config import ROOT
from utils import run_shell

# ---------- helpers --------------------------------------------------------

def unique_sleep():
    """A sleep command with a random duration, so pgrep finds only ours."""
    return f"sleep 97.{random.randint(1000, 9999)}"


def is_running(command):
    """True if a process with exactly this command line is still alive."""
    found = subprocess.run(["pgrep", "-f", command], capture_output=True)
    return found.returncode == 0


def is_gone_soon(command, seconds=3):
    """A killed process can take a moment to disappear; wait up to `seconds`."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if not is_running(command):
            return True
        time.sleep(0.1)
    return False


@pytest.fixture
def short_timeout(monkeypatch):
    """Make run_shell give up after 1 second instead of 30."""
    monkeypatch.setattr(utils, "SHELL_TIMEOUT", 1)


@pytest.fixture
def background_sleep():
    """A unique background command; killed afterwards even if the test fails."""
    command = unique_sleep()
    yield command
    subprocess.run(["pkill", "-f", command])


# ---------- normal commands ------------------------------------------------

def test_a_simple_command_returns_its_output():
    result = run_shell("echo hello")

    assert result.startswith("exit=0")
    assert "hello" in result


def test_a_failing_command_reports_its_exit_code():
    result = run_shell("exit 3")

    assert result.startswith("exit=3")


def test_errors_are_returned_on_stderr():
    result = run_shell("ls this-file-does-not-exist")

    assert not result.startswith("exit=0")
    assert "this-file-does-not-exist" in result.split("stderr:")[1]


def test_every_command_starts_in_the_workspace():
    result = run_shell("pwd")

    assert ROOT in result


def test_long_output_is_cut_to_5000_characters():
    result = run_shell("python3 -c \"print('x' * 20000)\"")

    stdout = result.split("stdout:\n")[1].split("\nstderr:")[0]
    assert len(stdout) == 5000


def test_a_command_cannot_read_the_harness_input():
    # head -1 waits for one line of input. With its own empty input,
    # it must get nothing and return at once.
    started = time.monotonic()

    result = run_shell("head -1")

    stdout = result.split("stdout:\n")[1].split("\nstderr:")[0]
    assert result.startswith("exit=0")
    assert stdout == "", "the command read input that was not meant for it"
    assert time.monotonic() - started < 5, "the command waited for input"


# ---------- timeouts -------------------------------------------------------

def test_a_slow_command_is_stopped_at_the_timeout(short_timeout):
    started = time.monotonic()

    result = run_shell("sleep 10")

    assert result.startswith("error: command timed out")
    assert time.monotonic() - started < 5, "should give up after ~1s, not wait 10s"


def test_a_background_process_is_killed_at_the_timeout(short_timeout, background_sleep):
    # The command starts a background sleep, then keeps the shell busy past the timeout.
    result = run_shell(f"{background_sleep} & sleep 10")

    assert result.startswith("error: command timed out")
    assert is_gone_soon(background_sleep), "the background process survived the timeout"


# ---------- nothing left behind --------------------------------------------

def test_a_background_process_is_killed_when_the_command_ends(background_sleep):
    # The shell returns at once; the background sleep would otherwise live on.
    result = run_shell(f"{background_sleep} > /dev/null 2>&1 &")

    assert result.startswith("exit=0")
    assert is_gone_soon(background_sleep), "the background process outlived the command"
