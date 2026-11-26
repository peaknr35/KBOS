"""Workspaces (M73 part 7): register a folder, git init only when needed, never replace a hook, and the pre-commit
scan stops a commit that holds something key-shaped."""

from __future__ import annotations

import shutil
import subprocess

import pytest

from kbos.world import workspaces as W

pytestmark = pytest.mark.skipif(not shutil.which("git"), reason="needs git")

# a made-up, key-shaped value, built in pieces so this file itself never looks like it holds one
FAKE = "sk-" + "ant-" + "api03-" + "A" * 40


def _git(folder, *args):
    return subprocess.run(["git", "-c", "user.email=t@example.com", "-c", "user.name=t", *args], cwd=folder,
                          capture_output=True, text=True)


def test_add_inits_git_adds_the_hook_and_registers(tmp_path):
    reg, folder = tmp_path / "workspaces.json", tmp_path / "site"
    folder.mkdir()
    d = W.add(reg, "site", folder)
    assert d["git_init"] and d["hook"] == "added"
    assert W.HOOK_MARK in (folder / ".git/hooks/pre-commit").read_text(encoding="utf-8")
    assert W.get(reg, "site")["folder"] == str(folder.resolve())
    assert W.add(reg, "site", folder)["hook"] == "already there"


def test_an_existing_hook_is_never_replaced(tmp_path):
    reg, folder = tmp_path / "workspaces.json", tmp_path / "app"
    folder.mkdir()
    _git(folder, "init", "-q")
    (folder / ".git/hooks/pre-commit").write_text("#!/bin/sh\necho mine\n", encoding="utf-8")
    assert W.add(reg, "app", folder)["hook"] == "kept yours"
    assert "mine" in (folder / ".git/hooks/pre-commit").read_text(encoding="utf-8")


def test_the_staged_scan_finds_a_key_and_passes_clean_files(tmp_path):
    folder = tmp_path / "repo"
    folder.mkdir()
    _git(folder, "init", "-q")
    (folder / "ok.py").write_text("print('hello')\n", encoding="utf-8")
    _git(folder, "add", "ok.py")
    assert W.scan_staged(folder) == []
    (folder / "config.py").write_text(f"KEY = '{FAKE}'\n", encoding="utf-8")
    _git(folder, "add", "config.py")
    assert W.scan_staged(folder) == ["config.py:1"]


def test_names_and_folders_are_checked_and_remove_leaves_the_folder(tmp_path):
    reg, folder = tmp_path / "workspaces.json", tmp_path / "x"
    folder.mkdir()
    with pytest.raises(ValueError):
        W.add(reg, "../bad", folder)
    with pytest.raises(ValueError):
        W.add(reg, "ok", tmp_path / "missing")
    W.add(reg, "ok", folder, git=False)
    with pytest.raises(ValueError):
        W.add(reg, "other", folder)                         # one folder, one name
    assert W.remove(reg, "ok") and folder.is_dir() and not W.remove(reg, "ok")
    with pytest.raises(KeyError):
        W.get(reg, "ok")
