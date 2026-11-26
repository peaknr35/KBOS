"""The world store (M73 part 2): people, organisations, meetings and what's owed, in this workspace's database.

One gate for every write: `World.write(kind, payload, source)`. The owner's own words (`source="owner"`) apply at once;
anything else (an email, a calendar invite, a transcript, an AI tool) becomes a proposal the owner accepts or rejects
(`kbos people review`). Nothing about a real person is created, changed or merged without the owner's yes (P1, P7).
Names are resolved, never guessed: two people who match a name raise `Ambiguous` with both, so the caller asks
"which one?".
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass

from ..storage.db import new_id, now, tx
from . import vocab as V

NEW_PERSON, CHANGE_PERSON, SAME_PERSON, NEW_ACTION, NEW_MEETING = V.PROPOSAL_KINDS
ME, THEM = V.ACTION_DIRECTIONS
EMAIL_KIND = V.IDENTIFIER_KINDS[0]
CLOSING = {"closed": V.DONE, "forgotten": V.DROPPED, "superseded": V.DROPPED}   # memory status → action status


class Ambiguous(ValueError):
    """A name matched more than one person: say which, never pick."""

    def __init__(self, name: str, people: list[dict]):
        self.name, self.people = name, people
        super().__init__(f"'{name}' could be " + " or ".join(_label(p) for p in people) + ": which one?")


class NotFound(ValueError):
    pass


@dataclass
class Written:
    id: str | None = None         # what was written, when the owner's word applied it
    proposal: str | None = None   # the proposal waiting for the owner, otherwise
    why: str = ""


def _label(p: dict) -> str:
    return f"{p['name']} ({p['org']})" if p.get("org") else f"{p['name']} [{p['id']}]"


class World:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    # ---------------- the one gate ----------------
    def write(self, kind: str, payload: dict, source: str = V.OWNER, why: str = "", source_ref: str = "") -> Written:
        if kind not in V.PROPOSAL_KINDS:
            raise ValueError(f"unknown change: {kind}")
        if source not in V.SOURCES:
            raise ValueError(f"unknown source: {source} (one of {', '.join(V.SOURCES)})")
        if source == V.OWNER:
            with tx(self.conn):
                return Written(id=self._apply(kind, payload, source))
        why = why or self._why(kind, payload)
        pid = new_id("wprop")
        with tx(self.conn):
            self.conn.execute(
                "INSERT INTO world_proposals(id, kind, payload, why, source, source_ref, status, created_at) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (pid, kind, json.dumps(payload, ensure_ascii=False), why, source, source_ref, V.PENDING, now()))
        return Written(proposal=pid, why=why)

    def _why(self, kind: str, payload: dict) -> str:
        if kind == NEW_PERSON:
            same = self.resolve(payload.get("name", ""))
            return ("possible duplicate of " + ", ".join(_label(p) for p in same)) if same else "a new person"
        return ""

    # ---------------- proposals ----------------
    def proposals(self, status: str = V.PENDING) -> list[dict]:
        rows = self.conn.execute("SELECT * FROM world_proposals WHERE status=? ORDER BY created_at", (status,)).fetchall()
        return [{**dict(r), "payload": json.loads(r["payload"] or "{}")} for r in rows]

    def accept(self, proposal_id: str, edits: dict | None = None) -> str:
        """The owner says yes (optionally with their own edits): the change applies, and the proposal records what it made."""
        row = self._proposal(proposal_id)
        payload = {**json.loads(row["payload"] or "{}"), **(edits or {})}
        with tx(self.conn):
            rid = self._apply(row["kind"], payload, row["source"])
            self.conn.execute("UPDATE world_proposals SET status=?, result_id=?, decided_at=? WHERE id=?",
                              (V.ACCEPTED, rid, now(), proposal_id))
        return rid

    def reject(self, proposal_id: str) -> None:
        self._proposal(proposal_id)
        with tx(self.conn):
            self.conn.execute("UPDATE world_proposals SET status=?, decided_at=? WHERE id=?",
                              (V.REJECTED, now(), proposal_id))

    def _proposal(self, proposal_id: str) -> sqlite3.Row:
        row = self.conn.execute("SELECT * FROM world_proposals WHERE id=?", (proposal_id,)).fetchone()
        if not row:
            raise NotFound(f"no proposal {proposal_id}")
        if row["status"] != V.PENDING:
            raise ValueError(f"{proposal_id} was already {row['status']}")
        return row

    # ---------------- reading ----------------
    def resolve(self, name: str) -> list[dict]:
        """Everyone a name (or an alias, an email or a handle) could mean. Empty when nobody matches."""
        name = (name or "").strip()
        if not name:
            return []
        ids = [r[0] for r in self.conn.execute(
            "SELECT id FROM world_people WHERE name=? UNION SELECT person_id FROM world_aliases WHERE alias=? "
            "UNION SELECT person_id FROM world_identifiers WHERE value=?", (name, name, name))]
        return [self.person(i) for i in ids]

    def one(self, name_or_id: str) -> dict:
        if name_or_id.startswith("wper_"):
            return self.person(name_or_id)
        found = self.resolve(name_or_id)
        if not found:
            raise NotFound(f"nobody called '{name_or_id}' yet")
        if len(found) > 1:
            raise Ambiguous(name_or_id, found)
        return found[0]

    def person(self, person_id: str) -> dict:
        r = self.conn.execute("SELECT p.*, o.name AS org FROM world_people p LEFT JOIN world_orgs o ON o.id=p.org_id "
                              "WHERE p.id=?", (person_id,)).fetchone()
        if not r:
            raise NotFound(f"no person {person_id}")
        p = dict(r)
        p["aliases"] = [a[0] for a in self.conn.execute("SELECT alias FROM world_aliases WHERE person_id=? ORDER BY alias",
                                                         (person_id,))]
        p["identifiers"] = [dict(i) for i in self.conn.execute(
            "SELECT kind, value FROM world_identifiers WHERE person_id=? ORDER BY kind, value", (person_id,))]
        return p

    def people(self) -> list[dict]:
        return [self.person(r[0]) for r in self.conn.execute("SELECT id FROM world_people ORDER BY name")]

    def actions(self, status: str = V.OPEN, person_id: str | None = None, direction: str | None = None) -> list[dict]:
        sql = ("SELECT a.*, p.name AS person, o.name AS org FROM world_actions a LEFT JOIN world_people p ON p.id=a.person_id "
               "LEFT JOIN world_orgs o ON o.id=a.org_id WHERE a.status=?")
        args: list = [status]
        if person_id:
            sql, args = sql + " AND a.person_id=?", args + [person_id]
        if direction:
            sql, args = sql + " AND a.direction=?", args + [direction]
        return [dict(r) for r in self.conn.execute(sql + " ORDER BY a.due_on IS NULL, a.due_on, a.created_at", args)]

    def close(self, action_id: str, status: str = V.DONE) -> None:
        if status not in V.ACTION_STATUSES or status == V.OPEN:
            raise ValueError(f"close as {V.DONE} or {V.DROPPED}")
        with tx(self.conn):
            n = self.conn.execute("UPDATE world_actions SET status=?, closed_at=? WHERE id=? AND status=?",
                                  (status, now(), action_id, V.OPEN)).rowcount
        if not n:
            raise NotFound(f"no open action {action_id}")

    # ---------------- contact with a person (the owner's own log) ----------------
    def log(self, person: str, summary: str = "", kind: str = V.INTERACTION_KINDS[-1], when: str | None = None,
            source_ref: str = "") -> str:
        """The owner notes a call, meeting or message with someone. Owner-only: other sources propose a meeting."""
        if kind not in V.INTERACTION_KINDS:
            raise ValueError(f"kind is one of {', '.join(V.INTERACTION_KINDS)}")
        pid = self.one(person)["id"]
        iid = new_id("wint")
        with tx(self.conn):
            self.conn.execute("INSERT INTO world_interactions(id, person_id, kind, happened_at, summary, source_ref) "
                              "VALUES (?,?,?,?,?,?)", (iid, pid, kind, when or now(), summary, source_ref))
        return iid

    def last_contact(self, person_id: str) -> dict | None:
        """The most recent interaction or meeting with this person."""
        r = self.conn.execute(
            "SELECT happened_at AS at, kind, summary FROM world_interactions WHERE person_id=? UNION ALL "
            "SELECT m.held_on, m.kind, m.title FROM world_meetings m JOIN world_meeting_people mp ON mp.meeting_id=m.id "
            "WHERE mp.person_id=? ORDER BY at DESC LIMIT 1", (person_id, person_id)).fetchone()
        return dict(r) if r else None

    # ---------------- commitments become actions (no second to-do list) ----------------
    def sync_commitments(self) -> dict:
        """Every active commitment memory with a due date has one action; a memory you closed or forgot closes it."""
        added = closed = 0
        with tx(self.conn):
            for m in self.conn.execute(
                    "SELECT m.id, m.content, m.due_on FROM memories m LEFT JOIN world_actions a ON a.memory_id=m.id "
                    "WHERE m.kind='commitment' AND m.status='active' AND m.due_on IS NOT NULL AND a.id IS NULL").fetchall():
                self.conn.execute(
                    "INSERT INTO world_actions(id, title, direction, memory_id, due_on, status, source, created_at) "
                    "VALUES (?,?,?,?,?,?,?,?)", (new_id("wact"), m["content"], ME, m["id"], m["due_on"], V.OPEN,
                                                 V.MEMORY, now()))
                added += 1
            for status, to in CLOSING.items():
                closed += self.conn.execute(
                    "UPDATE world_actions SET status=?, closed_at=? WHERE status=? AND memory_id IN "
                    "(SELECT id FROM memories WHERE status=?)", (to, now(), V.OPEN, status)).rowcount
        return {"added": added, "closed": closed}

    # ---------------- applying a change (inside the caller's transaction) ----------------
    def _apply(self, kind: str, p: dict, source: str) -> str:
        if kind == NEW_PERSON:
            return self._new_person(p)
        if kind == CHANGE_PERSON:
            return self._change_person(p)
        if kind == SAME_PERSON:
            return self._merge(p["keep"], p["merge"])
        if kind == NEW_ACTION:
            return self._new_action(p, source)
        return self._new_meeting(p)

    def _org(self, name: str | None) -> str | None:
        if not name:
            return None
        r = self.conn.execute("SELECT id FROM world_orgs WHERE name=?", (name,)).fetchone()
        if r:
            return r[0]
        oid = new_id("worg")
        self.conn.execute("INSERT INTO world_orgs(id, name, created_at) VALUES (?,?,?)", (oid, name, now()))
        return oid

    def _new_person(self, p: dict) -> str:
        name = (p.get("name") or "").strip()
        if not name:
            raise ValueError("a person needs a name")
        pid, t = new_id("wper"), now()
        self.conn.execute("INSERT INTO world_people(id, name, org_id, role, note, created_at, updated_at) "
                          "VALUES (?,?,?,?,?,?,?)", (pid, name, self._org(p.get("org")), p.get("role", ""),
                                                     p.get("note", ""), t, t))
        self._add_names(pid, p)
        return pid

    def _add_names(self, pid: str, p: dict) -> None:
        for alias in p.get("aliases") or []:
            self.conn.execute("INSERT OR IGNORE INTO world_aliases(person_id, alias) VALUES (?,?)", (pid, alias.strip()))
        for value in p.get("emails") or []:
            self.conn.execute("INSERT OR IGNORE INTO world_identifiers(person_id, kind, value) VALUES (?,?,?)",
                              (pid, EMAIL_KIND, value.strip()))

    def _change_person(self, p: dict) -> str:
        pid = self.one(p["person"])["id"]
        fields = {k: p[k] for k in ("name", "role", "note") if k in p}
        if "org" in p:
            fields["org_id"] = self._org(p["org"])
        if fields:
            sets = ", ".join(f"{k}=?" for k in fields)
            self.conn.execute(f"UPDATE world_people SET {sets}, updated_at=? WHERE id=?", (*fields.values(), now(), pid))
        self._add_names(pid, p)
        return pid

    def _merge(self, keep: str, merge: str) -> str:
        """The same person twice: everything linked to `merge` moves to `keep`, and its name stays as an alias."""
        k, m = self.one(keep)["id"], self.one(merge)["id"]
        if k == m:
            raise ValueError("that's the same person already")
        old = self.person(m)
        for table in ("world_aliases", "world_identifiers", "world_meeting_people"):
            self.conn.execute(f"UPDATE OR IGNORE {table} SET person_id=? WHERE person_id=?", (k, m))
        for table in ("world_actions", "world_interactions"):
            self.conn.execute(f"UPDATE {table} SET person_id=? WHERE person_id=?", (k, m))
        self.conn.execute("INSERT OR IGNORE INTO world_aliases(person_id, alias) VALUES (?,?)", (k, old["name"]))
        self.conn.execute("DELETE FROM world_people WHERE id=?", (m,))
        return k

    def _person_for(self, name: str | None) -> str | None:
        """The person an action or meeting names: found by name, or added (the owner already said yes)."""
        if not name:
            return None
        found = self.resolve(name) if not name.startswith("wper_") else [self.person(name)]
        if len(found) > 1:
            raise Ambiguous(name, found)
        return found[0]["id"] if found else self._new_person({"name": name})

    def _new_action(self, p: dict, source: str) -> str:
        title = (p.get("title") or "").strip()
        if not title:
            raise ValueError("an action needs a title")
        direction = p.get("direction") or ME
        if direction not in V.ACTION_DIRECTIONS:
            raise ValueError(f"direction is {ME} or {THEM}")
        aid = new_id("wact")
        self.conn.execute(
            "INSERT INTO world_actions(id, title, direction, person_id, org_id, meeting_id, due_on, status, source, created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (aid, title, direction, self._person_for(p.get("person")), self._org(p.get("org")), p.get("meeting_id"),
             p.get("due_on"), V.OPEN, source, now()))
        return aid

    def _new_meeting(self, p: dict) -> str:
        mid = new_id("wmtg")
        kind = p.get("kind") or V.MEETING_KINDS[1]
        self.conn.execute("INSERT INTO world_meetings(id, title, held_on, kind, source_ref, note, created_at) "
                          "VALUES (?,?,?,?,?,?,?)", (mid, p.get("title") or "meeting", p.get("held_on") or now()[:10],
                                                     kind, p.get("source_ref", ""), p.get("note", ""), now()))
        for name in p.get("people") or []:
            self.conn.execute("INSERT OR IGNORE INTO world_meeting_people(meeting_id, person_id) VALUES (?,?)",
                              (mid, self._person_for(name)))
        return mid
