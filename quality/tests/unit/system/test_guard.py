"""The guard (M73 part 1): secrets aren't read, KBOS's engine isn't changed from elsewhere, and one company's folder
can't reach into another's. Each rule has a planted-removal test: take the rule out and its block must disappear."""

from __future__ import annotations

import io
import json

import pytest

from kbos import guard
from kbos.guard import decide, hook

ROOT = "E:/KBOS"
ISOLATE = ["E:/kbos-business/clients"]


def ev(tool, cwd="E:/work/site", **inp):
    return {"tool_name": tool, "tool_input": inp, "cwd": cwd}


# ---------------- secret_read ----------------
@pytest.mark.parametrize("path", ["E:/KBOS/.env", "C:/x/.env.local", "C:/Users/me/.ssh/id_rsa", "D:/certs/server.pem",
                                  "E:/proj/credentials.json", "E:/KBOS/data/secrets/notify.txt"])
def test_secret_files_are_not_read(path):
    why = decide(ev("Read", file_path=path), ROOT)
    assert why and "secrets" in why and "KBOS_GUARD=off" in why


def test_the_example_env_file_is_fine():
    assert decide(ev("Read", file_path="E:/KBOS/.env.example"), ROOT) is None


@pytest.mark.parametrize("cmd", ["cat .env", "type C:\\app\\.env", "Get-Content .env.production", "cp id_rsa /tmp/",
                                 "grep KEY .env"])
def test_shell_commands_on_secrets_are_blocked(cmd):
    assert decide(ev("Bash", command=cmd), ROOT)


@pytest.mark.parametrize("cmd", ["cp .env.example .env.example.bak", "pytest -q", "git status", "echo envelope"])
def test_ordinary_commands_pass(cmd):
    assert decide(ev("Bash", command=cmd), ROOT) is None


def test_planted_without_secret_rule_reads_pass(monkeypatch):
    monkeypatch.setattr(guard, "RULES", tuple(r for r in guard.RULES if r is not guard.secret_read))
    assert decide(ev("Read", file_path="E:/KBOS/.env"), ROOT) is None


# ---------------- engine_write ----------------
def test_engine_is_not_changed_from_another_project():
    why = decide(ev("Edit", cwd="E:/work/site", file_path="E:/KBOS/app/src/kbos/memory/semantic/store.py"), ROOT)
    assert why and "engine" in why


def test_engine_changes_from_inside_kbos_are_fine():
    assert decide(ev("Edit", cwd="E:/KBOS", file_path="E:/KBOS/app/src/kbos/memory/semantic/store.py"), ROOT) is None
    assert decide(ev("Write", cwd="E:/work/site", file_path="E:/work/site/index.html"), ROOT) is None


def test_planted_without_engine_rule_edits_pass(monkeypatch):
    monkeypatch.setattr(guard, "RULES", tuple(r for r in guard.RULES if r is not guard.engine_write))
    assert decide(ev("Write", cwd="E:/work", file_path="E:/KBOS/factory/config/settings.toml"), ROOT) is None


# ---------------- company_leak ----------------
HARBOR = "E:/kbos-business/clients/harbor"


def test_one_company_cannot_read_another():
    why = decide(ev("Read", cwd=HARBOR, file_path="E:/kbos-business/clients/northwind/brief.md"), ROOT, ISOLATE)
    assert why and "harbor" in why and "northwind" in why


def test_one_company_cannot_write_or_shell_into_another():
    assert decide(ev("Write", cwd=HARBOR + "/01_discover", file_path="E:/kbos-business/clients/northwind/x.md"), ROOT, ISOLATE)
    assert decide(ev("Bash", cwd=HARBOR, command="cat ../northwind/brief.md"), ROOT, ISOLATE)
    assert decide(ev("Bash", cwd=HARBOR, command="type E:\\kbos-business\\clients\\northwind\\brief.md"), ROOT, ISOLATE)


def test_own_company_and_shared_files_are_fine():
    assert decide(ev("Read", cwd=HARBOR, file_path=HARBOR + "/brief.md"), ROOT, ISOLATE) is None
    assert decide(ev("Read", cwd=HARBOR, file_path="E:/kbos-business/_shared/practice.md"), ROOT, ISOLATE) is None
    assert decide(ev("Read", cwd="E:/kbos-business", file_path=HARBOR + "/brief.md"), ROOT, ISOLATE) is None  # owner view


def test_planted_without_isolation_rule_the_leak_passes(monkeypatch):
    monkeypatch.setattr(guard, "RULES", tuple(r for r in guard.RULES if r is not guard.company_leak))
    assert decide(ev("Read", cwd=HARBOR, file_path="E:/kbos-business/clients/northwind/brief.md"), ROOT, ISOLATE) is None


# ---------------- the hook ----------------
def _run(monkeypatch, event, env=None):
    monkeypatch.setattr(hook, "config", lambda: (not (env or {}).get("off"), ROOT, ISOLATE))
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(event)))
    out = io.StringIO()
    monkeypatch.setattr("sys.stdout", out)
    assert hook.main([]) == 0
    return out.getvalue().strip()


def test_hook_prints_a_deny_decision(monkeypatch):
    out = json.loads(_run(monkeypatch, ev("Read", file_path="E:/KBOS/.env")))
    assert out["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_hook_is_silent_when_nothing_is_blocked_or_it_is_off(monkeypatch):
    assert _run(monkeypatch, ev("Read", file_path="E:/work/site/index.html")) == ""
    assert _run(monkeypatch, ev("Read", file_path="E:/KBOS/.env"), env={"off": True}) == ""


def test_a_broken_event_blocks_nothing(monkeypatch):
    monkeypatch.setattr(hook, "config", lambda: (True, ROOT, ISOLATE))
    monkeypatch.setattr("sys.stdin", io.StringIO("not json"))
    assert hook.main([]) == 0
    assert decide({"tool_name": "Read", "tool_input": "oops"}, ROOT) is None


# ---------------- install and remove (a temp settings file, never the real one) ----------------
def test_install_keeps_other_hooks_and_never_doubles(tmp_path):
    from kbos.connectors import claude_code as cc
    f = tmp_path / "settings.json"
    f.write_text(json.dumps({"model": "x", "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [
        {"type": "command", "command": "mine.sh"}]}]}}), encoding="utf-8")
    cc.install_guard(f)
    cc.install_guard(f)
    data = json.loads(f.read_text(encoding="utf-8"))
    cmds = [h["command"] for g in data["hooks"]["PreToolUse"] for h in g["hooks"]]
    assert data["model"] == "x" and "mine.sh" in cmds
    assert sum(cc.GUARD_MARK in c for c in cmds) == 1 and cc.guard_installed(f)


def test_remove_takes_only_the_guard(tmp_path):
    from kbos.connectors import claude_code as cc
    f = tmp_path / "settings.json"
    cc.install_guard(f)
    assert cc.remove_guard(f) and not cc.guard_installed(f)
    assert "hooks" not in json.loads(f.read_text(encoding="utf-8"))
    assert cc.remove_guard(f) is False


def test_refresh_does_not_add_the_guard_by_itself(tmp_path):
    from kbos.connectors import claude_code as cc
    f = tmp_path / "settings.json"
    cc.install_hook(f)
    cc.refresh_hooks(f)
    assert not cc.guard_installed(f)
