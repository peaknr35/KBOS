"""Access that ends (M65): give an agent more access for one written job, and take it back when the job is done.

Three rules before an agent touches your computer, your money or your business:
  1. one specific, written job ("list the files I haven't opened in 90 days"), never "clean up my computer";
  2. it proposes, you approve, it acts (approvals work as always: anything off the allow-list still asks);
  3. access ends: at the time limit, when the run it was given for finishes, or when you end it.

    grant(conn, scope, level, job, minutes, run_id)   scope "computer" (level commands | full), "connector:<name>",
                                                      or "capsule:<id>" (read: a share link to one saved context, M68)
    effective(conn, settings, run_id)                 the computer level in force: your standing [computer] access,
                                                      raised by an open grant (a run-bound one only for its own run)
    connector_open(conn, name, run_id)                a connector marked needs_grant may be used now
    end(conn, id, reason) / end_for_run / listing

Only you grant: there is no MCP tool, API key or agent path that creates one.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from ..storage import new_id, now, rows

LEVELS = {"read": 0, "commands": 1, "full": 2}
MAX_MINUTES = 7 * 24 * 60


class GrantError(ValueError):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


def grant(conn, scope: str, level: str, job: str, minutes: int = 60, run_id: str | None = None, by: str = "you") -> dict:
    job = " ".join((job or "").split())
    if len(job.split()) < 3:
        raise GrantError('give it one specific, written job (e.g. "list the files I haven\'t opened in 90 days")')
    if scope == "computer" and level not in ("commands", "full"):
        raise GrantError("a computer grant raises access to commands or full")
    if scope.startswith("connector:"):
        level = "use"
    elif scope.startswith("capsule:"):           # M68: a read-only share link to one saved context
        level = "read"
    elif scope != "computer":
        raise GrantError("scope is computer, connector:<name> or capsule:<id>")
    if not 1 <= minutes <= MAX_MINUTES:
        raise GrantError(f"the time limit is 1 minute to {MAX_MINUTES // 1440} days")
    gid, t = new_id("grant"), _now()
    conn.execute("INSERT INTO grants (id, scope, level, job, run_id, approved_by, created_at, expires_at) VALUES (?,?,?,?,?,?,?,?)",
                 (gid, scope, level, job[:500], run_id, by, t.isoformat(timespec="seconds"),
                  (t + timedelta(minutes=minutes)).isoformat(timespec="seconds")))
    return get(conn, gid)


def get(conn, gid: str) -> dict | None:
    r = conn.execute("SELECT * FROM grants WHERE id=?", (gid,)).fetchone()
    return dict(r) if r else None


def _open(conn, scope: str, run_id: str | None) -> list[dict]:
    try:
        found = rows(conn.execute("SELECT * FROM grants WHERE scope=? AND ended_at IS NULL AND expires_at > ?",
                                  (scope, now())).fetchall())
    except Exception:  # noqa: BLE001 - a database from before migration 0040
        return []
    return [g for g in found if not g["run_id"] or g["run_id"] == run_id]


def effective(conn, settings, run_id: str | None = None) -> str:
    """Your standing [computer] access, raised by an open grant for this run (or for any run)."""
    have = settings.computer.access if settings.computer.access in LEVELS else "read"
    for g in _open(conn, "computer", run_id) if conn is not None else []:
        if LEVELS.get(g["level"], 0) > LEVELS[have]:
            have = g["level"]
    return have


def connector_open(conn, name: str, run_id: str | None = None) -> bool:
    return bool(conn is not None and _open(conn, f"connector:{name}", run_id))


def end(conn, gid: str, reason: str = "ended by you") -> bool:
    cur = conn.execute("UPDATE grants SET ended_at=?, ended_reason=? WHERE id=? AND ended_at IS NULL", (now(), reason, gid))
    return cur.rowcount == 1


def end_for_run(conn, run_id: str, reason: str = "the job's run finished") -> int:
    try:
        return conn.execute("UPDATE grants SET ended_at=?, ended_reason=? WHERE run_id=? AND ended_at IS NULL",
                            (now(), reason, run_id)).rowcount
    except Exception:  # noqa: BLE001 - before migration 0040
        return 0


def listing(conn, include_ended: bool = False, limit: int = 50) -> list[dict]:
    t = now()
    q = "SELECT * FROM grants" + ("" if include_ended else " WHERE ended_at IS NULL AND expires_at > ?") + " ORDER BY created_at DESC LIMIT ?"
    out = rows(conn.execute(q, ((t, limit) if not include_ended else (limit,))).fetchall())
    for g in out:
        g["open"] = not g["ended_at"] and g["expires_at"] > t
        if g["open"]:
            g["minutes_left"] = max(0, int((datetime.fromisoformat(g["expires_at"]) - _now()).total_seconds() // 60))
    return out
