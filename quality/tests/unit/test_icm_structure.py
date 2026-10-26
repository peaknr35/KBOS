"""The repo keeps explaining itself: every folder has a contract, routers stay short, links and routes resolve."""

from __future__ import annotations

import importlib.util
import shutil
import subprocess

import pytest

from kbos.paths import ROOT

_spec = importlib.util.spec_from_file_location("check_icm", ROOT / "ops" / "scripts" / "check_icm.py")
check_icm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_icm)


@pytest.mark.skipif(not (ROOT / ".git").exists() or not shutil.which("git"), reason="needs the git checkout")
def test_repo_passes_the_icm_check():
    problems = check_icm.check(ROOT)
    assert problems == [], "\n".join(problems)


def test_check_catches_a_folder_without_a_contract(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / "CLAUDE.md").write_text("# x\nsee `lib/`\n", encoding="utf-8")
    (tmp_path / "CONTEXT.md").write_text("# router\n[gone](missing.md)\n", encoding="utf-8")
    (tmp_path / "lib").mkdir()
    (tmp_path / "lib" / "a.py").write_text("", encoding="utf-8")
    (tmp_path / "lib" / "b.py").write_text("", encoding="utf-8")
    problems = check_icm.check(tmp_path)
    assert any(p.startswith("lib/: 2 entries but no CONTEXT.md") for p in problems)
    assert any("broken link → missing.md" in p for p in problems)
