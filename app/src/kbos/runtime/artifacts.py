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

    def save(self, run_id: str | None, task_id: str | None, kind: str, title: str, content, mime: str | None = None,
             inputs: list | None = None) -> dict:
        """`inputs`: the artifacts this one was made from, as ids (hashed now) or a `snapshot()` taken when the work
        started (M67 staleness)."""
        if not isinstance(content, str):
            content, mime = json.dumps(content, indent=2, default=str), mime or "application/json"
        mime = mime or "text/markdown"
        art_id = new_id("art")
        rel = Path("runs") / (run_id or "_adhoc") / f"{kind}-{art_id}.{EXT.get(mime, 'txt')}"
        path = self.data_dir / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        digest = hashlib.sha256(content.encode()).hexdigest()
        recorded = [i for i in inputs or [] if isinstance(i, dict)] or self.snapshot([i for i in inputs or [] if isinstance(i, str)])
        cols = "id, run_id, task_id, kind, title, path, mime, content_hash, created_at"
        vals = [art_id, run_id, task_id, kind, title, rel.as_posix(), mime, digest, now()]
        if self._has_inputs():
            cols, vals = cols + ", inputs", vals + [json.dumps(recorded)]
        self.db.conn.execute(f"INSERT INTO artifacts ({cols}) VALUES ({','.join('?' * len(vals))})", vals)
        return {"id": art_id, "run_id": run_id, "task_id": task_id, "kind": kind, "title": title,
                "path": rel.as_posix(), "mime": mime, "content_hash": digest, "inputs": recorded}

    # ---------- staleness (M67) ----------
    def _has_inputs(self) -> bool:
        if not hasattr(self, "_inputs_col"):
            self._inputs_col = any(r[1] == "inputs" for r in self.db.conn.execute("PRAGMA table_info(artifacts)"))
        return self._inputs_col

    def snapshot(self, ids: list[str]) -> list[dict]:
        """[{id, content_hash}] for these artifacts as they are right now."""
        out = []
        for aid in dict.fromkeys(i for i in ids if i):
            r = self.db.conn.execute("SELECT content_hash FROM artifacts WHERE id=?", (aid,)).fetchone()
            out.append({"id": aid, "content_hash": r[0] if r else ""})
        return out

    def supersede(self, old_id: str, new_id: str) -> list[str]:
        """`new_id` replaces `old_id`: everything made from the old one (and from those, in turn) is marked stale.
        Returns the ids newly marked stale. Stale artifacts are kept: their replacements still have to pass."""
        if not self._has_inputs() or old_id == new_id:
            return []
        conn = self.db.conn
        conn.execute("UPDATE artifacts SET superseded_by=? WHERE id=? AND superseded_by IS NULL", (new_id, old_id))
        marked, queue = [], [(old_id, f"made from {old_id}, which {new_id} replaced")]
        while queue:
            src, why = queue.pop()
            for (aid,) in conn.execute("SELECT a.id FROM artifacts a, json_each(a.inputs) j WHERE "
                                       "json_extract(j.value, '$.id')=? AND a.stale_reason='' AND a.id != ?",
                                       (src, new_id)).fetchall():
                conn.execute("UPDATE artifacts SET stale_reason=? WHERE id=?", (why, aid))
                marked.append(aid)
                queue.append((aid, f"made from {aid}, which is stale"))
        return marked

    def relationship(self, recorded: list[dict]) -> list[str]:
        """The relationship check: each recorded input must still be current (not replaced, not stale, same hash)."""
        problems = []
        for i in recorded:
            r = row(self.db.conn.execute("SELECT * FROM artifacts WHERE id=?", (i["id"],)).fetchone())
            if r is None:
                problems.append(f"{i['id']} no longer exists")
            elif r.get("superseded_by"):
                problems.append(f"{i['id']} was replaced by {r['superseded_by']}")
            elif r.get("stale_reason"):
                problems.append(f"{i['id']} is stale ({r['stale_reason']})")
            elif r["content_hash"] != i.get("content_hash"):
                problems.append(f"{i['id']} changed since it was used")
        return problems

    def stale(self, run_id: str) -> list[dict]:
        if not self._has_inputs():
            return []
        return rows(self.db.conn.execute("SELECT id, kind, title, stale_reason, superseded_by FROM artifacts WHERE run_id=? "
                                         "AND (stale_reason != '' OR superseded_by IS NOT NULL) ORDER BY created_at",
                                         (run_id,)).fetchall())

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
