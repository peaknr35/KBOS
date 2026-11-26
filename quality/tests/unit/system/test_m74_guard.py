"""M74 bug sweep, part A: the guard's gaps (S1-2 secret names Windows still opens, S1-3 Git Bash paths and Glob
wildcards across companies) and hook refresh (S1-4 the guard alone, and the capture hooks, kept current)."""

from __future__ import annotations

import json

import pytest

from kbos.guard import decide

ROOT = "E:/KBOS"
ISOLATE = ["E:/clients"]
HERE = "E:/clients/northwind"


def ev(tool, cwd="E:/work/site", **inp):
    return {"tool_name": tool, "tool_input": inp, "cwd": cwd}


# ---------------- S1-2: names Windows maps onto .env, and shell forms ----------------
@pytest.mark.parametrize("path", ["E:/KBOS/.env.", "E:/KBOS/.env ", "E:/KBOS/.env::$DATA", "E:/KBOS/.env. . ",
                                  "E:/KBOS/.env:$DATA", "C:/Users/me/.ssh/id_rsa.", "D:/certs/server.pem::$DATA"])
def test_windows_aliases_of_secret_files_are_not_read(path):
    why = decide(ev("Read", file_path=path), ROOT)
    assert why and "secrets" in why


@pytest.mark.parametrize("cmd", ["cat .env*", "cat <.env", "cat .e?v", "Get-Content .env,README.md",
                                 "Get-Content README.md,.env", "(cat .env)", "cat .env.", "cat '.env::$DATA'",
                                 "type .env?"])
def test_shell_forms_that_reach_env_are_blocked(cmd):
    why = decide(ev("Bash", command=cmd), ROOT)
    assert why and "secrets" in why


@pytest.mark.parametrize("path", ["E:/KBOS/.env.example", "E:/KBOS/.env.example.", "E:/KBOS/.env.sample",
                                  "E:/KBOS/.env.template", "E:/KBOS/README.md", "E:/KBOS/.environment.md"])
def test_shared_env_copies_and_plain_files_still_read(path):
    assert decide(ev("Read", file_path=path), ROOT) is None


@pytest.mark.parametrize("cmd", ["cat .env.example", "cp .env.example .env.sample", "cat <.env.example",
                                 "Get-Content .env.example,README.md", "ls *.md", "echo $ENVIRONMENT", "cat README.md"])
def test_harmless_shell_commands_still_run(cmd):
    assert decide(ev("Bash", command=cmd), ROOT) is None


# ---------------- S1-3: Git Bash drive paths and Glob wildcards ----------------
@pytest.mark.parametrize("cmd", ["cat /e/clients/harbor/notes.md", "cat '/e/clients/harbor/notes.md'",
                                 "ls /E/clients/harbor"])
def test_git_bash_drive_paths_into_a_sibling_are_blocked(cmd):
    why = decide(ev("Bash", cwd=HERE, command=cmd), ROOT, ISOLATE)
    assert why and "harbor" in why


def test_git_bash_path_inside_own_company_is_fine():
    assert decide(ev("Bash", cwd=HERE, command="cat /e/clients/northwind/notes.md"), ROOT, ISOLATE) is None
    assert decide(ev("Bash", cwd=HERE, command="ls /usr/bin /tmp/x"), ROOT, ISOLATE) is None


@pytest.mark.parametrize("pattern", ["../harbor/**/*.md", "../harbor/*", "E:/clients/harbor/**/*.md",
                                     "/e/clients/harbor/*.md", "../harb*/notes.md"])
def test_glob_wildcards_into_a_sibling_are_blocked(pattern):
    why = decide(ev("Glob", cwd=HERE, pattern=pattern), ROOT, ISOLATE)
    assert why and "reaches into" in why


def test_glob_wildcards_inside_own_company_are_fine():
    for pattern in ("**/*.md", "notes/*.md", "../northwind/**/*.py"):
        assert decide(ev("Glob", cwd=HERE, pattern=pattern), ROOT, ISOLATE) is None


def test_read_tool_git_bash_path_into_a_sibling_is_blocked():
    why = decide(ev("Read", cwd=HERE, file_path="/e/clients/harbor/notes.md"), ROOT, ISOLATE)
    assert why and "harbor" in why


# ---------------- S1-4: refresh keeps the guard and capture hooks current on their own ----------------
OLD = '"C:/old-venv/python.exe" -m '


def _hooks(f):
    return json.loads(f.read_text(encoding="utf-8")).get("hooks", {})


def _cmds(f, event):
    return [h["command"] for g in _hooks(f).get(event, []) for h in g.get("hooks", [])]


def _age(f, events):
    """Point every KBOS command in these events at an old Python (a moved venv)."""
    data = json.loads(f.read_text(encoding="utf-8"))
    for e in events:
        for g in data["hooks"][e]:
            for h in g["hooks"]:
                h["command"] = OLD + h["command"].split(" -m ", 1)[1]
    f.write_text(json.dumps(data), encoding="utf-8")


def test_refresh_fixes_a_stale_guard_installed_on_its_own(tmp_path):
    from kbos.connectors import claude_code as cc
    f = tmp_path / "settings.json"
    cc.install_guard(f)
    _age(f, ["PreToolUse"])
    assert cc.refresh_hooks(f) == ["PreToolUse"]
    assert _cmds(f, "PreToolUse") == [cc.hook_command(cc.GUARD_MARK)]
    assert not any(e in _hooks(f) for e in cc.HOOKS) and not cc.capture_installed(f)   # nothing added


def test_refresh_fixes_stale_capture_hooks(tmp_path):
    from kbos.connectors import claude_code as cc
    f = tmp_path / "settings.json"
    cc.install_hook(f)
    cc.install_capture(f)
    _age(f, list(cc.HOOKS) + list(cc.CAPTURE_EVENTS))
    changed = cc.refresh_hooks(f)
    assert set(changed) >= set(cc.CAPTURE_EVENTS) | set(cc.HOOKS)
    for e in cc.CAPTURE_EVENTS:
        assert _cmds(f, e) == [cc.hook_command(cc.CAPTURE_MARK)]
    assert cc.refresh_hooks(f) == []                                       # current: nothing to do


def test_refresh_fixes_capture_installed_on_its_own(tmp_path):
    from kbos.connectors import claude_code as cc
    f = tmp_path / "settings.json"
    cc.install_capture(f)
    _age(f, list(cc.CAPTURE_EVENTS))
    assert set(cc.refresh_hooks(f)) == set(cc.CAPTURE_EVENTS)
    assert _cmds(f, "SessionEnd") == [cc.hook_command(cc.CAPTURE_MARK)]
    assert not any(e in _hooks(f) for e in cc.HOOKS) and not cc.guard_installed(f)


def test_refresh_never_adds_guard_or_capture(tmp_path):
    from kbos.connectors import claude_code as cc
    f = tmp_path / "settings.json"
    cc.install_hook(f)
    _age(f, list(cc.HOOKS))
    cc.refresh_hooks(f)
    assert not cc.guard_installed(f) and not cc.capture_installed(f)
    empty = tmp_path / "none.json"
    assert cc.refresh_hooks(empty) == [] and not empty.exists()
