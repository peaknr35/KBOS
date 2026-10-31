"""`kbos voice compare` (M48): measure a voice engine on your own recordings, not a leaderboard.

Put audio files in a folder with a same-name .txt holding what you actually said (and optionally a .op file with the
operation you meant: talk, new, refine, cancel, status, feedback, stop). For each recording it reports the word error
rate, how long hearing took, and whether the ledger picked your operation, for the local engine and (when your
privacy level, key and budget allow it) Gemini Live (`live.py`), so you can decide which to talk to. `--engine all`
runs every engine; one that may not run says why instead of a score.
"""

from __future__ import annotations

import re
import time
from pathlib import Path

AUDIO = (".wav", ".ogg", ".webm", ".mp3", ".m4a", ".flac")


def _words(t: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", (t or "").lower())


def wer(expected: str, heard: str) -> float:
    """Word error rate: word-level edit distance / words expected."""
    a, b = _words(expected), _words(heard)
    if not a:
        return 0.0 if not b else 1.0
    prev = list(range(len(b) + 1))
    for i, wa in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        for j, wb in enumerate(b, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (wa != wb))
        prev = cur
    return round(prev[-1] / len(a), 3)


def engines(svc) -> dict:
    from . import live
    from .speech import transcribe
    return {"local": lambda audio, suffix: transcribe(svc, audio, suffix),
            "gemini_live": lambda audio, suffix: live.hear(svc, audio, suffix)}


def refused(svc, engine: str) -> str | None:
    """Why an engine may not be measured now (the cloud one needs privacy, key and budget), or None."""
    if engine == "gemini_live":
        from .live import refuse
        return refuse(svc, compare=True)
    return None


def compare_all(svc, folder: str) -> list[dict]:
    """Every engine on the same recordings; one that may not run comes back as {engine, refused}."""
    from .speech import available
    out = []
    for name in engines(svc):
        local_missing = name == "local" and not available()["stt"]
        why = refused(svc, name) or ('local hearing is not installed: pip install "kbos[voice]"' if local_missing else None)
        out.append({"engine": name, "refused": why} if why else compare(svc, folder, name))
    return out


def compare(svc, folder: str, engine: str = "local") -> dict:
    from .ledger import rules
    hear = engines(svc).get(engine)
    if hear is None:
        raise ValueError(f"no engine {engine!r} (have: {', '.join(engines(svc))})")
    why = refused(svc, engine)
    if why:
        raise ValueError(f"{engine} can't run: {why}")
    files = sorted(p for p in Path(folder).iterdir() if p.suffix.lower() in AUDIO)
    rows = []
    for f in files:
        expected = f.with_suffix(".txt").read_text(encoding="utf-8").strip() if f.with_suffix(".txt").exists() else ""
        want_op = f.with_suffix(".op").read_text(encoding="utf-8").strip() if f.with_suffix(".op").exists() else ""
        t0 = time.perf_counter()
        heard = hear(f.read_bytes(), f.suffix)
        ms = int((time.perf_counter() - t0) * 1000)
        op = rules(heard, [{"id": "vtk_test", "version": 1, "objective": "a task in flight"}]).op
        rows.append({"file": f.name, "heard": heard, "wer": wer(expected, heard) if expected else None, "ms": ms,
                     "op": op, "op_ok": (op == want_op) if want_op else None})
    scored = [r["wer"] for r in rows if r["wer"] is not None]
    ops = [r["op_ok"] for r in rows if r["op_ok"] is not None]
    return {"engine": engine, "rows": rows, "wer": round(sum(scored) / len(scored), 3) if scored else None,
            "ms": int(sum(r["ms"] for r in rows) / len(rows)) if rows else None,
            "op_accuracy": round(sum(ops) / len(ops), 3) if ops else None}
