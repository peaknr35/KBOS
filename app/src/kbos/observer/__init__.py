"""The session observer (M67): memory that watches the whole session, not just its first prompt.

Two halves that never share a process:
- `hook.py` runs on every prompt (Claude Code's UserPromptSubmit). It reads one small JSON file and prints a short offer,
  or nothing. No model, no embedding, no database query: standard library only.
- `daemon.py` runs inside `kbos up`. It reads new turns, notices a change of topic (drift) or a loop (stall), finds
  candidates (at least one from outside the session's project) and writes that small file.

It starts log-only: the hook records what it would have said in `soak.jsonl` and prints nothing until
`kbos observer speak`, which needs 50 labelled offers and 70% of them useful. The files below live in
`[paths] data_dir/observer/`; `KILL` there turns everything off."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

KILL, SPEAK = "KILL", "SPEAK"
SOAK, LABELS = "soak.jsonl", "labels.jsonl"
SOAK_MAX_BYTES = 2_000_000
MIN_LABELS, MIN_USEFUL = 50, 0.70


def safe_id(session_id: str) -> str:
    return "".join(ch for ch in str(session_id) if ch.isalnum() or ch in "-_")[:80] or "unknown"


def read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def write_json(path: Path, data: dict) -> None:
    """Atomic: the hook never reads half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    os.replace(tmp, path)


def log(folder: Path, entry: dict) -> None:
    """Append one line to soak.jsonl (rotated past 2 MB). Never inside the knowledge store."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / SOAK
    try:
        if path.is_file() and path.stat().st_size > SOAK_MAX_BYTES:
            os.replace(path, folder / "soak.1.jsonl")
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"t": round(time.time(), 3), **entry}) + "\n")
    except OSError:
        pass


def entries(folder: Path, name: str = SOAK) -> list[dict]:
    out = []
    for p in (folder / "soak.1.jsonl", folder / name) if name == SOAK else (folder / name,):
        try:
            for line in p.read_text(encoding="utf-8").splitlines():
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue
        except OSError:
            continue
    return out


def status(folder: Path) -> dict:
    """What `kbos observer status` shows: is it alive, what would it have said, how useful were those offers."""
    soak = entries(folder)
    labels = {e["id"]: e["useful"] for e in entries(folder, LABELS) if "id" in e}
    canaries = [e for e in soak if e.get("type") == "canary"]
    fired = [e for e in soak if e.get("type") == "would_fire"]
    shown = [e for e in soak if e.get("type") == "shown"]
    useful = sum(1 for v in labels.values() if v)
    return {"killed": (folder / KILL).exists(), "speaking": (folder / SPEAK).exists(),
            "canary_age_s": round(time.time() - canaries[-1]["t"]) if canaries else None,
            "prepared": sum(1 for e in soak if e.get("type") == "offer_ready"), "would_fire": len(fired), "shown": len(shown),
            "labelled": len(labels), "useful": useful, "useful_rate": round(useful / len(labels), 2) if labels else None,
            "unlabelled": [e for e in fired + shown if e.get("id") not in labels]}


def label(folder: Path, offer_id: str, useful: bool) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / LABELS).open("a", encoding="utf-8") as f:
        f.write(json.dumps({"id": offer_id, "useful": bool(useful), "t": round(time.time(), 3)}) + "\n")


def speak(folder: Path) -> tuple[bool, str]:
    """Turn printing on, only when the soak earned it: 50+ labelled offers, 70%+ useful."""
    st = status(folder)
    if st["labelled"] < MIN_LABELS:
        return False, f"only {st['labelled']} labelled offers; label at least {MIN_LABELS} first (kbos observer label)"
    if (st["useful_rate"] or 0) < MIN_USEFUL:
        return False, f"{st['useful_rate']:.0%} useful; it needs {MIN_USEFUL:.0%} before it may speak"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / SPEAK).write_text("speaking\n", encoding="utf-8")
    return True, f"speaking: {st['useful']}/{st['labelled']} offers were useful"
