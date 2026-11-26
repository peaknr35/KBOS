"""M66: the session-start brief (`kbos context`) and the Claude Code hook that delivers it."""

from __future__ import annotations

import json
from pathlib import Path

from kbos import session_brief as B
from kbos.connectors import claude_code as cc


def test_brief_has_this_project_and_never_another(services):
    m = services.memory
    m.remember("The Harbor app must run without an internet connection", kind="fact", scope="project:Harbor")
    m.remember("The Globex portal ships on Tuesdays", kind="fact", scope="project:Globex")
    m.remember("I prefer short plain answers", kind="preference")
    m.remember("Just this once use cloud hosting for the demo", kind="preference")
    text = B.build(services.db.conn, Path("E:/Harbor/src"))
    assert "(project:Harbor)" in text and "without an internet connection" in text and "short plain answers" in text
    assert "Globex" not in text and "cloud hosting" not in text          # other projects and one-off exceptions stay out
    assert all(line.rstrip().endswith("]") for line in text.splitlines() if line.startswith("- "))


def test_brief_matches_the_project_spelling_and_stays_under_the_cap(services):
    m = services.memory
    for w in ("billing", "login", "search", "exports", "invoices", "uploads", "alerts", "reports"):
        m.remember(f"The Harbor {w} module is owned by the {w} squad and reviewed every sprint", kind="fact", scope="project:Harbor")
    text = B.build(services.db.conn, Path("E:/harbor (old)/docs"), max_tokens=120)
    assert "(project:Harbor)" in text and len(text) <= 120 * 4 + 80 and "cut to fit" in text


def test_hook_output_is_evidence_and_silent_without_a_database(tmp_path, monkeypatch, capsys):
    assert B.for_hook("") == "" and B.for_hook("x").startswith('<evidence source="kbos-session-start">')
    monkeypatch.setenv("KBOS_PATHS__DATA_DIR", str(tmp_path / "nothing"))
    assert B.main(["--for-hook"]) == 0 and capsys.readouterr().out == ""


def test_hook_install_keeps_settings_and_removes_cleanly(tmp_path):
    path = tmp_path / "settings.json"
    mine = {"model": "x", "hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "echo hi"}]}],
                                    "Stop": [{"hooks": [{"type": "command", "command": "beep"}]}]}}
    path.write_text(json.dumps(mine), encoding="utf-8")
    cc.install_hook(path)
    cc.install_hook(path)                                                 # twice: replaced, never doubled
    got = json.loads(path.read_text(encoding="utf-8"))
    cmds = [h["command"] for g in got["hooks"]["SessionStart"] for h in g["hooks"]]
    assert got["model"] == "x" and got["hooks"]["Stop"][0] == mine["hooks"]["Stop"][0]   # yours kept, KBOS's added after
    assert "echo hi" in cmds and sum(cc.HOOK_MARK in c for c in cmds) == 1
    assert cc.remove_hook(path) and json.loads(path.read_text(encoding="utf-8")) == mine
    assert not cc.remove_hook(path)


def test_hook_install_on_a_fresh_machine(tmp_path):
    path = tmp_path / ".claude" / "settings.json"
    cc.install_hook(path)
    assert cc.remove_hook(path) and json.loads(path.read_text(encoding="utf-8")) == {}
