"""Still true? (M60): facts nobody has confirmed for a long time are asked about, never hidden or decayed.

`memories.confirmed_at` is set when you state, repeat, approve, resolve or confirm a memory. A fact, preference or
commitment whose last confirmation (or, if it never had one, its creation) is older than `[memory] confirm_after_days`
comes back as "Still true?". You answer with `Memory.confirm` (still true) or `Memory.correct` (it changed). Pinned
memories are never asked about; 0 days turns the question off.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from ...storage import rows

KINDS = ("fact", "preference", "commitment")


def cutoff(days: int, today: datetime | None = None) -> str:
    t = today or datetime.now(timezone.utc)
    return (t - timedelta(days=days)).isoformat(timespec="seconds")


def due(conn, days: int, limit: int = 50) -> list[dict]:
    """Active facts, preferences and commitments last confirmed more than `days` ago, oldest first."""
    if days <= 0:
        return []
    try:
        return rows(conn.execute(
            f"SELECT *, COALESCE(confirmed_at, created_at) AS last_confirmed FROM memories WHERE status='active' AND pinned=0 "
            f"AND kind IN ({','.join('?' * len(KINDS))}) AND COALESCE(confirmed_at, created_at) < ? "
            "ORDER BY COALESCE(confirmed_at, created_at) LIMIT ?", (*KINDS, cutoff(days), limit)).fetchall())
    except Exception:  # noqa: BLE001 - a database from before migration 0038
        return []


def unconfirmed_ids(conn, ids: list[str], days: int) -> dict[str, str]:
    """For recall: which of these memories are due, with the date they were last confirmed."""
    if days <= 0 or not ids:
        return {}
    try:
        got = conn.execute(
            f"SELECT id, COALESCE(confirmed_at, created_at) FROM memories WHERE id IN ({','.join('?' * len(ids))}) AND pinned=0 "
            f"AND kind IN ({','.join('?' * len(KINDS))}) AND COALESCE(confirmed_at, created_at) < ?",
            (*ids, *KINDS, cutoff(days))).fetchall()
    except Exception:  # noqa: BLE001 - before migration 0038
        return {}
    return {r[0]: r[1][:10] for r in got}


def line(n: int) -> str:
    return f"{n} fact(s) not confirmed in a long time: still true? (kbos memory confirm)" if n else ""
