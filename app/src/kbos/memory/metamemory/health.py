"""Trust health (M60): how far you can trust what memory holds right now. Read-only counts, nothing is changed.

    kbos memory health      the report, with the command that fixes each line

Each line is something that weakens trust: a kept memory with no source, low-trust memories in use, conflicts nobody
resolved, proposals waiting for you, facts not confirmed in a long time, and how much changed lately (so you can check
it). Run it on your own memory to see how the trust system holds up on real use.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from . import confirm

CHECKS = (
    ("active", "memories in use", "SELECT COUNT(*) FROM memories WHERE status='active'", ""),
    ("no_source", "in use with no source", "SELECT COUNT(*) FROM memories m WHERE status='active' AND NOT EXISTS "
     "(SELECT 1 FROM memory_sources s WHERE s.memory_id=m.id AND s.source_type NOT IN ('conflicts_with','memory'))",
     "kbos memory why <id>, then correct or forget it"),
    ("low_trust", "in use with low trust (an agent or someone else wrote it)",
     "SELECT COUNT(*) FROM memories WHERE status='active' AND trust='low'", "kbos trust <id> if it is right, or kbos forget <id>"),
    ("conflicts", "conflicts not resolved", "SELECT COUNT(*) FROM memories WHERE status='conflict'", "kbos memory review"),
    ("waiting", "proposals waiting for you", "SELECT COUNT(*) FROM memories WHERE status='proposed'", "kbos memory review"),
)


def report(conn, confirm_after_days: int) -> dict:
    out: dict = {}
    for key, _label, sql, _fix in CHECKS:
        try:
            out[key] = conn.execute(sql).fetchone()[0] or 0
        except Exception:  # noqa: BLE001 - an older database
            out[key] = 0
    out["unconfirmed"] = len(confirm.due(conn, confirm_after_days, limit=100000))
    month = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat(timespec="seconds")
    try:
        out["replaced_30d"] = conn.execute("SELECT COUNT(*) FROM memories WHERE status='superseded' AND updated_at >= ?",
                                           (month,)).fetchone()[0]
    except Exception:  # noqa: BLE001
        out["replaced_30d"] = 0
    out["confirm_after_days"] = confirm_after_days
    return out


def render(r: dict) -> str:
    lines = ["Trust health (read-only)"]
    for key, label, _sql, fix in CHECKS:
        flag = "  " if key == "active" or not r[key] else "! "
        lines.append(f"{flag}{r[key]:>6}  {label}" + (f"  → {fix}" if fix and r[key] else ""))
    if r["confirm_after_days"]:
        flag = "! " if r["unconfirmed"] else "  "
        lines.append(f"{flag}{r['unconfirmed']:>6}  not confirmed in {r['confirm_after_days']} days"
                     + ("  → kbos memory confirm" if r["unconfirmed"] else ""))
    lines.append(f"  {r['replaced_30d']:>6}  replaced in the last 30 days (old values kept as history: kbos memory why <id>)")
    bad = sum(r[k] for k in ("no_source", "low_trust", "conflicts", "waiting", "unconfirmed"))
    lines.append("All clear." if not bad else f"{bad} item(s) to look at.")
    return "\n".join(lines)
