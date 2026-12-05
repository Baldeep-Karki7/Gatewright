"""list_dir: list a folder two levels deep, with paths the model can use directly.

  - two levels: the folder's own files and folders, and what is inside those
  - paths are relative to the workspace (shop/cart.py), folders end with "/"
  - hidden files and folders (.git, .env) are left out
  - sorted, and the folder itself is not listed
  - an empty folder says so; a missing path or a file is an error

Every test runs in its own temporary folder (never in the repo).
Run from the repo root: venv/bin/python -m pytest tests/test_list_dir.py -v
"""
import os

import pytest

from tests.conftest import make_file
from utils import list_dir


def test_files_and_folders_two_levels_deep(workspace):
    make_file(workspace, "calc.py", "")
    make_file(workspace, "shop/cart.py", "")
    make_file(workspace, "shop/deep/far.py", "")

    lines = list_dir(".").splitlines()

    assert "calc.py" in lines and "shop/" in lines
    assert "shop/cart.py" in lines and "shop/deep/" in lines, "level 2 is shown"
    assert "shop/deep/far.py" not in lines, "level 3 is not"


def test_paths_are_relative_to_the_workspace(workspace):
    make_file(workspace, "shop/cart.py", "")

    result = list_dir("shop")

    assert result.splitlines() == ["shop/cart.py"]
    assert workspace not in result, "no absolute paths"


def test_folders_end_with_a_slash(workspace):
    os.makedirs(os.path.join(workspace, "docs"))
    make_file(workspace, "README.md", "")

    assert list_dir(".").splitlines() == ["README.md", "docs/"]


def test_the_result_is_sorted(workspace):
    for name in ["b.py", "a.py", "c.py"]:
        make_file(workspace, name, "")

    assert list_dir(".").splitlines() == ["a.py", "b.py", "c.py"]


def test_hidden_files_and_folders_are_left_out(workspace):
    make_file(workspace, ".env", "KEY=secret\n")
    make_file(workspace, ".git/config", "")
    make_file(workspace, "app.py", "")

    assert list_dir(".").splitlines() == ["app.py"]


def test_the_default_and_an_empty_path_list_the_workspace(workspace):
    make_file(workspace, "app.py", "")

    assert list_dir() == "app.py"
    assert list_dir("") == "app.py"
    assert list_dir("  .  ") == "app.py", "spaces around the path are ignored"


def test_an_empty_folder_says_so(workspace):
    os.makedirs(os.path.join(workspace, "empty"))

    assert list_dir("empty") == "(empty folder)"


def test_a_missing_path_is_an_error(workspace):
    assert list_dir("nope").startswith("error:")


def test_a_file_is_an_error_that_names_the_right_tools(workspace):
    make_file(workspace, "calc.py", "")

    result = list_dir("calc.py")

    assert result.startswith("error:")
    assert "read_file" in result and "grep" in result


def test_a_folder_outside_the_workspace_cannot_be_listed(workspace):
    with pytest.raises(ValueError, match="outside workspace"):
        list_dir("../..")
