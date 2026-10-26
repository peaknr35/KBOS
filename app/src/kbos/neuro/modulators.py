"""Neuromodulators: four honest gauges of how KBOS is doing, computed only from real state (never animated for show).

  DA  dopamine        reward & learning   wins (tasks/runs done, lessons) vs setbacks (failures) in the last 2 h
  ACh acetylcholine   attention & focus   how concentrated the last 10 min of activity is on one run
  NE  norepinephrine  arousal & load      running tasks + waiting questions + errors in the last 10 min
  5HT serotonin       calm & wellbeing    high when nothing waits on you, nothing failed, few threads open
"""

from __future__ import annotations

import math
from collections import Counter
from datetime import datetime, timedelta, timezone


def _ago(**kw) -> str:
    return (datetime.now(timezone.utc) - timedelta(**kw)).isoformat(timespec="seconds")


def _clamp(x: float, lo: float = 0.02, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def modulators(conn) -> dict:
    one = lambda q, *p: conn.execute(q, p).fetchone()[0] or 0  # noqa: E731
    two_h, ten_m, day = _ago(hours=2), _ago(minutes=10), _ago(days=1)
    wins = (one("SELECT COUNT(*) FROM tasks WHERE status='done' AND created_at >= ?", two_h)
            + 2 * one("SELECT COUNT(*) FROM runs WHERE status='done' AND updated_at >= ?", two_h)
            + one("SELECT COUNT(*) FROM memory_sources WHERE source_type='lesson' AND created_at >= ?", day))
    losses = (one("SELECT COUNT(*) FROM tasks WHERE status='failed' AND created_at >= ?", two_h)
              + 2 * one("SELECT COUNT(*) FROM runs WHERE status='failed' AND updated_at >= ?", two_h))
    running = one("SELECT COUNT(*) FROM tasks WHERE status='running'")
    questions = one("SELECT COUNT(*) FROM runs WHERE status IN ('awaiting_input','blocked')")
    errors = one("SELECT COUNT(*) FROM events WHERE type='error' AND created_at >= ?", ten_m)
    failed_open = one("SELECT COUNT(*) FROM runs WHERE status='failed' AND updated_at >= ?", _ago(days=7))
    threads = one("SELECT COUNT(*) FROM memories WHERE kind='thread' AND status='active'")
    recent = [r[0] for r in conn.execute("SELECT run_id FROM events WHERE created_at >= ? AND run_id != '_system'", (ten_m,))]
    focus = Counter(recent).most_common(1)[0][1] / len(recent) if recent else 0.0

    da = _clamp(0.35 + 0.12 * wins - 0.15 * losses)
    ach = _clamp(0.15 + 0.85 * focus * (1 - math.exp(-len(recent) / 15)))
    ne = _clamp(1 - math.exp(-(0.35 * running + 0.9 * questions + 0.5 * errors)), 0.05)
    sht = _clamp(0.85 - 0.12 * questions - 0.25 * min(failed_open, 2) - 0.03 * min(threads, 10) - 0.25 * ne, 0.05)
    return {
        "da": {"level": round(da, 3), "name": "Dopamine", "means": "reward & learning",
               "why": f"{wins} win(s), {losses} setback(s) in the last 2 h"},
        "ach": {"level": round(ach, 3), "name": "Acetylcholine", "means": "attention & focus",
                "why": f"{len(recent)} run events in 10 min, {round(focus * 100)}% on one run" if recent else "no run in focus"},
        "ne": {"level": round(ne, 3), "name": "Norepinephrine", "means": "arousal & load",
               "why": f"{running} running, {questions} waiting on you, {errors} error(s) in 10 min"},
        "sht": {"level": round(sht, 3), "name": "Serotonin", "means": "calm & wellbeing",
                "why": f"{threads} open thread(s), {failed_open} failed run(s) this week, {questions} waiting"},
    }
