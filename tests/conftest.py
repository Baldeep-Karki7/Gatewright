"""Shared test helpers for the file tools (read_file, write_file, edit_file, list_dir).

The `workspace` fixture points the tools at a fresh temporary folder and forgets
past reads, so no test ever touches the repo.
"""
import os

import pytest

import utils
from utils import forget_reads


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    """Point the file tools at a fresh empty folder; forget past reads."""
    root = os.path.realpath(tmp_path)          # macOS: /var -> /private/var
    monkeypatch.setattr(utils, "ROOT", root)
    forget_reads()
    yield root
    forget_reads()


def make_file(workspace, name, text):
    """Create a file directly, the way a user or another program would."""
    path = os.path.join(workspace, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
    return path


def contents(workspace, name):
    with open(os.path.join(workspace, name)) as f:
        return f.read()


def changed_by_someone_else(path, text):
    """Rewrite the file and give it a clearly newer modification time."""
    with open(path, "w") as f:
        f.write(text)
    st = os.stat(path)
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000_000))


def numbered_lines(n):
    return "".join(f"line {i}\n" for i in range(1, n + 1))
