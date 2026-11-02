"""`python -m kbos observe --for-hook`: Claude Code's UserPromptSubmit hook (M67). Standard library only, and it never
fails the prompt: on any error it prints nothing.

Per prompt: note the session and turn for the background loop, then read that session's prepared offer (if any) and run
the gates: fresh enough (turns and seconds), confident enough, under the per-session cap, far enough from the last one,
short enough. In log-only mode (no SPEAK file) a passing offer is recorded as `would_fire` and nothing is printed."""

from __future__ import annotations

import json
import os
import sys
import time
import tomllib
from pathlib import Path

from . import KILL, SPEAK, log, read_json, safe_id, write_json

DEFAULTS = {"on": False, "floor": 0.45, "max_offers": 5, "min_gap": 4, "ttl_turns": 2, "ttl_s": 600, "max_tokens": 120}


def config() -> tuple[Path, dict]:
    """data_dir/observer and the [observer] settings, read like session_brief does: no settings model, no CLI."""
    from ..session_brief import _settings
    from ..paths import settings_file
    db, _ = _settings()
    path = Path(os.environ["KBOS_SETTINGS"]) if os.environ.get("KBOS_SETTINGS") else settings_file()
    data = tomllib.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    cfg = {**DEFAULTS, **data.get("observer", {})}
    if os.environ.get("KBOS_OBSERVER__ON"):
        cfg["on"] = os.environ["KBOS_OBSERVER__ON"].lower() in ("1", "true", "yes", "on")
    return db.parent / "observer", cfg


def render(cache: dict, max_tokens: int) -> str:
    """At most four offer lines under one header, cut to fit max_tokens (about four characters a token)."""
    lines = [f"[BRAIN - {cache.get('trigger', 'offer')}: {cache.get('why', '')}]".replace(": ]", "]")]
    for o in cache.get("offers", [])[:4]:
        lines.append(f"{o.get('type', 'Offer'):<12}id:{o.get('id', '?')}  why: {o.get('reason', '')}")
    out, used = [], 0
    for line in lines:
        if used + len(line) > max_tokens * 4:
            break
        out.append(line)
        used += len(line) + 1
    return "\n".join(out) if len(out) > 1 else ""


def decide(folder: Path, cfg: dict, event: dict, env: dict | None = None, now: float | None = None) -> str:
    """The whole hook, testable: returns what to print ('' = silence)."""
    env = os.environ if env is None else env
    now = time.time() if now is None else now
    if not cfg.get("on") or (folder / KILL).exists() or env.get("KBOS_WORKER") == "1":
        return ""                                   # off, killed, or a KBOS worker session: never injected
    sid = safe_id(event.get("session_id", ""))
    active_path = folder / "active" / f"{sid}.json"
    active = read_json(active_path)
    turn = int(active.get("turn", 0)) + 1
    active.update(session_id=sid, turn=turn, updated=now, cwd=str(event.get("cwd") or active.get("cwd") or ""),
                  transcript_path=str(event.get("transcript_path") or active.get("transcript_path") or ""),
                  last_prompt=str(event.get("prompt") or "")[:2000])
    cache_path = folder / "offer_cache" / f"{sid}.json"
    cache = read_json(cache_path)
    text = ""
    if cache.get("offers"):
        fresh = turn - int(cache.get("made_turn", 0)) <= int(cfg["ttl_turns"]) and now - float(cache.get("made_at", 0)) <= float(cfg["ttl_s"])
        sure = float(cache.get("confidence", 0)) >= float(cfg["floor"])
        room = int(active.get("shown", 0)) < int(cfg["max_offers"])
        apart = turn - int(active.get("last_shown_turn", -999)) >= int(cfg["min_gap"])
        block = render(cache, int(cfg["max_tokens"]))
        if fresh and sure and room and apart and block:
            speaking = (folder / SPEAK).exists()
            log(folder, {"type": "shown" if speaking else "would_fire", "id": cache.get("id"), "session": sid, "turn": turn,
                         "trigger": cache.get("trigger"), "offers": cache.get("offers", [])[:4], "prompt": active["last_prompt"][:300]})
            active.update(shown=int(active.get("shown", 0)) + 1, last_shown_turn=turn)
            text = block if speaking else ""
        try:
            cache_path.unlink()                     # one decision per prepared offer: shown, logged or dropped
        except OSError:
            pass
    write_json(active_path, active)
    return text


def main(argv: list[str] | None = None) -> int:
    try:
        folder, cfg = config()
        if not cfg.get("on"):
            return 0
        raw = sys.stdin.read() if not sys.stdin.isatty() else "{}"
        text = decide(folder, cfg, json.loads(raw or "{}"))
        if text:
            print(f'<evidence source="kbos-observer">\n{text}\n</evidence>')
    except Exception:  # noqa: BLE001 - an optional memory aid must never wedge the prompt it was meant to help
        return 0
    return 0
