"""Receipts (M68): every Claude Code answer gets an ID, and nothing is saved.

`python -m kbos receipt --for-hook` runs as Claude Code's Stop hook. It appends one line to
`[paths] data_dir/receipts/receipts.jsonl`: the ID, the session, the transcript path and its size at that moment, the
model, the folder, and sha1 digests of the question and the answer. No answer text, no database (the project scope is
worked out when you save), never recalled. "Save this context" (`kbos capsule save --from rcpt_…`) is what turns a receipt into a capsule.

Like `session_brief` and `observer/hook.py` it is standard library only and never fails a session: any error prints
nothing. Lines older than 30 days are pruned later (`kbos receipts`, `kbos doctor`, sleep), never in the hook.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

FILE = "receipts.jsonl"
KEEP_DAYS = 30
TAIL_BYTES = 4_000_000          # the hook reads at most this much of the transcript's end
SCAN_LINES = 200                # from_receipt: how far back from the recorded size it looks for the turn
_B32 = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"
_HARNESS = re.compile(r"<(system-reminder|command-[a-z-]+|local-command-[a-z-]+|ide_[a-z_]+)[^>]*>.*?</\1>", re.S)


def folder() -> Path:
    from ..session_brief import _settings
    db, _ = _settings()
    return db.parent / "receipts"


def normalize(text: str) -> str:
    """The same text whether the turn was streamed or flushed in one piece."""
    return "\n".join(line.rstrip() for line in (text or "").replace("\r\n", "\n").split("\n")).strip()


def digest(text: str) -> str:
    return hashlib.sha1(normalize(text).encode("utf-8")).hexdigest()


def _prompt_text(content) -> str | None:
    """A real question you typed (not a tool result or a harness note), else None."""
    if isinstance(content, str):
        text = content
    elif isinstance(content, list):
        if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
            return None
        text = "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    else:
        return None
    text = _HARNESS.sub("", text).strip()
    return text or None


def turns(lines: list[str]) -> list[dict]:
    """Complete transcript lines → [{prompt, answer, model}]: only the visible text; thinking and tool blocks are dropped."""
    out: list[dict] = []
    for raw in lines:
        try:
            d = json.loads(raw)
        except (json.JSONDecodeError, ValueError):
            continue                                   # a partial line (still being written) or junk
        if not isinstance(d, dict) or d.get("isMeta") or d.get("isSidechain"):
            continue
        content = (d.get("message") or {}).get("content")
        if d.get("type") == "user":
            p = _prompt_text(content)
            if p is not None:
                out.append({"prompt": p, "answer": [], "model": ""})
        elif d.get("type") == "assistant" and out:
            blocks = [content] if isinstance(content, str) else (content or [])
            for b in blocks:
                t = b if isinstance(b, str) else (b.get("text", "") if isinstance(b, dict) and b.get("type") == "text" else "")
                if t and t.strip():
                    out[-1]["answer"].append(t)
            out[-1]["model"] = (d.get("message") or {}).get("model") or out[-1]["model"]
    return [{**t, "answer": "\n\n".join(t["answer"])} for t in out]


def _tail(path: Path, size: int | None = None, limit: int = TAIL_BYTES) -> list[str]:
    """Lines from the end of the file (up to `size` bytes in), the first possibly-cut line dropped. A last line still
    being written doesn't parse, and turns() skips it."""
    with path.open("rb") as fh:
        end = size if size is not None else fh.seek(0, 2)
        start = max(0, end - limit)
        fh.seek(start)
        data = fh.read(end - start)
    lines = data.decode("utf-8", errors="replace").split("\n")
    if start > 0:
        lines = lines[1:]
    return [x for x in lines if x.strip()]


def new_id() -> str:
    return "rcpt_" + "".join(secrets.choice(_B32) for _ in range(6))


def record(event: dict, out: Path | None = None) -> dict | None:
    """The hook's work: one receipt line for the answer that just finished, or None when there is no answer."""
    path = Path(str(event.get("transcript_path") or ""))
    if not path.is_file():
        return None
    size = path.stat().st_size
    found = turns(_tail(path, size))
    if not found:
        return None
    last = found[-1]
    answer = last["answer"] or str(event.get("last_assistant_message") or "")   # the transcript first: from_receipt reads it too
    if not answer.strip():
        return None
    r = {"id": new_id(), "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
         "session_id": str(event.get("session_id") or ""), "transcript_path": str(path), "size": size,
         "cwd": str(event.get("cwd") or ""), "model": last["model"],
         "prompt_sha1": digest(last["prompt"]), "answer_sha1": digest(answer), "answer_chars": len(normalize(answer))}
    out = out or folder()
    out.mkdir(parents=True, exist_ok=True)
    with (out / FILE).open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(r) + "\n")
    return r


def all_receipts(out: Path | None = None) -> list[dict]:
    p = (out or folder()) / FILE
    if not p.is_file():
        return []
    got = []
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            got.append(json.loads(line))
        except (json.JSONDecodeError, ValueError):
            continue
    return got


def last(n: int = 1, out: Path | None = None) -> list[dict]:
    """The newest receipts, reading only the end of the file (instant however long it gets)."""
    p = (out or folder()) / FILE
    if not p.is_file():
        return []
    got = []
    for line in reversed(_tail(p, limit=64_000 * max(1, n))):
        try:
            got.append(json.loads(line))
        except (json.JSONDecodeError, ValueError):
            continue
        if len(got) >= n:
            break
    return got


def find(rid: str, out: Path | None = None) -> dict | None:
    return next((r for r in reversed(all_receipts(out)) if r.get("id") == rid), None)


def read_turn(r: dict) -> dict:
    """The question and answer a receipt points at: {prompt, answer, model, matched}, matched by the answer's digest
    near the recorded size, else by the question's digest (the answer may still have been flushing at Stop), else
    the whole file. With no match: {"error": …} and nothing is saved."""
    path = Path(r.get("transcript_path", ""))
    if not path.is_file():
        return {"error": f"the session file is gone ({path.name or 'no path'})"}
    size = path.stat().st_size
    windows = [_tail(path, min(int(r.get("size") or size), size))[-SCAN_LINES:], _tail(path, size, limit=size or 1)]
    for lines in windows:
        found = turns(lines)
        for key, field in (("answer_sha1", "answer"), ("prompt_sha1", "prompt")):
            for t in reversed(found):
                if r.get(key) and digest(t[field]) == r[key]:
                    return {**t, "model": t["model"] or r.get("model", ""), "matched": field}
    return {"error": f"{r.get('id')}: that answer isn't in the session file any more (edited or compacted); nothing saved"}


def prune(days: int = KEEP_DAYS, out: Path | None = None) -> int:
    """Drop receipts older than `days`. Runs from `kbos receipts`, `kbos doctor` and sleep, never in the hook."""
    p = (out or folder()) / FILE
    if not p.is_file():
        return 0
    cut = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    kept = []
    for line in lines:
        try:
            if json.loads(line).get("at", "") >= cut:
                kept.append(line)
        except (json.JSONDecodeError, ValueError):
            continue
    if len(kept) != len(lines):
        tmp = p.with_suffix(".tmp")
        tmp.write_text("".join(x + "\n" for x in kept), encoding="utf-8")
        os.replace(tmp, p)
    return len(lines) - len(kept)


def forget(rid: str, out: Path | None = None) -> bool:
    """Remove one receipt line (a purge of the capsule made from it)."""
    p = (out or folder()) / FILE
    if not p.is_file():
        return False
    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    kept = [x for x in lines if f'"id": "{rid}"' not in x]
    if len(kept) == len(lines):
        return False
    tmp = p.with_suffix(".tmp")
    tmp.write_text("".join(x + "\n" for x in kept), encoding="utf-8")
    os.replace(tmp, p)
    return True


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="kbos receipt")
    ap.add_argument("--for-hook", action="store_true")
    a = ap.parse_args(argv)
    t0 = time.perf_counter()
    try:
        if os.environ.get("KBOS_WORKER") == "1" or os.environ.get("KBOS_RECEIPTS") == "0":
            return 0                                  # a KBOS worker session, or switched off
        from ..session_brief import _settings
        db, _ = _settings()
        if not db.parent.is_dir():
            return 0                                  # no KBOS here: the session goes on as normal
        event = json.loads(sys.stdin.read() or "{}") if a.for_hook else {}
        r = record(event, db.parent / "receipts")
    except Exception:  # noqa: BLE001 - a hook never breaks a session
        if a.for_hook:
            return 0
        raise
    if r and a.for_hook:
        ms = (time.perf_counter() - t0) * 1000
        print(json.dumps({"systemMessage": f"receipt {r['id']} · say \"save this context\" to keep it"
                          + (f" ({ms:.0f} ms)" if os.environ.get("KBOS_RECEIPT_TIMING") else "")}))
    return 0
