#!/usr/bin/env python3
"""
rev_setup.py — guided, reversible setup for RRS investigations. It never installs software.

    python rev_setup.py doctor                 what's installed, what's connected, what to do next (read-only)
    python rev_setup.py guided                 doctor → settings → connect agents, asking before every change
    python rev_setup.py connect [--client claude-code,codex,cursor,claude-desktop,gemini] [--dry-run] [--yes]
    python rev_setup.py disconnect [--client ...]
    python rev_setup.py undo                   restore everything the last setup run changed
    python rev_setup.py log                    every change setup has made, with backups
    python rev_setup.py settings [--set key=value ...]

Every file it edits is backed up first under $RRS_HOME/setup/backups/<run>/ and every
action is appended to $RRS_HOME/setup/history.jsonl. Rerun any time; it is idempotent.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rev_targets  # noqa: E402

SERVER_NAME = "rrs"
SETTINGS_DEFAULTS = {"allow_runtime": False, "default_llm": "none", "snapshot": True}
SETTINGS_HELP = {"allow_runtime": "let agents run websites in a sandboxed browser to observe a feature (true/false)",
                 "default_llm": "rewrite explanations with a model: none, auto, anthropic, openai, ollama… (uncited sentences are dropped)",
                 "snapshot": "take scripts-removed UI screenshots of local apps (true/false)"}


def home() -> Path:
    return Path(os.environ.get("HOME") or Path.home())


def setup_dir() -> Path:
    p = rev_targets.rrs_home() / "setup"
    p.mkdir(parents=True, exist_ok=True)
    return p


def settings_path() -> Path:
    return rev_targets.rrs_home() / "config" / "investigate.json"


def load_settings() -> dict:
    try:
        return {**SETTINGS_DEFAULTS, **json.loads(settings_path().read_text(encoding="utf-8"))}
    except Exception:  # noqa: BLE001
        return dict(SETTINGS_DEFAULTS)


def server_cmd() -> tuple[str, list[str]]:
    return sys.executable, [str(HERE / "rev_mcp.py")]


def history(event: dict) -> None:
    event = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), **event}
    with open(setup_dir() / "history.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(event) + "\n")


def read_history() -> list[dict]:
    p = setup_dir() / "history.jsonl"
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()] if p.exists() else []


# ------------------------------------------------------------------ clients

def desktop_config() -> Path:
    s = platform.system()
    if s == "Darwin":
        return home() / "Library/Application Support/Claude/claude_desktop_config.json"
    if s == "Windows":
        return Path(os.environ.get("APPDATA", home() / "AppData/Roaming")) / "Claude/claude_desktop_config.json"
    return home() / ".config/Claude/claude_desktop_config.json"


def clients() -> dict:
    """Each client: how to detect it, where its MCP config lives, and how to register."""
    return {
        "claude-code": {"label": "Claude Code", "detect": bool(shutil.which("claude")) or (home() / ".claude.json").exists() or (home() / ".claude").exists(),
                        "file": home() / ".claude.json", "format": "json", "cli": "claude" if shutil.which("claude") and not os.environ.get("RRS_SETUP_NO_CLI") else None},
        "codex": {"label": "Codex CLI", "detect": bool(shutil.which("codex")) or (home() / ".codex").exists(),
                  "file": home() / ".codex" / "config.toml", "format": "toml", "cli": "codex" if shutil.which("codex") and not os.environ.get("RRS_SETUP_NO_CLI") else None},
        "cursor": {"label": "Cursor", "detect": (home() / ".cursor").exists(), "file": home() / ".cursor" / "mcp.json", "format": "json", "cli": None},
        "claude-desktop": {"label": "Claude Desktop", "detect": desktop_config().parent.exists(), "file": desktop_config(), "format": "json", "cli": None},
        "gemini": {"label": "Gemini CLI", "detect": bool(shutil.which("gemini")) or (home() / ".gemini").exists(),
                   "file": home() / ".gemini" / "settings.json", "format": "json", "cli": None},
    }


def registered(c: dict) -> dict | None:
    f: Path = c["file"]
    if not f.exists():
        return None
    try:
        if c["format"] == "json":
            d = json.loads(f.read_text(encoding="utf-8") or "{}")
            return (d.get("mcpServers") or {}).get(SERVER_NAME)
        txt = f.read_text(encoding="utf-8")
        try:
            import tomllib  # Python 3.11+: real TOML parsing (handles escaped Windows paths)
            s = (tomllib.loads(txt).get("mcp_servers") or {}).get(SERVER_NAME)
            return {"command": s.get("command", ""), "args": list(s.get("args", []))} if s else None
        except ImportError:
            pass
        m = re.search(rf"^\[mcp_servers\.{SERVER_NAME}\]\s*\n((?:(?!\[).*\n?)*)", txt, re.M)
        if m:
            unq = lambda s: re.sub(r'\\(["\\])', r"\1", s)  # noqa: E731  undo toml_block's escaping
            cmd = re.search(r'command\s*=\s*"((?:[^"\\]|\\.)*)"', m.group(1))
            args = re.search(r"args\s*=\s*\[(.*?)\]", m.group(1), re.S)
            return {"command": unq(cmd.group(1)) if cmd else "",
                    "args": [unq(a) for a in re.findall(r'"((?:[^"\\]|\\.)*)"', args.group(1))] if args else []}
    except Exception:  # noqa: BLE001
        return {"error": "config file could not be parsed"}
    return None


def toml_block(cmd: str, args: list[str]) -> str:
    q = lambda s: '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'  # noqa: E731
    return f"\n[mcp_servers.{SERVER_NAME}]\ncommand = {q(cmd)}\nargs = [{', '.join(q(a) for a in args)}]\nstartup_timeout_sec = 20\ntool_timeout_sec = 600\n"


def plan_change(key: str, c: dict, remove: bool = False) -> dict | None:
    cmd, args = server_cmd()
    cur = registered(c)
    want = {"command": cmd, "args": args}
    if not remove and cur and cur.get("command") == cmd and cur.get("args") == args:
        return None
    if remove and not cur:
        return None
    if c["cli"] and key == "claude-code":
        command = ["claude", "mcp", "remove", "--scope", "user", SERVER_NAME] if remove else \
                  ["claude", "mcp", "add", "--scope", "user", "--transport", "stdio", SERVER_NAME, "--", cmd, *args]
        pre = [["claude", "mcp", "remove", "--scope", "user", SERVER_NAME]] if cur and not remove else []
        return {"client": key, "label": c["label"], "kind": "cli", "commands": pre + [command], "file": str(c["file"]),
                "summary": f"{'remove' if remove else ('update' if cur else 'add')} the '{SERVER_NAME}' MCP server for your user via the claude CLI"}
    if c["cli"] and key == "codex":
        command = ["codex", "mcp", "remove", SERVER_NAME] if remove else ["codex", "mcp", "add", SERVER_NAME, "--", cmd, *args]
        pre = [["codex", "mcp", "remove", SERVER_NAME]] if cur and not remove else []
        return {"client": key, "label": c["label"], "kind": "cli", "commands": pre + [command], "file": str(c["file"]),
                "summary": f"{'remove' if remove else ('update' if cur else 'add')} the '{SERVER_NAME}' MCP server via the codex CLI"}
    f: Path = c["file"]
    before = f.read_text(encoding="utf-8") if f.exists() else ""
    if c["format"] == "json":
        try:
            d = json.loads(before) if before.strip() else {}
        except json.JSONDecodeError:
            return {"client": key, "label": c["label"], "kind": "skip", "file": str(f),
                    "summary": f"{f} is not valid JSON; fix it by hand, then rerun setup"}
        servers = d.setdefault("mcpServers", {})
        if remove:
            servers.pop(SERVER_NAME, None)
        else:
            servers[SERVER_NAME] = {"type": "stdio", **want} if key == "claude-code" else dict(want)
        after = json.dumps(d, indent=2) + "\n"
    else:
        stripped = re.sub(rf"\n?^\[mcp_servers\.{SERVER_NAME}\]\s*\n(?:(?!\[).*\n?)*", "\n", before, flags=re.M).rstrip() + "\n"
        after = stripped if remove else stripped.rstrip("\n") + "\n" + toml_block(cmd, args)
        if not before.strip() and not remove:
            after = toml_block(cmd, args).lstrip()
    return {"client": key, "label": c["label"], "kind": "file", "file": str(f), "before": before, "after": after,
            "summary": f"{'remove' if remove else ('update' if cur else 'add')} '{SERVER_NAME}' in {f}"}


def show_diff(ch: dict) -> str:
    import difflib
    if ch["kind"] == "cli":
        return "\n".join("    $ " + " ".join(cmd) for cmd in ch["commands"])
    d = difflib.unified_diff(ch["before"].splitlines(), ch["after"].splitlines(), "before", "after", lineterm="", n=1)
    return "\n".join("    " + x for x in list(d)[:60])


def ask(q: str, yes: bool) -> bool:
    if yes:
        return True
    if not sys.stdin.isatty():
        print(f"{q} [y/N] (no terminal to answer; skipped — rerun with --yes to approve)")
        return False
    return input(f"{q} [y/N] ").strip().lower() in ("y", "yes")


def apply_changes(changes: list[dict], yes: bool, dry: bool, run_id: str) -> list[dict]:
    done = []
    bdir = setup_dir() / "backups" / run_id
    for ch in changes:
        print(f"\n• {ch['label']}: {ch['summary']}")
        if ch["kind"] == "skip":
            continue
        print(show_diff(ch))
        if dry:
            print("  (dry run: nothing changed)")
            continue
        if not ask("  Apply this change?", yes):
            history({"run": run_id, "action": "declined", "client": ch["client"], "summary": ch["summary"]})
            continue
        if ch["kind"] == "file":
            f = Path(ch["file"])
            backup = None
            if f.exists():
                bdir.mkdir(parents=True, exist_ok=True)
                backup = bdir / (re.sub(r"[^\w.-]", "_", str(f)))
                shutil.copy2(f, backup)
            f.parent.mkdir(parents=True, exist_ok=True)
            tmp = f.with_name(f.name + ".rrs-tmp")
            tmp.write_text(ch["after"], encoding="utf-8")
            os.replace(tmp, f)
            history({"run": run_id, "action": "edited", "client": ch["client"], "file": str(f), "backup": str(backup) if backup else None,
                     "created": backup is None, "summary": ch["summary"]})
            print(f"  done{' (backup: ' + str(backup) + ')' if backup else ' (new file)'}")
        else:
            f = Path(ch["file"])
            backup = None
            if f.exists():
                bdir.mkdir(parents=True, exist_ok=True)
                backup = bdir / (re.sub(r"[^\w.-]", "_", str(f)))
                shutil.copy2(f, backup)
            results = []
            for cmd in ch["commands"]:
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=60, encoding="utf-8", errors="replace")
                results.append({"cmd": cmd, "code": r.returncode, "out": (r.stdout + r.stderr)[-300:]})
            ok = results[-1]["code"] == 0
            history({"run": run_id, "action": "cli", "client": ch["client"], "commands": ch["commands"], "results": results,
                     "file": str(f), "backup": str(backup) if backup else None, "ok": ok, "summary": ch["summary"]})
            print("  done" if ok else f"  failed: {results[-1]['out']}")
        done.append(ch)
    return done


def run_id() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S-") + os.urandom(2).hex()


def connect(selected: list[str] | None, yes: bool, dry: bool, remove: bool = False) -> int:
    cs = clients()
    keys = selected or [k for k, c in cs.items() if c["detect"]]
    if not keys:
        print("No supported agent found (Claude Code, Codex, Cursor, Claude Desktop, Gemini CLI).")
        cmd, args = server_cmd()
        print(f"Register manually as a stdio MCP server:\n  command: {cmd}\n  args:    {json.dumps(args)}")
        return 0
    changes = []
    for k in keys:
        if k not in cs:
            print(f"unknown client {k}; choose from {', '.join(cs)}")
            return 2
        ch = plan_change(k, cs[k], remove)
        if ch:
            changes.append(ch)
        else:
            print(f"• {cs[k]['label']}: {'not registered' if remove else 'already connected'}; nothing to do")
    if not changes:
        return 0
    rid = run_id()
    history({"run": rid, "action": "plan", "changes": [c["summary"] for c in changes], "dry_run": dry})
    done = apply_changes(changes, yes, dry, rid)
    if done and not dry:
        print("\nRestart those agents so they load the server. Undo any time: rrs.py setup --undo")
    return 0


def undo() -> int:
    hist = read_history()
    runs = [h["run"] for h in hist if h.get("action") in ("edited", "cli")]
    if not runs:
        print("Setup hasn't changed anything yet.")
        return 0
    last = runs[-1]
    rid = run_id()
    for h in reversed([h for h in hist if h.get("run") == last and h.get("action") in ("edited", "cli")]):
        f = Path(h["file"])
        if h.get("backup") and Path(h["backup"]).exists():
            shutil.copy2(h["backup"], f)
            print(f"restored {f} from {h['backup']}")
            history({"run": rid, "action": "restored", "of_run": last, "file": str(f), "backup": h["backup"]})
        elif h.get("created") and f.exists():
            f.unlink()
            print(f"removed {f} (setup had created it)")
            history({"run": rid, "action": "removed", "of_run": last, "file": str(f)})
        elif h.get("action") == "cli" and h["client"] == "claude-code":
            subprocess.run(["claude", "mcp", "remove", "--scope", "user", SERVER_NAME], capture_output=True, text=True, encoding="utf-8", errors="replace")
            print("removed the claude-code registration")
            history({"run": rid, "action": "cli-undo", "of_run": last, "client": "claude-code"})
    return 0


def show_log() -> int:
    hist = read_history()
    if not hist:
        print("No setup history yet.")
    for h in hist:
        what = h.get("summary") or ", ".join(h.get("changes", [])) or h.get("file") or ""
        extra = f"  backup: {h['backup']}" if h.get("backup") else ""
        print(f"{h['at']}  run {h['run']}  {h['action']:<9} {what}{extra}")
    return 0


def settings_cmd(pairs: list[str] | None) -> int:
    s = load_settings()
    if pairs:
        for kv in pairs:
            k, _, v = kv.partition("=")
            if k not in SETTINGS_DEFAULTS:
                print(f"unknown setting {k}; known: {', '.join(SETTINGS_DEFAULTS)}")
                return 2
            s[k] = (v.lower() in ("1", "true", "yes", "on")) if isinstance(SETTINGS_DEFAULTS[k], bool) else v
        settings_path().parent.mkdir(parents=True, exist_ok=True)
        settings_path().write_text(json.dumps(s, indent=2), encoding="utf-8")
        history({"run": run_id(), "action": "settings", "summary": ", ".join(pairs)})
    for k, v in s.items():
        print(f"{k:<14} {json.dumps(v):<8} {SETTINGS_HELP[k]}")
    return 0


# ------------------------------------------------------------------ doctor

def _version(cmd: list[str]) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=10, encoding="utf-8", errors="replace")
        return (r.stdout or r.stderr).strip().splitlines()[0][:80] if (r.stdout or r.stderr).strip() else ""
    except Exception:  # noqa: BLE001
        return ""


def doctor() -> dict:
    checks = []

    def add(name, status, detail, fix="", needed_for=""):
        checks.append({"name": name, "status": status, "detail": detail, "fix": fix, "needed_for": needed_for})
    v = sys.version_info
    add("Python", "ok" if v >= (3, 10) else "missing", platform.python_version(), "install Python 3.10+", "everything")
    pw = "missing"
    try:
        from playwright.sync_api import sync_playwright  # noqa: F401
        pw = "ok"
        detail = "Playwright for Python"
        try:
            with sync_playwright() as p:
                exe = p.chromium.executable_path
            if not Path(exe).exists():
                pw, detail = "partial", "Playwright installed but Chromium isn't downloaded"
        except Exception as e:  # noqa: BLE001
            pw, detail = "partial", f"Playwright installed; browser check failed: {str(e)[:80]}"
    except Exception:  # noqa: BLE001
        detail = "not installed"
    add("Browser (Playwright)", pw, detail, "pip install playwright && python -m playwright install chromium",
        "screenshots; --runtime on websites")
    od = shutil.which("objdump") or shutil.which("llvm-objdump")
    add("Disassembler (objdump)", "ok" if od else "optional", _version([od, "--version"]) if od else "not found",
        "Linux: apt install binutils · macOS: xcode-select --install (llvm-objdump) · Windows: install LLVM", "native binaries: call graphs and string cross-references")
    gh = shutil.which("analyzeHeadless") or (Path(os.environ["GHIDRA_INSTALL_DIR"]) / "support/analyzeHeadless" if os.environ.get("GHIDRA_INSTALL_DIR") else None)
    add("Ghidra (decompiler)", "ok" if gh and Path(gh).exists() else "optional", str(gh) if gh else "not found",
        "download from ghidra-sre.org and set GHIDRA_INSTALL_DIR", "pseudocode for native functions (future provider)")
    for tool, why in (("rizin", "alternative disassembler"), ("jadx", "Android .dex decompilation"), ("java", "Ghidra/JADX runtime")):
        p = shutil.which(tool)
        add(tool, "ok" if p else "optional", p or "not found", "", why)
    add("GitHub CLI (gh)", "ok" if shutil.which("gh") else "optional", shutil.which("gh") or "not found", "https://cli.github.com", "private GitHub repos")
    rh = rev_targets.rrs_home()
    try:
        rh.mkdir(parents=True, exist_ok=True)
        (rh / ".write-test").write_text("x", encoding="utf-8")
        (rh / ".write-test").unlink()
        add("Workspace", "ok", f"{rh} (investigations, cache, setup history)")
    except OSError as e:
        add("Workspace", "missing", f"{rh} is not writable: {e}", "set RRS_HOME to a writable folder")
    agents = []
    for k, c in clients().items():
        reg = registered(c)
        cmd, args = server_cmd()
        state = "connected" if reg and reg.get("command") == cmd and reg.get("args") == args else ("stale" if reg else ("not connected" if c["detect"] else "not installed"))
        agents.append({"client": k, "label": c["label"], "state": state, "config": str(c["file"])})
    nxt = []
    if pw != "ok":
        nxt.append("For screenshots: pip install playwright && python -m playwright install chromium")
    if any(a["state"] in ("not connected", "stale") for a in agents):
        nxt.append("Connect your agents (asks before each change): rrs.py connect")
    hist = rev_targets.rrs_home() / "investigations" / "index.jsonl"
    n = len(hist.read_text(encoding="utf-8").splitlines()) if hist.exists() else 0
    return {"checks": checks, "agents": agents, "settings": load_settings(), "investigations": n,
            "server": {"command": server_cmd()[0], "args": server_cmd()[1]}, "next_steps": nxt}


def print_doctor(d: dict) -> None:
    mark = {"ok": "✓", "partial": "~", "optional": "·", "missing": "✗"}
    print("RRS doctor (read-only; nothing was changed)\n")
    for c in d["checks"]:
        print(f" {mark.get(c['status'], '?')} {c['name']:<24} {c['detail']}" + (f"   → {c['fix']}" if c["status"] != "ok" and c["fix"] else ""))
        if c["status"] != "ok" and c["needed_for"]:
            print(f"   {'':<24} needed for: {c['needed_for']}")
    print("\nAgents")
    for a in d["agents"]:
        print(f" {'✓' if a['state'] == 'connected' else '·'} {a['label']:<16} {a['state']:<14} {a['config']}")
    print(f"\nSettings: {json.dumps(d['settings'])}   Investigations so far: {d['investigations']}")
    for n in d["next_steps"]:
        print(f"Next: {n}")


def guided(yes: bool) -> int:
    d = doctor()
    print_doctor(d)
    print("\nSettings (press Enter to keep the current value)")
    s = load_settings()
    if sys.stdin.isatty() and not yes:
        for k, v in s.items():
            ans = input(f"  {k} [{json.dumps(v)}] — {SETTINGS_HELP[k]}: ").strip()
            if ans:
                s[k] = ans.lower() in ("1", "true", "yes", "y", "on") if isinstance(SETTINGS_DEFAULTS[k], bool) else ans
        if s != load_settings() and ask("  Save these settings?", False):
            settings_path().parent.mkdir(parents=True, exist_ok=True)
            settings_path().write_text(json.dumps(s, indent=2), encoding="utf-8")
            history({"run": run_id(), "action": "settings", "summary": json.dumps(s)})
    print("\nConnect agents")
    return connect(None, yes, dry=False)


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("doctor"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("guided"); p.add_argument("--yes", action="store_true")
    for n in ("connect", "disconnect"):
        p = sub.add_parser(n); p.add_argument("--client"); p.add_argument("--dry-run", action="store_true"); p.add_argument("--yes", action="store_true")
    sub.add_parser("undo"); sub.add_parser("log")
    p = sub.add_parser("settings"); p.add_argument("--set", nargs="*")
    a = ap.parse_args()
    if a.cmd == "doctor":
        d = doctor()
        print(json.dumps(d, indent=2)) if a.json else print_doctor(d)
        return 0
    if a.cmd == "guided":
        return guided(a.yes)
    if a.cmd in ("connect", "disconnect"):
        return connect(a.client.split(",") if a.client else None, a.yes, a.dry_run, remove=a.cmd == "disconnect")
    if a.cmd == "undo":
        return undo()
    if a.cmd == "log":
        return show_log()
    return settings_cmd(a.set)


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
