"""`kbos bench` (M39): where a request's time actually goes, so "should this part be Rust?" has an answer in numbers.

Times, on your own KBOS and read only: KBOS's Python steps on a sample document, full-text search over your
database (cold and warm), vector search when embeddings exist, random reads from the drive holding the database
(what SQLite waits on), and optionally one cheap model call. One verdict line per part. Compiled code (Rust, C) is
only worth it where Python itself is a large share of the time; the rest is already compiled (SQLite FTS5, numpy,
pydantic-core, tiktoken). Results are kept in data/bench/ so a later run can compare.
"""

from __future__ import annotations

import asyncio
import json
import os
import random
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

QUERIES = ("what did I decide about the project database", "meeting notes from last week", "pricing for clients")
PYTHON_SHARE_FOR_RUST = 0.30
SLOW_READ_MS = 5.0
RANDOM_READS = 48


def _ms(fn, n: int = 1) -> float:
    t = time.perf_counter()
    for _ in range(n):
        fn()
    return (time.perf_counter() - t) / n * 1000


def python_steps() -> dict:
    from ..knowledge.chunking import clean_markdown, split_markdown
    from ..knowledge.search import key_terms
    from ..paths import ROOT
    from ..tokens import count, estimate, exact
    sample = (ROOT / "docs" / "concepts" / "context-lab.md")
    doc = (sample.read_text(encoding="utf-8") if sample.exists() else "KBOS " * 4000) * 10
    qs = [QUERIES[0]] * 1000
    obj = [{"id": i, "text": doc[:2000]} for i in range(250)]
    return {
        "doc_kb": len(doc) // 1024,
        "clean_split_ms": round(_ms(lambda: split_markdown(clean_markdown(doc)[0], 1800), 5), 2),
        "key_terms_1000_ms": round(_ms(lambda: [key_terms(q) for q in qs], 3), 2),
        "tokens_exact": exact(),
        "tokens_doc_ms": round(_ms(lambda: count(doc), 3), 2),
        "tokens_estimate_doc_ms": round(_ms(lambda: estimate(doc), 3), 3),
        "json_500kb_ms": round(_ms(lambda: json.dumps(obj), 5), 2),
    }


def search_times(svc) -> dict:
    out = {}
    for q in QUERIES:
        cold = _ms(lambda q=q: svc.knowledge.search(q, limit=8))
        warm = _ms(lambda q=q: svc.knowledge.search(q, limit=8))
        out[q] = {"cold_ms": round(cold, 1), "warm_ms": round(warm, 1)}
    return out


def vector_time(svc) -> float | None:
    e = getattr(svc, "embedder", None)
    if not e or not getattr(e, "available", False):
        return None
    from ..providers.embeddings import nearest
    return round(_ms(lambda: nearest(svc.db.conn, e, QUERIES[0], k=40)), 1)


def disk(db_path: Path) -> dict:
    """Random 4 KB reads spread over the database file (what a cold SQLite search does), and the drive's kind."""
    info: dict = {"db_gb": round(db_path.stat().st_size / 1e9, 2) if db_path.exists() else 0}
    if db_path.exists() and db_path.stat().st_size > 1 << 20:
        size, rng, times = db_path.stat().st_size, random.Random(7), []
        with open(db_path, "rb", buffering=0) as f:
            for _ in range(RANDOM_READS):
                f.seek(rng.randrange(0, size - 4096))
                t = time.perf_counter()
                f.read(4096)
                times.append((time.perf_counter() - t) * 1000)
        times.sort()
        info.update(random_read_avg_ms=round(sum(times) / len(times), 2), random_read_p90_ms=round(times[int(len(times) * 0.9)], 2))
    info["drive"] = drive_kind(db_path)
    return info


def drive_kind(path: Path) -> str:
    try:
        if sys.platform == "win32":
            letter = path.resolve().drive.rstrip(":")
            ps = (f"$d = Get-Partition -DriveLetter {letter} | Get-Disk; $p = Get-PhysicalDisk | Where-Object "
                  "{ $_.DeviceId -eq $d.Number }; \"$($d.BusType) $($p.MediaType) $($d.FriendlyName)\"")
            r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=20)
            return " ".join(r.stdout.split()) or "unknown"
        if sys.platform.startswith("linux"):
            dev = os.stat(path).st_dev
            for b in Path("/sys/block").iterdir():
                rot = b / "queue" / "rotational"
                if rot.exists() and (b / "dev").read_text().strip() == f"{os.major(dev)}:{os.minor(dev) & ~15}":
                    return "HDD" if rot.read_text().strip() == "1" else "SSD"
    except Exception:  # noqa: BLE001 - the drive's kind is a hint, never required
        pass
    return "unknown"


async def model_time(svc, provider: str | None) -> dict:
    from ..providers.base import ChatRequest
    try:
        llm = svc.provider(provider or svc.settings.models.cheap)
        t = time.perf_counter()
        c = await llm.complete(ChatRequest(messages=[{"role": "user", "content": "Reply with the word ok."}], max_tokens=5))
        return {"provider": llm.name, "ms": round((time.perf_counter() - t) * 1000), "cost_usd": c.cost_usd}
    except Exception as exc:  # noqa: BLE001 - an unreachable model is a finding, not a crash
        return {"provider": provider or svc.settings.models.cheap, "error": str(exc)[:200]}


def verdicts(r: dict) -> list[str]:
    out = []
    py = r["python"]
    py_ms = py["clean_split_ms"] + py["key_terms_1000_ms"] / 1000 + py["tokens_doc_ms"]
    search_ms = max((v["cold_ms"] for v in r["search"].values()), default=0.0)
    model_ms = (r.get("model") or {}).get("ms") or 0
    total = py_ms + search_ms + model_ms
    share = py_ms / total if total else 0
    out.append(f"Python steps per request ≈ {py_ms:.1f} ms ({share:.0%} of a request): "
               + ("worth moving to compiled code (Rust)." if share >= PYTHON_SHARE_FOR_RUST
                  else "not the bottleneck; a Rust rewrite wouldn't make KBOS noticeably faster."))
    if not py["tokens_exact"]:
        out.append("Token counts are the ÷4 estimate: `kbos tokens fetch` once for real counts (tiktoken, compiled Rust).")
    d = r["disk"]
    if d.get("random_read_avg_ms") is not None:
        slow = d["random_read_avg_ms"] >= SLOW_READ_MS or "USB" in d["drive"].upper() or "HDD" in d["drive"].upper()
        out.append(f"Database drive ({d['drive']}): {d['random_read_avg_ms']} ms per random read on a {d['db_gb']} GB "
                   "database — " + ("this is what slow searches wait on. Move data/ to an SSD (internal or NVMe) for the "
                                    "biggest speed-up." if slow else "fast enough."))
    out.append(f"Slowest cold search {search_ms / 1000:.1f} s; the search itself runs in SQLite (compiled C).")
    if (r.get("vector_ms") or 0) >= 0.1:            # 0.0 = no stored vectors to search, nothing to report
        out.append(f"Vector search {r['vector_ms']} ms (numpy, compiled).")
    if model_ms:
        out.append(f"One model call {model_ms} ms: usually the largest share of an answer, and outside KBOS's code.")
    elif (r.get("model") or {}).get("error"):
        out.append(f"Model call failed: {r['model']['error']}")
    return out


def run_bench(svc, model: bool = False, provider: str | None = None) -> dict:
    r = {"at": datetime.now().isoformat(timespec="seconds"), "python": python_steps(), "search": search_times(svc),
         "vector_ms": vector_time(svc), "disk": disk(Path(svc.settings.db_path))}
    if model:
        r["model"] = asyncio.run(model_time(svc, provider))
    r["verdicts"] = verdicts(r)
    d = Path(svc.settings.data_dir) / "bench"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{r['at'].replace(':', '')}.json").write_text(json.dumps(r, indent=2), encoding="utf-8")
    return r


def previous(svc) -> dict | None:
    d = Path(svc.settings.data_dir) / "bench"
    files = sorted(d.glob("*.json")) if d.is_dir() else []
    return json.loads(files[-2].read_text(encoding="utf-8")) if len(files) >= 2 else None
