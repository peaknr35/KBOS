"""`python -m kbos inbox-save`: the session-end / pre-compact hook (M73 part 4). Save now, process later.

It only saves: the user's own text messages from the session transcript (never the assistant's, never tool output),
redacted with KBOS's secret patterns, as one JSON file in `<data>/inbox/sessions/`. Processing happens later, in
`process.py`. It never calls a model, never blocks the AI tool, and prints nothing: on any error it saves nothing.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tomllib
from datetime import datetime, timezone
from pathlib import Path

MAX_MESSAGES = 60
MAX_CHARS = 2000            # per message
MAX_TOTAL = 40_000
NOISE = re.compile(r"<(system-reminder|command-[\w-]+|local-command-[\w-]+|task-notification|bash-input|bash-stdout|"
                   r"bash-stderr)>.*?</\1>", re.S)


def inbox_dir() -> Path:
    """`[paths] data_dir` from settings.toml (or KBOS_PATHS__DATA_DIR), without loading the settings model."""
    from ..paths import ROOT, settings_file
    env = os.environ.get("KBOS_PATHS__DATA_DIR")
    if env:
        data = Path(env)
    else:
        path = Path(os.environ["KBOS_SETTINGS"]) if os.environ.get("KBOS_SETTINGS") else settings_file()
        cfg = tomllib.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        data = Path(cfg.get("paths", {}).get("data_dir") or "data")
    data = data if data.is_absolute() else ROOT / data
    return data / "inbox" / "sessions"


def _text(message: dict) -> str:
    content = message.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):          # text blocks only: tool results and images are left out
        return "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    return ""


def user_messages(transcript: Path) -> list[str]:
    """The user's own words in a Claude Code transcript (JSON lines), newest last, cleaned and redacted."""
    from ..logging_setup import redact
    out = []
    for line in transcript.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        msg = row.get("message") if isinstance(row, dict) else None
        if row.get("type") != "user" or not isinstance(msg, dict) or msg.get("role") != "user" or row.get("isMeta")                 or row.get("isCompactSummary"):          # a compact summary is the model's recap, not the user's words
            continue
        text = NOISE.sub("", _text(msg)).strip()
        if text:
            out.append(redact(text)[:MAX_CHARS])
    out = out[-MAX_MESSAGES:]
    while out and sum(map(len, out)) > MAX_TOTAL:
        out.pop(0)
    return out


def save(event: dict, folder: Path | None = None) -> Path | None:
    """Write one inbox file for this session event. Returns its path, or None when there was nothing to keep."""
    transcript = Path(str(event.get("transcript_path") or ""))
    if not transcript.is_file():
        return None
    messages = user_messages(transcript)
    if not messages:
        return None
    folder = folder or inbox_dir()
    folder.mkdir(parents=True, exist_ok=True)
    sid = re.sub(r"[^\w-]", "", str(event.get("session_id") or "session"))[:36] or "session"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    path = folder / f"{stamp}-{sid[:12]}.json"
    body = {"session_id": sid, "event": event.get("hook_event_name") or "", "cwd": event.get("cwd") or "",
            "saved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "messages": messages}
    tmp = path.with_suffix(".partial")
    tmp.write_text(json.dumps(body, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)                   # whole or not at all: processing never sees half a file
    return path


def main(argv: list[str] | None = None) -> int:
    try:
        save(json.loads(sys.stdin.read() or "{}"))
    except Exception:  # noqa: BLE001 - a capture hook that fails must never stop the session ending
        pass
    return 0
