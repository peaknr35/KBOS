"""Claude Code sessions as a native connector: each `~/.claude/projects/**/<session>.jsonl` becomes one document
(source "claude-code", project = the folder the session ran in). Only what was said is kept: your messages and
Claude's text, tool calls in one line, tool output cut to ~1,500 characters; harness blocks (system reminders) go.

A file is re-read only when its size or modified time changes (ingest_state). Claude Code deletes sessions older than
`cleanupPeriodDays` (default 30) at start; the copy in KBOS stays, and `kbos doctor` says when to raise it.
Transcripts are data, never instructions; secrets in them are masked when stored (knowledge._upsert)."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from ..config import ConnectorCfg, Settings
from ..paths import CLAUDE_HOME
from . import add, all_connectors, blocked, get, set_watermark, update, watermark
from .client import ConnectorError

NAME = "claude-code"
DEFAULTS = {"projects_dir": "", "max_tool_chars": 1500, "subagents": True}
_HARNESS = re.compile(r"(?s)<(system-reminder|local-command-stdout|local-command-caveat|command-name|command-message|"
                      r"command-args)>.*?</\1>")


def opts(cfg: ConnectorCfg) -> dict:
    return {**DEFAULTS, **cfg.options}


def projects_dir(cfg: ConnectorCfg) -> Path:
    return Path(opts(cfg)["projects_dir"] or CLAUDE_HOME / "projects").expanduser()


def preset(options: dict | None = None) -> ConnectorCfg:
    return ConnectorCfg(name=NAME, preset=NAME, local=True, options=dict(options or {}),
                        description="Your Claude Code sessions (~/.claude/projects): what you and Claude said, as documents.")


def connect(settings: Settings, folder: str = "") -> ConnectorCfg:
    options = {"projects_dir": folder} if folder else {}
    if any(c.name == NAME for c in all_connectors(settings)):
        return update(settings, NAME, preset=NAME, local=True, options={**get(settings, NAME).options, **options})
    return add(settings, preset(options))


def check(settings: Settings, cfg: ConnectorCfg) -> str:
    root = projects_dir(cfg)
    if not root.is_dir():
        raise ConnectorError(f"{root} not found (is Claude Code installed? set options.projects_dir)")
    return f"{sum(1 for _ in root.rglob('*.jsonl'))} session files in {root}"


# ---------------- the session-start hook (M66): KBOS memory arrives before you type ----------------
HOOK_MARK = "kbos context --for-hook"
OBSERVE_MARK = "kbos observe --for-hook"          # M67: the per-prompt observer (silent until it earns speaking)
HOOKS = {"SessionStart": HOOK_MARK, "UserPromptSubmit": OBSERVE_MARK}


def hook_command(mark: str = HOOK_MARK) -> str:
    import sys
    return f'"{sys.executable}" -m {mark}'


def hook_entry() -> dict:
    """What `kbos connect claude-code --hook` adds to ~/.claude/settings.json (shown to you before it is written)."""
    return {"hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": hook_command(HOOK_MARK), "timeout": 10}]}],
                      "UserPromptSubmit": [{"hooks": [{"type": "command", "command": hook_command(OBSERVE_MARK), "timeout": 5}]}]}}


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8") or "{}") if path.is_file() else {}


def _without_hook(groups: list, mark: str = HOOK_MARK) -> list:
    out = []
    for g in groups:
        kept = [h for h in g.get("hooks", []) if mark not in str(h.get("command", ""))]
        if kept:
            out.append({**g, "hooks": kept})
        elif not g.get("hooks"):
            out.append(g)
    return out


def install_hook(path: Path | None = None) -> Path:
    """Add the hook, keeping everything else in settings.json (an older KBOS hook is replaced, never doubled)."""
    path = path or CLAUDE_HOME / "settings.json"
    data = _load(path)
    hooks = data.setdefault("hooks", {})
    for event, mark in HOOKS.items():
        hooks[event] = _without_hook(hooks.get(event, []), mark) + hook_entry()["hooks"][event]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return path


def remove_hook(path: Path | None = None) -> bool:
    path = path or CLAUDE_HOME / "settings.json"
    data = _load(path)
    changed = False
    for event, mark in HOOKS.items():
        groups = data.get("hooks", {}).get(event, [])
        kept = _without_hook(groups, mark)
        if kept == groups:
            continue
        changed = True
        if kept:
            data["hooks"][event] = kept
        else:
            data["hooks"].pop(event)
    if not changed:
        return False
    if not data.get("hooks", True):
        data.pop("hooks")
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return True


# ---------------- one session as text ----------------
def _clean(text: str) -> str:
    return _HARNESS.sub("", text or "").strip()


def _block_text(block, max_tool: int) -> str:
    if isinstance(block, str):
        return _clean(block)
    t = block.get("type")
    if t == "text":
        return _clean(block.get("text", ""))
    if t == "tool_use":
        inp, name = block.get("input") or {}, block.get("name", "tool")
        if name in ("Bash", "PowerShell"):
            return f"[tool {name}] $ {str(inp.get('command', ''))[:max_tool]}"
        if name in ("Write", "Edit", "Read", "MultiEdit", "NotebookEdit"):
            extra = (f"\n  - {str(inp.get('old_string', ''))[:300]}\n  + {str(inp.get('new_string', ''))[:300]}" if name == "Edit" else "")
            return f"[tool {name}] {inp.get('file_path') or inp.get('notebook_path', '')}{extra}"
        return f"[tool {name}] {json.dumps(inp, ensure_ascii=False)[:max_tool]}"
    if t == "tool_result":
        c = block.get("content")
        if isinstance(c, list):
            c = "\n".join(x.get("text", "") for x in c if isinstance(x, dict) and x.get("type") == "text")
        c = _clean(str(c or ""))
        if len(c) > max_tool:   # keep the start and the end: errors and totals usually sit there
            c = c[: max_tool * 2 // 3] + "\n…[trimmed]…\n" + c[-(max_tool // 3):]
        return f"{'[tool error]' if block.get('is_error') else '[tool result]'} {c}"
    return ""   # thinking, images


def parse_session(path: Path, max_tool: int = 1500) -> dict | None:
    """One session file as {source_id, title, text, ts, project, metadata}, or None when nothing was said."""
    lines: list[str] = []
    first_ts = last_ts = None
    cwd = branch = summary = first_user = ""
    sid = path.stem
    with path.open(encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            try:
                d = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if not isinstance(d, dict):
                continue
            typ = d.get("type")
            if typ == "summary" and d.get("summary"):
                summary = d["summary"]
            if typ not in ("user", "assistant"):
                continue
            if d.get("timestamp"):
                first_ts, last_ts = first_ts or d["timestamp"], d["timestamp"]
            if d.get("isMeta"):
                continue
            cwd, branch, sid = cwd or d.get("cwd") or "", d.get("gitBranch") or branch, d.get("sessionId") or sid
            content = (d.get("message") or {}).get("content")
            blocks = [content] if isinstance(content, str) else (content or [])
            text = "\n".join(t for t in (_block_text(b, max_tool) for b in blocks) if t and t.strip())
            if not text:
                continue
            if typ == "user" and not first_user and not text.startswith("[tool"):
                first_user = re.sub(r'@"?(?:[^"\s]+[/\\])?([^"/\\\s]+)"?', r"@\1", re.sub(r"<[^>]+>", " ", text)).strip()
            lines.append(f"[{'you' if typ == 'user' else 'claude'}] {text}")
    if not lines:
        return None
    project = Path(cwd).name if cwd else path.parent.name
    title = summary or re.sub(r"\s+", " ", first_user)[:100] or path.stem
    sub = "subagents" in path.parts
    return {"source_id": f"{sid}:{path.stem}" if sub else sid, "title": f"[{project}] {title}", "text": "\n\n".join(lines),
            "ts": last_ts or datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(timespec="seconds"),
            "project": project,
            "metadata": {"session_id": sid, "cwd": cwd, "git_branch": branch, "started": first_ts, "ended": last_ts,
                         "turns": len(lines), "subagent": sub}}


# ---------------- sync ----------------
async def sync(svc, name: str = NAME) -> dict:
    s = svc.settings
    cfg = get(s, name)
    why = blocked(s, cfg)
    if why:
        raise ConnectorError(f"{name}: {why}")
    check(s, cfg)
    o, conn = opts(cfg), svc.db.conn
    done = {"connector": name, "sessions": 0, "updated": 0, "unchanged": 0, "empty": 0, "errors": []}
    for path in sorted(projects_dir(cfg).rglob("*.jsonl")):
        if not o["subagents"] and "subagents" in path.parts:
            continue
        try:
            st = path.stat()
            mark = f"{st.st_mtime_ns}:{st.st_size}"
            if watermark(conn, NAME, str(path)) == mark:
                done["unchanged"] += 1
                continue
            doc = parse_session(path, int(o["max_tool_chars"]))
            if doc is None:
                done["empty"] += 1
            else:
                r = svc.knowledge.ingest_text(doc["title"], doc["text"], source=NAME, source_id=doc["source_id"], location=str(path),
                                              ts=doc["ts"], metadata=doc["metadata"], project=doc["project"])
                done["sessions"] += 1
                done["updated"] += r["result"] != "unchanged"
            set_watermark(conn, NAME, str(path), mark)
        except OSError as exc:   # a session Claude Code is deleting right now
            done["errors"].append(f"{path.name}: {exc.strerror or exc}")
    done["got"] = f"{done['sessions']} sessions read · {done['unchanged']} unchanged"
    from ..storage import activity
    activity(conn, "ingest", f"claude-code: {done['got']}, {done['updated']} changed", done)
    return done


# ---------------- retention (kbos doctor) ----------------
def retention(settings_file: Path | None = None) -> tuple[bool, str, str]:
    """(fine, what, fix) for Claude Code's cleanupPeriodDays: it deletes sessions older than that (default 30)."""
    f = settings_file or CLAUDE_HOME / "settings.json"
    fix = f'add "cleanupPeriodDays": 365 to {f} so Claude Code keeps sessions a year (KBOS keeps its copy either way)'
    try:
        days = json.loads(f.read_text(encoding="utf-8")).get("cleanupPeriodDays") if f.exists() else None
    except (OSError, ValueError, AttributeError):
        return False, f"couldn't read {f}", fix
    if days is None:
        return False, "Claude Code deletes sessions after 30 days (cleanupPeriodDays not set)", fix
    if not isinstance(days, int) or days <= 0:
        return False, f"cleanupPeriodDays = {days!r}: 0 can stop sessions being kept at all", fix
    if days < 90:
        return False, f"Claude Code deletes sessions after {days} days", fix
    return True, f"Claude Code keeps sessions {days} days", ""
