"""The debt ledger (M44, Ponytail's idea): shortcuts an agent took on purpose, written down so they get paid back.

The coder records one with the `record_debt` tool when it picks the simple version over the complete one; you list and
close them with `kbos debt`. Table `debt` (migration 0026)."""

from __future__ import annotations

from ..storage import activity, new_id, now, rows


def add(conn, note: str, path: str = "", run_id: str | None = None, scope: str | None = None) -> dict:
    note = (note or "").strip()
    if not note:
        raise ValueError("a debt needs a note: what was skipped, and what paying it back means")
    did = new_id("debt")
    conn.execute("INSERT INTO debt (id, scope, run_id, path, note, created_at) VALUES (?,?,?,?,?,?)",
                 (did, scope, run_id, (path or "").strip()[:300], note[:1000], now()))
    activity(conn, "debt", f"shortcut noted · {note[:100]}",
             {"id": did, "path": path, "run_id": run_id, **({"scope": scope} if scope else {})})
    return {"id": did, "note": note, "path": path, "scope": scope, "run_id": run_id}


def listing(conn, open_only: bool = True, limit: int = 100) -> list[dict]:
    q = "SELECT * FROM debt" + (" WHERE resolved_at IS NULL" if open_only else "") + " ORDER BY created_at DESC LIMIT ?"
    return rows(conn.execute(q, (limit,)).fetchall())


def resolve(conn, debt_id: str) -> bool:
    return conn.execute("UPDATE debt SET resolved_at=? WHERE id=? AND resolved_at IS NULL", (now(), debt_id)).rowcount > 0


def open_count(conn) -> int:
    try:
        return conn.execute("SELECT COUNT(*) FROM debt WHERE resolved_at IS NULL").fetchone()[0]
    except Exception:  # noqa: BLE001 - before migration 0026
        return 0
