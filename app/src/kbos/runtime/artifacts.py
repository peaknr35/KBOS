"""Artifacts: stage outputs written as plain files under data/runs/<run-id>/ (edit surfaces) + an index row."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from ..storage import Database, new_id, now, row, rows

EXT = {"application/json": "json", "text/markdown": "md", "text/html": "html"}


class ArtifactStore:
    def __init__(self, db: Database, data_dir: Path):
        self.db, self.data_dir = db, data_dir

    def save(self, run_id: str | None, task_id: str | None, kind: str, title: str, content, mime: str | None = None) -> dict:
        if not isinstance(content, str):
            content, mime = json.dumps(content, indent=2, default=str), mime or "application/json"
        mime = mime or "text/markdown"
        art_id = new_id("art")
        rel = Path("runs") / (run_id or "_adhoc") / f"{kind}-{art_id}.{EXT.get(mime, 'txt')}"
        path = self.data_dir / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        digest = hashlib.sha256(content.encode()).hexdigest()
        self.db.conn.execute("INSERT INTO artifacts VALUES (?,?,?,?,?,?,?,?,?)",
                             (art_id, run_id, task_id, kind, title, rel.as_posix(), mime, digest, now()))
        return {"id": art_id, "run_id": run_id, "task_id": task_id, "kind": kind, "title": title,
                "path": rel.as_posix(), "mime": mime, "content_hash": digest}

    def get(self, art_id: str) -> dict | None:
        return row(self.db.conn.execute("SELECT * FROM artifacts WHERE id=?", (art_id,)).fetchone())

    def read(self, art_id: str) -> str:
        a = self.get(art_id)
        if a is None:
            raise KeyError(art_id)
        path = self.data_dir / a["path"]
        if not path.exists() and a["run_id"]:           # evicted to Telegram storage (M15) → bring the run back
            from ..storage_remote import ensure_run_local
            ensure_run_local(self.db, self.data_dir, a["run_id"], transport=getattr(self, "remote_transport", None))
        return path.read_text(encoding="utf-8")

    def read_json(self, art_id: str):
        return json.loads(self.read(art_id))

    def for_run(self, run_id: str, kind: str | None = None) -> list[dict]:
        q, p = "SELECT * FROM artifacts WHERE run_id=?", [run_id]
        if kind:
            q, p = q + " AND kind=?", p + [kind]
        return rows(self.db.conn.execute(q + " ORDER BY created_at", p).fetchall())

    def latest(self, run_id: str, kind: str) -> dict | None:
        items = self.for_run(run_id, kind)
        return items[-1] if items else None
