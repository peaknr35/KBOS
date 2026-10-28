"""The shared board: one list that people and agents both work (Inbox → Next → Doing → Waiting → Done).

The label `agent-ready` is permission ("an agent may work this"); moving the card to Next is the go signal. Then the
card becomes a research run (the same runtime, gates and verifier as `kbos dispatch`), the run's result comes back to
the card as a comment, and a comment from you on a finished card revises it. External AIs (Claude Code over MCP) claim
cards assigned to them. People without logins are just names you assign and share with; a person can get a
board-only token. See board/CONTEXT.md."""

from __future__ import annotations

import hashlib
import json
import re
import secrets

from ..storage import activity, new_id, now, row, rows

STATUSES = ("inbox", "next", "doing", "waiting", "done")
AGENT_READY = "agent-ready"
WAITING_EXTERNAL = "waiting-external"
ROLES = ("owner", "member", "viewer")
OWNER = "you"
EXTERNAL_AGENTS = ("claude-code",)        # agents that work cards over MCP instead of as a KBOS run
CARD_TERMS = {   # schemas.delegatable's findings, in the card's own fields
    "a testable done-state": "a testable done-state: fill in Done when (what the finished result must contain)",
    "constraints": "constraints: add a line `Constraints:` to the brief, then bullets (what must not change, sources, length)",
    "a smaller scope": "a smaller scope: at most 4 questions per card; split the rest into another card",
}


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def waiting_on(person: str) -> str:
    return f"waiting-on:{person}"


def _card(r: dict | None) -> dict | None:
    if r is None:
        return None
    r["labels"] = json.loads(r.get("labels") or "[]")
    return r


class BoardError(ValueError):
    pass


class Forbidden(BoardError):
    pass


class Board:
    def __init__(self, svc):
        self.svc, self.conn = svc, svc.db.conn
        self._seeded = False

    # ---------------- people ----------------

    def seed(self) -> None:
        """You (owner), one agent per KBOS persona, and the external AIs. Idempotent; never touches existing rows."""
        if self._seeded:
            return
        from ..runtime.personas import load_personas
        add = "INSERT OR IGNORE INTO people (id, name, kind, persona, role, created_at) VALUES (?,?,?,?,?,?)"
        self.conn.execute(add, (new_id("ppl"), OWNER, "human", "", "owner", now()))
        for p in load_personas().values():
            if p.role in ("researcher", "coder", "analyst"):
                self.conn.execute(add, (new_id("ppl"), p.name, "agent", p.name, "member", now()))
        for name in EXTERNAL_AGENTS:
            self.conn.execute(add, (new_id("ppl"), name, "agent", "", "member", now()))
        self._seeded = True

    def person(self, who: str | None) -> dict | None:
        """By id or name (case-insensitive). None/'' → you."""
        self.seed()
        who = (who or OWNER).strip()
        return row(self.conn.execute("SELECT * FROM people WHERE id=? OR name=? COLLATE NOCASE", (who, who)).fetchone())

    def owner(self) -> dict:
        self.seed()
        return row(self.conn.execute("SELECT * FROM people WHERE role='owner' ORDER BY created_at LIMIT 1").fetchone())

    def people(self) -> list[dict]:
        self.seed()
        out = rows(self.conn.execute("SELECT * FROM people WHERE active=1 ORDER BY kind DESC, name").fetchall())
        for p in out:
            p["has_token"] = bool(p.pop("token_hash"))
        return out

    def add_person(self, name: str, *, kind: str = "human", persona: str = "", contact: str = "", role: str = "member") -> dict:
        self.seed()
        name = name.strip()
        if not re.fullmatch(r"[\w .\-]{1,40}", name):
            raise BoardError("a name is 1-40 letters, digits, spaces, dots or dashes")
        if kind not in ("human", "agent") or role not in ROLES or role == "owner":
            raise BoardError("kind is human|agent; role is member|viewer")
        if self.person(name):
            raise BoardError(f"{name} already exists")
        self.conn.execute("INSERT INTO people (id, name, kind, persona, contact, role, created_at) VALUES (?,?,?,?,?,?,?)",
                          (new_id("ppl"), name, kind, persona.strip(), contact.strip(), role, now()))
        return self.person(name)

    def issue_token(self, who: str) -> str:
        """A board-only token for a teammate. Returned once; only its hash is stored."""
        from ..config import secret
        p = self._need_person(who)
        if p["role"] == "owner":
            raise BoardError("the owner uses KBOS_API_TOKEN")
        if p["kind"] != "human":
            raise BoardError("tokens are for people; agents work through KBOS or MCP")
        if not secret(self.svc.settings.server.api_token_env):
            raise BoardError(f"set {self.svc.settings.server.api_token_env} in .env first: without it, anyone who can reach "
                             "KBOS (a teammate through a tunnel) gets your whole second brain, not just the board")
        token = "kbos_board_" + secrets.token_urlsafe(24)
        self.conn.execute("UPDATE people SET token_hash=? WHERE id=?", (_hash(token), p["id"]))
        return token

    def revoke(self, who: str) -> None:
        self.conn.execute("UPDATE people SET token_hash=NULL WHERE id=?", (self._need_person(who)["id"],))

    def by_token(self, token: str) -> dict | None:
        if not token:
            return None
        self.seed()
        return row(self.conn.execute("SELECT * FROM people WHERE token_hash=? AND active=1", (_hash(token),)).fetchone())

    def _need_person(self, who: str | None) -> dict:
        p = self.person(who)
        if not p:
            raise BoardError(f"no person {who!r} (kbos people list)")
        return p

    # ---------------- cards ----------------

    def get(self, tid: str) -> dict | None:
        c = _card(row(self.conn.execute(
            """SELECT t.*, a.name AS assignee, a.kind AS assignee_kind, b.name AS created_by_name, r.status AS run_status
               FROM board_tasks t LEFT JOIN people a ON a.id=t.assignee_id LEFT JOIN people b ON b.id=t.created_by
               LEFT JOIN runs r ON r.id=t.run_id WHERE t.id=?""", (tid,)).fetchone()))
        if c:
            c["comments"] = rows(self.conn.execute(
                """SELECT c.id, c.kind, c.body, c.created_at, p.name AS author, p.kind AS author_kind FROM board_comments c
                   LEFT JOIN people p ON p.id=c.author_id WHERE c.task_id=? ORDER BY c.created_at, c.rowid""", (tid,)).fetchall())
        return c

    def list(self, status: str | None = None, person: str | None = None, limit: int = 300) -> list[dict]:
        q = ("SELECT t.*, a.name AS assignee, a.kind AS assignee_kind, r.status AS run_status, "
             "(SELECT COUNT(*) FROM board_comments c WHERE c.task_id=t.id) AS comment_count FROM board_tasks t "
             "LEFT JOIN people a ON a.id=t.assignee_id LEFT JOIN runs r ON r.id=t.run_id")
        where, p = [], []
        if status:
            where.append("t.status=?"); p.append(status)
        if person:
            me = self._need_person(person)
            where.append("(t.assignee_id=? OR t.created_by=? OR t.labels LIKE ?)")
            p += [me["id"], me["id"], f'%"{waiting_on(me["name"])}"%']
        if where:
            q += " WHERE " + " AND ".join(where)
        q += " ORDER BY CASE t.status WHEN 'done' THEN 1 ELSE 0 END, t.position, t.created_at LIMIT ?"
        return [_card(r) for r in rows(self.conn.execute(q, p + [limit]).fetchall())]

    def waiting_on_owner(self) -> list[dict]:
        return [c for c in self.list(status="waiting") if waiting_on(self.owner()["name"]) in c["labels"]]

    def add(self, title: str, *, brief: str = "", done_when: str = "", assignee: str | None = None, by: str | None = None,
            labels=(), status: str = "inbox", project: str = "", due_on: str | None = None) -> dict:
        title = title.strip()
        if not title:
            raise BoardError("a card needs a title")
        if status not in STATUSES:
            raise BoardError(f"status is one of {', '.join(STATUSES)}")
        author = self._need_person(by)
        self._may_write(author, None)
        who = self._need_person(assignee) if assignee else None
        tid = new_id("card")
        pos = (self.conn.execute("SELECT MAX(position) FROM board_tasks WHERE status=?", ("inbox",)).fetchone()[0] or 0) + 1
        self.conn.execute(
            "INSERT INTO board_tasks (id, title, brief, done_when, status, labels, assignee_id, created_by, project, due_on, position, "
            "created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (tid, title[:200], brief.strip(), done_when.strip(), "inbox", json.dumps(sorted(set(labels))), who["id"] if who else None,
             author["id"], project.strip(), due_on, pos, now(), now()))
        self._note(tid, author, "status", f"{author['name']} added this to Inbox")
        activity(self.conn, "board", f"card · {title[:100]}", {"id": tid, "by": author["name"]})
        if status != "inbox":
            self.move(tid, status, by=author["name"])
        return self.get(tid)

    def move(self, tid: str, status: str, by: str | None = None) -> dict:
        if status not in STATUSES:
            raise BoardError(f"status is one of {', '.join(STATUSES)}")
        card, who = self._need_card(tid), self._need_person(by)
        self._may_write(who, card)
        if card["status"] != status:
            self._set(tid, status=status, done_at=now() if status == "done" else None)
            self._note(tid, who, "status", f"{who['name']} moved this to {status.capitalize()}")
        if status == "next" and AGENT_READY in card["labels"]:
            self._dispatch(self.get(tid), who)
        return self.get(tid)

    def label(self, tid: str, add=(), remove=(), by: str | None = None) -> dict:
        card, who = self._need_card(tid), self._need_person(by)
        self._may_write(who, card)
        labels = (set(card["labels"]) | set(add)) - set(remove)
        self._set(tid, labels=json.dumps(sorted(labels)))
        if AGENT_READY in set(add) and card["status"] == "next":      # tagging a card already in Next is the go signal too
            self._dispatch(self.get(tid), who)
        return self.get(tid)

    def assign(self, tid: str, person: str | None, by: str | None = None) -> dict:
        card, who = self._need_card(tid), self._need_person(by)
        self._may_write(who, card)
        to = self._need_person(person) if person else None
        self._set(tid, assignee_id=to["id"] if to else None)
        self._note(tid, who, "status", f"{who['name']} assigned this to {to['name'] if to else 'nobody'}")
        return self.get(tid)

    def edit(self, tid: str, by: str | None = None, **fields) -> dict:
        card, who = self._need_card(tid), self._need_person(by)
        self._may_write(who, card)
        keep = {k: str(v).strip() for k, v in fields.items() if k in ("title", "brief", "done_when", "project", "due_on") and v is not None}
        if keep:
            self._set(tid, **keep)
        return self.get(tid)

    def comment(self, tid: str, body: str, by: str | None = None, kind: str = "comment") -> dict:
        """A comment is the collaboration loop: yours on a card whose run is waiting answers it; on a finished run it
        revises the report from the same evidence. Nobody re-explains the task."""
        card, who = self._need_card(tid), self._need_person(by)
        if who["role"] == "viewer":
            raise Forbidden("viewers can read the board, not write to it")
        body = body.strip()
        if not body:
            raise BoardError("empty comment")
        self._note(tid, who, kind, body)
        run = card["run_id"] and self.svc.db.conn.execute("SELECT status FROM runs WHERE id=?", (card["run_id"],)).fetchone()
        if kind == "comment" and run and who["role"] == "owner":
            from ..runtime import scheduler
            try:
                if run[0] in ("done", "failed"):
                    scheduler.revise_run(self.svc, card["run_id"], body)
                elif run[0] in ("blocked", "awaiting_input"):
                    scheduler.answer_task(self.svc, card["run_id"], body)
                self.sync_run(card["run_id"])
            except (LookupError, ValueError) as exc:
                self._note(tid, None, "system", f"Couldn't pass that to the run: {exc}")
        return self.get(tid)

    def claim(self, agent: str) -> dict | None:
        """An external AI takes its oldest Next + agent-ready card (→ Doing). None when nothing is waiting for it."""
        me = self._need_person(agent)
        if me["kind"] != "agent":
            raise BoardError(f"{me['name']} is not an agent")
        for c in self.list(status="next"):
            if AGENT_READY in c["labels"] and c["assignee_id"] == me["id"] and not c["run_id"]:
                n = self.conn.execute("UPDATE board_tasks SET status='doing', updated_at=? WHERE id=? AND status='next'",
                                      (now(), c["id"])).rowcount
                if n:
                    self._note(c["id"], me, "status", f"{me['name']} picked this up")
                    return self.get(c["id"])
        return None

    def share_text(self, tid: str) -> str:
        """What you'd send a person about a card (nothing is sent by KBOS)."""
        c = self._need_card(tid)
        lines = [c["title"]]
        if c["brief"]:
            lines += ["", c["brief"]]
        if c["done_when"]:
            lines += ["", f"Done when: {c['done_when']}"]
        if c["due_on"]:
            lines.append(f"Due: {c['due_on']}")
        return "\n".join(lines)

    # ---------------- runs ----------------

    def spec_for(self, card: dict) -> str:
        """A card → a run spec. A brief that is already a spec (starts with `#`) is used as is; otherwise prose is the
        objective, bullets are the questions, bullets under a `Constraints:` line are the constraints."""
        brief = card["brief"].strip()
        if brief.startswith("#"):
            spec = brief
            if card["done_when"] and "**Done when:**" not in spec:
                spec = re.sub(r"^(#.*)$", lambda m: f"{m[1]}\n\n**Done when:** {card['done_when']}", spec, count=1, flags=re.M)
            return spec
        prose, questions, constraints = [], [], []
        into = questions
        for line in brief.splitlines():
            s = line.strip()
            if re.fullmatch(r"constraints?:?", s, re.I):
                into = constraints
            elif s.startswith(("-", "*")):
                into.append(s[1:].strip())
            elif s:
                prose.append(s)
        lines = [f"# {card['title']}", "", f"**Objective:** {' '.join(prose) or card['title']}", "", "**Deliverable:** report", ""]
        if card["done_when"]:
            lines += [f"**Done when:** {card['done_when']}", ""]
        lines += ["## Research questions"] + [f"- {q}" for q in (questions or [card["title"]])]
        if constraints:
            lines += ["", "## Constraints"] + [f"- {c}" for c in constraints]
        return "\n".join(lines) + "\n"

    def _dispatch(self, card: dict, who: dict) -> None:
        from ..runtime import scheduler
        from ..runtime.schemas import delegatable
        if card["run_id"]:
            self._note(card["id"], None, "system", f"This card already has run {card['run_id']}: comment on it to revise.")
            return
        assignee = self.person(card["assignee_id"]) if card["assignee_id"] else None
        if assignee and assignee["kind"] == "human":
            return                                       # a person does this one; agent-ready doesn't apply
        if assignee and not assignee["persona"]:
            self._note(card["id"], None, "system", f"Waiting for {assignee['name']} to pick this up (MCP board_claim).")
            return
        owner = self.owner()
        if who["role"] != "owner" and not (who["kind"] == "agent" and self.svc.settings.board.agents_may_dispatch):
            self._set(card["id"], status="waiting", labels=json.dumps(sorted(set(card["labels"]) | {waiting_on(owner["name"])})))
            self._note(card["id"], None, "system", f"Only {owner['name']} starts agents: move it to Next again to start it.")
            return
        spec = self.spec_for(card)
        missing = delegatable(spec)
        if not card["brief"].strip().startswith("#"):     # say it in the card's terms, not the spec's
            missing = [CARD_TERMS.get(m.split(":")[0], m) for m in missing]
        if missing:
            self._set(card["id"], status="waiting", labels=json.dumps(sorted(set(card["labels"]) | {waiting_on(owner["name"])})))
            self._note(card["id"], None, "system", "Not ready for an agent yet. Missing:\n"
                       + "\n".join(f"{i}. {m}" for i, m in enumerate(missing, 1)) + "\nEdit the card, then move it to Next again.")
            return
        # claim the card before creating the run, so two moves at once can't start two runs
        if not self.conn.execute("UPDATE board_tasks SET run_id=? WHERE id=? AND run_id IS NULL", (f"pending:{card['id']}", card["id"])).rowcount:
            return
        persona = assignee["persona"] if assignee else self.svc.settings.board.default_agent
        run = scheduler.create_run(self.svc, goal=card["title"], spec=spec, persona=persona, approved=True,
                                   budget_tokens=self.svc.settings.board.budget_tokens or None)
        labels = set(card["labels"]) - {waiting_on(owner["name"])}
        self._set(card["id"], run_id=run["id"], status="doing", labels=json.dumps(sorted(labels)))
        agent = self.person(persona) or {"id": None, "name": persona}
        self._note(card["id"], agent, "status", f"{agent['name']} started on this (run {run['id']})")

    def sync_run(self, run_id: str) -> None:
        """A run changed state → its card follows: done → Done with the result; waiting on you → Waiting; failed → Waiting."""
        c = self.conn.execute("SELECT id FROM board_tasks WHERE run_id=?", (run_id,)).fetchone()
        if not c:
            return
        card = self.get(c[0])
        run = row(self.conn.execute("SELECT status, error, persona FROM runs WHERE id=?", (run_id,)).fetchone())
        if not run:
            return
        owner = self.owner()
        agent = self.person(run["persona"]) or None
        mine = waiting_on(owner["name"])
        if run["status"] == "done" and card["status"] != "done":
            self._set(card["id"], status="done", done_at=now(), labels=json.dumps(sorted(set(card["labels"]) - {mine})))
            self._note(card["id"], agent, "result", self._result(run_id))
        elif run["status"] in ("blocked", "awaiting_input") and card["status"] != "waiting":
            self._set(card["id"], status="waiting", labels=json.dumps(sorted(set(card["labels"]) | {mine})))
            q = self.conn.execute("SELECT message FROM events WHERE run_id=? AND type='question' ORDER BY id DESC LIMIT 1", (run_id,)).fetchone()
            self._note(card["id"], agent, "status", (q[0] if q else "The run needs you.") + " Reply here to answer.")
        elif run["status"] == "failed" and card["status"] != "waiting":
            self._set(card["id"], status="waiting", labels=json.dumps(sorted(set(card["labels"]) | {mine})))
            self._note(card["id"], agent, "status", f"The run failed: {(run['error'] or 'unknown error')[:300]}. Comment to retry with changes.")
        elif run["status"] in ("queued", "running") and card["status"] in ("waiting", "done"):
            self._set(card["id"], status="doing", done_at=None, labels=json.dumps(sorted(set(card["labels"]) - {mine})))

    def _result(self, run_id: str) -> str:
        latest = self.svc.artifacts.latest(run_id, "report")
        if not latest:
            return f"Done (run {run_id})."
        rep = self.svc.artifacts.read_json(latest["id"])
        body = rep.get("markdown", "").split("\n## Sources")[0]
        para = next((p.strip() for p in body.split("\n\n") if p.strip() and not p.strip().startswith("#")), "")
        return f"Done: {rep.get('title', 'Report')} (run {run_id}).\n\n{para[:600]}"

    # ---------------- internals ----------------

    def _need_card(self, tid: str) -> dict:
        c = self.get(tid)
        if not c:
            raise BoardError(f"no card {tid}")
        return c

    def _may_write(self, who: dict, card: dict | None) -> None:
        if who["role"] == "owner" or who["kind"] == "agent":
            return
        if who["role"] == "viewer":
            raise Forbidden("viewers can read the board, not change it")
        if card is not None and who["id"] not in (card["assignee_id"], card["created_by"]):
            raise Forbidden("you can change cards assigned to you or added by you")

    def _set(self, tid: str, **fields) -> None:
        cols = ", ".join(f"{k}=?" for k in fields)
        self.conn.execute(f"UPDATE board_tasks SET {cols}, updated_at=? WHERE id=?", (*fields.values(), now(), tid))

    def _note(self, tid: str, who: dict | None, kind: str, body: str) -> None:
        self.conn.execute("INSERT INTO board_comments (id, task_id, author_id, kind, body, created_at) VALUES (?,?,?,?,?,?)",
                          (new_id("cmt"), tid, who["id"] if who else None, kind, body[:4000], now()))
