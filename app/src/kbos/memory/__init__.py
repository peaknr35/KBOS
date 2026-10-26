"""KBOS memory library — selective long-term memory with provenance.

    from kbos.memory import Memory
    mem = Memory.open("data/kbos.sqlite")          # or Services().memory
    mem.remember("Prefer concise reports with primary sources", kind="preference")
    mem.observe("I live in Lisbon and I hate long emails")    # policy decides what to keep
    packet = mem.recall("write an email to my team")          # token-bounded context for any LLM
    system_prompt = "..." + packet.text
    mem.correct(memory_id, "Prefer bullet-point reports")     # supersedes, keeps lineage
    mem.today()                                               # briefing dict

This is the ONLY module that writes `memories` / `memory_sources` (docs/concepts/memory.md).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone

from ..config import Settings
from ..storage import Database, activity, new_id, now, row, rows, tx
from . import policy
from .recall import RecallPacket, recall


@dataclass
class Decision:
    action: str                   # accept | propose | reject | duplicate | conflict
    memory_id: str | None = None
    kind: str = ""
    content: str = ""
    reason: str = ""
    supersedes: str | None = None

    def as_dict(self) -> dict:
        return asdict(self)


class Memory:
    def __init__(self, db: Database, settings: Settings | None = None, judge=None):
        self.db = db
        self.settings = settings or Settings()
        self.judge = judge  # optional Jev subagent; None or unavailable → deterministic policy.py

    @classmethod
    def open(cls, path: str) -> "Memory":
        return cls(Database(path))

    # ---------- write gate ----------
    def remember(self, text: str, kind: str = "note", source: tuple[str, str] = ("user", "explicit"),
                 pinned: bool = False, scope: str = "global") -> Decision:
        """Explicit save. Always accepted unless it looks like a secret. Replaces an active memory about the same subject."""
        cand = policy.classify(text, explicit=True, kind_hint=kind)
        if cand is None:
            return Decision("reject", reason="looks like a secret or is empty — not stored")
        refused = policy.gate(cand.content, cand.kind, policy.trust_for(source[0]))
        if refused:
            activity(self.db.conn, "memory", f"refused: {cand.content[:100]} — {refused}", {"status": "refused", "source": source[0]})
            return Decision("reject", kind=cand.kind, content=cand.content, reason=refused)
        return self._admit(cand, source, pinned=pinned, scope=scope)

    def observe(self, text: str, source: tuple[str, str] = ("message", ""), scope: str = "global") -> list[Decision]:
        """Implicit: run the admission policy over a user's message. Assistant text must never be passed here."""
        decisions = []
        for sentence in _sentences(text):
            cand, review, why = self._classify(sentence)
            if cand is not None and policy.gate(cand.content, cand.kind, policy.trust_for(source[0])):
                continue
            if cand is not None:
                d = self._admit(cand, source, scope=scope, review=review)
                if why and d.action in ("accept", "propose"):
                    d.reason = f"{d.reason} ({why})"
                decisions.append(d)
        return decisions

    def _classify(self, sentence: str) -> tuple[policy.Candidate | None, bool, str]:
        """Jev decides when available (calibrated: remember / review / skip); otherwise the regex policy does."""
        if self.judge is not None and self.judge.wants("memory_gate"):
            from ..judge import JudgeUnavailable
            from ..judge.decisions import memory_gate
            try:
                v = memory_gate(self.judge, sentence)
                if v.outcome == "skip" or policy.looks_secret_text(sentence):
                    return None, False, ""
                kind = v.kind if v.kind in ("preference", "fact", "decision", "thread") else "note"
                return policy.Candidate(kind, sentence.strip(), policy.subject_of(kind, sentence)), v.outcome == "review", f"Jev p={v.p:.2f}"
            except JudgeUnavailable:
                pass  # an error is not a "no": fall back to the deterministic policy
        return policy.classify(sentence), False, ""

    def _contradicts(self, rival_text: str, cand: policy.Candidate) -> bool | None:
        if self.judge is None or not self.judge.wants("memory_gate"):
            return None
        from ..judge import JudgeUnavailable
        from ..judge.decisions import contradicts
        from ..judge.questions import CONTRADICTS
        try:
            return contradicts(self.judge, rival_text, cand.content) >= CONTRADICTS
        except JudgeUnavailable:
            return None

    def _admit(self, cand: policy.Candidate, source: tuple[str, str], pinned: bool = False, scope: str = "global",
               review: bool = False) -> Decision:
        conn = self.db.conn
        norm = policy.normalize(cand.content)
        same = conn.execute("SELECT * FROM memories WHERE status IN ('active','proposed') AND norm=? AND scope=? LIMIT 1",
                            (norm, scope)).fetchone()
        if same is not None and same["kind"] != cand.kind:   # the exact same words filed under another kind: still one memory
            self._add_source(same["id"], source, cand.content)
            return Decision("duplicate", same["id"], same["kind"], same["content"], "already known; recorded the extra source only")
        active = rows(conn.execute(
            "SELECT * FROM memories WHERE status IN ('active','proposed') AND kind=? AND scope=?", (cand.kind, scope)).fetchall())
        for m in active:
            # same words but opposite direction ("use X" / "don't use X") is a contradiction, never a duplicate
            if m["norm"] == norm or (policy.similar(m["content"], cand.content) >= 0.8
                                     and policy.polarity(m["content"]) == policy.polarity(cand.content)):
                # Memory Echo: a repeat adds a source, never confidence. If YOU repeat what a worker wrote, the
                # memory now has a higher-trust author, so its trust rises (who said it, not how often).
                self._add_source(m["id"], source, cand.content)
                new_trust = policy.trust_for(source[0])
                if policy.TRUST_RANK[new_trust] > policy.TRUST_RANK.get(m.get("trust") or "high", 2):
                    conn.execute("UPDATE memories SET trust=?, updated_at=? WHERE id=?", (new_trust, now(), m["id"]))
                return Decision("duplicate", m["id"], cand.kind, m["content"], "already known; recorded the extra source only")
        rival = self._find_rival(cand, active)
        if rival is not None:
            if cand.explicit:
                d = self._insert(cand, "active", source, pinned, scope, supersedes=rival["id"])
                d.reason = "explicit statement replaces the older memory (kept as superseded)"
                return d
            d = self._insert(cand, "conflict", source, pinned, scope, supersedes=None)
            d.action, d.reason = "conflict", f"contradicts {rival['id']}; kept both for you to resolve"
            return d
        if cand.explicit or (self.settings.memory.auto_accept and not review):
            d = self._insert(cand, "active", source, pinned, scope)
            d.reason = "explicit" if cand.explicit else f"policy: durable {cand.kind}"
            return d
        d = self._insert(cand, "proposed", source, pinned, scope)
        d.action, d.reason = "propose", f"looks like a {cand.kind}; waiting for your approval"
        return d

    def _find_rival(self, cand: policy.Candidate, active: list[dict]) -> dict | None:
        """An active memory the candidate contradicts. Jev judges the closest few; else same-subject + polarity heuristic."""
        if cand.kind in ("fact", "preference", "decision"):
            related = sorted((m for m in active if m["subject"] == cand.subject or policy.similar(m["content"], cand.content) > 0),
                             key=lambda m: policy.similar(m["content"], cand.content), reverse=True)[:3]
            verdicts = [(m, self._contradicts(m["content"], cand)) for m in related]
            if verdicts and all(v is not None for _, v in verdicts):
                return next((m for m, v in verdicts if v), None)
        rival = next((m for m in active if cand.subject and m["subject"] == cand.subject and cand.kind in ("fact", "preference")), None)
        if rival and cand.kind == "preference" and policy.polarity(rival["content"]) == policy.polarity(cand.content):
            rival = None  # same direction about the same thing: complementary, not contradictory
        return rival

    def _insert(self, cand, status, source, pinned, scope, supersedes=None) -> Decision:
        conn, ts, mid = self.db.conn, now(), new_id("mem")
        with tx(conn):
            conn.execute("""INSERT INTO memories (id, kind, content, norm, subject, scope, status, confidence, pinned, supersedes,
                            created_at, updated_at, trust) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                         (mid, cand.kind, cand.content, policy.normalize(cand.content), cand.subject, scope, status,
                          0.9 if cand.explicit else 0.7, int(pinned), supersedes, ts, ts, policy.trust_for(source[0])))
            if status in ("active", "conflict", "proposed"):
                conn.execute("INSERT INTO memories_fts (id, content, subject) VALUES (?,?,?)", (mid, cand.content, cand.subject))
            conn.execute("INSERT OR IGNORE INTO memory_sources VALUES (?,?,?,?,?)", (mid, source[0], source[1] or "-", cand.content[:300], ts))
            if supersedes:
                conn.execute("UPDATE memories SET status='superseded', updated_at=? WHERE id=?", (ts, supersedes))
                conn.execute("DELETE FROM memories_fts WHERE id=?", (supersedes,))
                conn.execute("INSERT OR IGNORE INTO memory_sources VALUES (?,?,?,?,?)", (mid, "memory", supersedes, "supersedes", ts))
        activity(conn, "memory", f"{status}: [{cand.kind}] {cand.content[:120]}", {"memory_id": mid, "kind": cand.kind, "status": status})
        return Decision("accept", mid, cand.kind, cand.content, supersedes=supersedes)

    def _add_source(self, memory_id: str, source: tuple[str, str], excerpt: str) -> None:
        self.db.conn.execute("INSERT OR IGNORE INTO memory_sources VALUES (?,?,?,?,?)",
                             (memory_id, source[0], source[1] or "-", excerpt[:300], now()))

    # ---------- edits ----------
    def correct(self, memory_id: str, new_text: str) -> Decision:
        old = self.get(memory_id)
        if old is None:
            raise KeyError(memory_id)
        cand = policy.Candidate(old["kind"], new_text.strip(), policy.subject_of(old["kind"], new_text), explicit=True)
        d = self._insert(cand, "active", ("user", "correction"), bool(old["pinned"]), old["scope"], supersedes=memory_id)
        d.reason = "correction"
        return d

    def approve(self, memory_id: str) -> None:
        self._set_status(memory_id, "active", only_from=("proposed", "conflict"))

    def resolve_conflict(self, keep_id: str, drop_id: str) -> None:
        """User picks the winner; the loser becomes superseded (lineage kept)."""
        with tx(self.db.conn):
            self.db.conn.execute("UPDATE memories SET status='active', supersedes=?, updated_at=? WHERE id=?", (drop_id, now(), keep_id))
            self.db.conn.execute("UPDATE memories SET status='superseded', updated_at=? WHERE id=?", (now(), drop_id))
            self.db.conn.execute("DELETE FROM memories_fts WHERE id=?", (drop_id,))

    def close_thread(self, memory_id: str) -> None:
        self._set_status(memory_id, "closed")

    def set_trust(self, memory_id: str, trust: str = "high") -> None:
        """You vouch for a memory ("trust it"): its claims can then be approved without review."""
        if trust not in policy.TRUST_RANK:
            raise ValueError(trust)
        self.db.conn.execute("UPDATE memories SET trust=?, updated_at=? WHERE id=?", (trust, now(), memory_id))
        activity(self.db.conn, "memory", f"trust → {trust}: {memory_id}", {"memory_id": memory_id, "trust": trust})

    def pin(self, memory_id: str, pinned: bool = True) -> None:
        self.db.conn.execute("UPDATE memories SET pinned=?, updated_at=? WHERE id=?", (int(pinned), now(), memory_id))

    def forget(self, memory_id: str, purge: bool = False) -> dict:
        """Hide a memory, or (purge) really delete it: its synapses, the insights and claims built on it, and every
        trace of it in past releases go too."""
        from . import claims
        conn = self.db.conn
        removed: dict = {}
        with tx(conn):
            conn.execute("DELETE FROM memories_fts WHERE id=?", (memory_id,))
            if purge:
                removed = claims.forget_memory(conn, memory_id)
                conn.execute("UPDATE memories SET supersedes=NULL WHERE supersedes=?", (memory_id,))
                conn.execute("DELETE FROM memories WHERE id=?", (memory_id,))
            else:
                conn.execute("UPDATE memories SET status='forgotten', updated_at=? WHERE id=?", (now(), memory_id))
        return removed

    def _set_status(self, memory_id: str, status: str, only_from: tuple[str, ...] | None = None) -> None:
        conn = self.db.conn
        m = self.get(memory_id)
        if m is None or (only_from and m["status"] not in only_from):
            return
        with tx(conn):
            conn.execute("UPDATE memories SET status=?, updated_at=? WHERE id=?", (status, now(), memory_id))
            conn.execute("DELETE FROM memories_fts WHERE id=?", (memory_id,))
            if status == "active":
                conn.execute("INSERT INTO memories_fts (id, content, subject) VALUES (?,?,?)", (memory_id, m["content"], m["subject"]))

    # ---------- read ----------
    def get(self, memory_id: str) -> dict | None:
        m = row(self.db.conn.execute("SELECT * FROM memories WHERE id=?", (memory_id,)).fetchone())
        if m:
            m["sources"] = rows(self.db.conn.execute("SELECT source_type, source_id, excerpt, created_at FROM memory_sources WHERE memory_id=?",
                                                     (memory_id,)).fetchall())
        return m

    def lineage(self, memory_id: str) -> list[dict]:
        chain, cur = [], self.get(memory_id)
        while cur:
            chain.append(cur)
            cur = self.get(cur["supersedes"]) if cur.get("supersedes") else None
        return chain

    def list(self, status: str | None = "active", kind: str | None = None, limit: int = 200) -> list[dict]:
        q, p = "SELECT * FROM memories WHERE 1=1", []
        if status:
            q, p = q + " AND status=?", p + [status]
        if kind:
            q, p = q + " AND kind=?", p + [kind]
        return rows(self.db.conn.execute(q + " ORDER BY pinned DESC, updated_at DESC LIMIT ?", p + [limit]).fetchall())

    def recent(self, days: int = 7, limit: int = 30) -> list[dict]:
        since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
        return rows(self.db.conn.execute(
            "SELECT * FROM memories WHERE status IN ('active','conflict','proposed') AND created_at >= ? ORDER BY created_at DESC LIMIT ?",
            (since, limit)).fetchall())

    def search(self, query: str, limit: int = 10) -> list[dict]:
        return recall(self.db.conn, query, profile="answer", budget_tokens=10_000, limit=limit).items

    def recall(self, query: str, profile: str = "answer", budget_tokens: int | None = None) -> RecallPacket:
        """Memories that matter for this request + the approved claims (active release) that match it."""
        from . import claims
        semantic = None
        if getattr(self, "embedder", None) is not None and self.embedder.available:
            from ..providers.embeddings import nearest
            semantic = [i for i, sim in nearest(self.db.conn, self.embedder, query, "memory_embeddings", "memory_id", k=8) if sim >= 0.45]
        packet = recall(self.db.conn, query, profile=profile, budget_tokens=budget_tokens or self.settings.memory.recall_budget_tokens,
                        semantic=semantic)
        known = claims.relevant_claims(self.db.conn, query, limit=4)
        if known:
            packet.text += ("\n" if packet.text else "") + "\n".join(
                f"- [approved claim, from {len(c['sources'])} memories] {c['statement']}" for c in known)
        return packet

    def mark_recalled(self, ids: list[str]) -> None:
        """Called after memories were actually used for an answer: counts the recall and wires them together (Hebbian)."""
        from .recall import strengthen
        if ids:
            self.db.conn.executemany("UPDATE memories SET last_recalled_at=?, recall_count=recall_count+1 WHERE id=?",
                                     [(now(), i) for i in ids])
            strengthen(self.db.conn, ids)

    def today(self) -> dict:
        from .briefing import build_briefing
        return build_briefing(self)

    # ---------- claims + releases (the semantic layer; see claims.py) ----------
    def build_claims(self, publish: bool = True) -> dict:
        """Cluster agreeing memories into claims, gate them, and publish a release if the approved set changed."""
        from . import claims
        judge = (lambda a, b: self._contradicts(a, policy.Candidate("fact", b, ""))) if self.judge is not None else None
        with tx(self.db.conn):
            stats = claims.consolidate(self.db.conn, contradicts=judge)
            if publish:
                rel = claims.publish(self.db.conn, note="claims build")
                stats["release"] = rel["version"]
                stats["release_unchanged"] = rel["unchanged"]
        return stats

    def recheck_conflicts(self) -> dict:
        """Let the judge (Jev) re-examine contradicted claims; false alarms are cleared and the claims rebuilt."""
        from . import claims
        if self.judge is None or not self.judge.wants("memory_gate"):
            return {"skipped": "no judge available (TYPESAFE_API_KEY / privacy settings)"}
        judge = lambda a, b: self._contradicts(a, policy.Candidate("fact", b, ""))  # noqa: E731
        with tx(self.db.conn):
            out = claims.recheck(self.db.conn, judge)
        out["rebuild"] = self.build_claims()
        return out

    # ---------- skills (versioned procedures) ----------
    def save_skill(self, name: str, body: str, description: str = "", tools: list[str] | None = None, approved: bool = False) -> dict:
        import json
        conn = self.db.conn
        with tx(conn):
            sk = conn.execute("SELECT id FROM skills WHERE name=?", (name,)).fetchone()
            sid = sk["id"] if sk else new_id("skill")
            if not sk:
                conn.execute("INSERT INTO skills VALUES (?,?,?,?)", (sid, name, description, now()))
            ver = (conn.execute("SELECT MAX(version) FROM skill_versions WHERE skill_id=?", (sid,)).fetchone()[0] or 0) + 1
            conn.execute("INSERT INTO skill_versions VALUES (?,?,?,?,?,?,?)",
                         (new_id("skv"), sid, ver, body, json.dumps(tools or []), int(approved), now()))
        return {"skill_id": sid, "version": ver}

    def skills(self, approved_only: bool = True) -> list[dict]:
        q = """SELECT s.name, s.description, v.version, v.body, v.approved FROM skills s
               JOIN skill_versions v ON v.skill_id = s.id
               WHERE v.version = (SELECT MAX(version) FROM skill_versions WHERE skill_id = s.id {cond})"""
        return rows(self.db.conn.execute(q.format(cond="AND approved=1" if approved_only else "")).fetchall())


def _sentences(text: str) -> list[str]:
    import re
    parts = re.split(r"(?<=[.!?])\s+|\n+", text.strip())
    return [p.strip() for p in parts if p.strip()] or [text]


__all__ = ["Memory", "Decision", "RecallPacket"]
