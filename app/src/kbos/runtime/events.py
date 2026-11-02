"""Event log: every visible step of every run. The dashboard, `kbos monitor`, and SSE replay read from here.

Events describe observable actions ("Searching your notes"), never claimed private reasoning.
"""

from __future__ import annotations

import json

from ..storage import Database, now, rows
from ..storage.db import DBOperationalError


class EventLog:
    def __init__(self, db: Database):
        self.db = db

    def emit(self, run_id: str, type: str, message: str = "", *, task_id: str | None = None,
             stage: str | None = None, data: dict | None = None) -> int:
        from ..brains.scope import event_scope         # which brain this happened in (M40)
        conn = self.db.conn
        args = (run_id, task_id, type, stage, message[:2000], json.dumps(data or {}, default=str), now())
        try:
            cur = conn.execute("INSERT INTO events (run_id, task_id, type, stage, message, data, created_at, scope) "
                               "VALUES (?,?,?,?,?,?,?,?)", (*args, event_scope(conn, run_id, data)))
        except DBOperationalError:              # before migration 0025
            cur = conn.execute("INSERT INTO events (run_id, task_id, type, stage, message, data, created_at) VALUES (?,?,?,?,?,?,?)", args)
        return cur.lastrowid

    def since(self, run_id: str, after_id: int = 0, limit: int = 500) -> list[dict]:
        return rows(self.db.conn.execute(
            "SELECT * FROM events WHERE run_id=? AND id>? ORDER BY id LIMIT ?", (run_id, after_id, limit)).fetchall(), ("data",))

    def recent(self, limit: int = 50) -> list[dict]:
        return rows(self.db.conn.execute("SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,)).fetchall(), ("data",))
