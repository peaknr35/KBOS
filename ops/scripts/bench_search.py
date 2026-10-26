"""Search speed on a real library: time KBOS's search for realistic questions, and check results match the plain join.

    python ops/scripts/bench_search.py data/kbos.sqlite              # read-only; safe while KBOS runs
    python ops/scripts/bench_search.py <db> --plain                  # also time the pre-0010 plain join (slow on cold disks)

The search map a big library needs is built first and timed apart, as the server builds it at start. Each question is new to the run, so its pages start cold unless the OS cached them earlier. Prints per-question
seconds for the three searches one answer makes (main, reference, wiki) and fails (exit 1) if any answer's searches
take longer than --budget seconds (default 2).
"""

from __future__ import annotations

import argparse
import importlib
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app" / "src"))
S = importlib.import_module("kbos.knowledge.search")

QUESTIONS = [
    "What is KBOS and how does it decide what to remember?",
    "Which database did we choose for the ledger project?",
    "Summarise my notes on machine learning model evaluation",
    "What did the client say about the booking page design?",
    "How do I deploy the dashboard with docker compose?",
    "What are the open tasks for the kitchen website launch?",
    "Explain the data analyst interview questions about SQL joins",
    "What is the budget and timeline for project phoenix?",
]


def plain(conn, match, limit, collection):
    sql = S.RANKED_SQL.format(src="AND d.collection = ?", ci="", di="").replace("CROSS JOIN", "JOIN")
    return [r[0] for r in conn.execute(sql, [match, collection, limit])]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("db")
    ap.add_argument("--budget", type=float, default=2.0)
    ap.add_argument("--plain", action="store_true")
    a = ap.parse_args()
    conn = sqlite3.connect(f"file:{Path(a.db).as_posix()}?mode=ro", uri=True, timeout=60)
    n = conn.execute("SELECT max(rowid) FROM chunks").fetchone()[0]
    has = conn.execute("SELECT 1 FROM sqlite_master WHERE name='idx_chunks_search'").fetchone()
    print(f"{n:,} passages · covering indexes {'present' if has else 'MISSING (plain joins)'}")
    t = time.perf_counter()
    S.warm(a.db)                                         # what the server does at start; not part of any answer
    print(f"warm-up (search map, once per process): {time.perf_counter() - t:.1f}s")
    worst, mismatches = 0.0, 0
    for q in QUESTIONS:
        t = time.perf_counter()
        for coll in ("main", "reference", "wiki"):
            S.search(conn, q, limit=6, collection=coll)
        dt = time.perf_counter() - t
        worst = max(worst, dt)
        terms = S.key_terms(q)
        fast = S._ranked(conn, S._fts_query(terms, "OR"), 24, None, "main")
        line = f"  {dt:6.2f}s  {q[:60]}"
        if a.plain:
            t = time.perf_counter()
            ref = plain(conn, S._fts_query(terms, "OR"), 24, "main")
            line += f"   (plain join {time.perf_counter() - t:6.2f}s, same results: {ref == fast})"
            mismatches += ref != fast
        print(line, flush=True)
    ok = worst <= a.budget and not mismatches
    print(f"worst answer: {worst:.2f}s (budget {a.budget}s) · {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
