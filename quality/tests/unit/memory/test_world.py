"""The people in your work (M73 part 2): one dictionary, one gate, commitments as actions, and companies kept apart.
Stand-in names only."""

from __future__ import annotations

import ast
import sqlite3
import re
from pathlib import Path

import pytest

from kbos.guard import decide
from kbos.storage.db import Database, migrate, now
from kbos.world import Ambiguous, World, rollup
from kbos.world import vocab as V

ROOT = Path(__file__).resolve().parents[4]
WORLD = ROOT / "app" / "src" / "kbos" / "world"
MIGRATIONS = ROOT / "app" / "src" / "kbos" / "storage" / "migrations"


def _db(path: Path) -> Database:
    db = Database(path)
    migrate(db.conn)
    return db


@pytest.fixture()
def w(tmp_path):
    return World(_db(tmp_path / "kbos.sqlite").conn)


# ---------------- one dictionary ----------------
def test_every_check_in_the_migrations_matches_the_dictionary():
    """The latest CHECK list for each world column equals vocab.py: change one without the other and this fails."""
    seen: dict[str, tuple] = {}
    for f in sorted(MIGRATIONS.glob("*.sql")):
        table = None
        for line in f.read_text(encoding="utf-8").splitlines():
            m = re.match(r"\s*CREATE TABLE IF NOT EXISTS (world_\w+)", line)
            table = m.group(1) if m else table
            c = re.search(r"CHECK \((\w+) IN \(([^)]*)\)\)", line)
            if table and c:
                seen[f"{table}.{c.group(1)}"] = tuple(v.strip().strip("'") for v in c.group(2).split(","))
    assert seen == {k: tuple(v) for k, v in V.CHECKS.items()}


def test_world_code_never_types_a_dictionary_value_by_hand():
    values = set(V.ACTION_STATUSES + V.PROPOSAL_STATUSES + V.PROPOSAL_KINDS + V.SOURCES + V.ACTION_DIRECTIONS)
    hits = []
    for f in WORLD.glob("*.py"):
        if f.name == "vocab.py":
            continue
        for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Constant) and node.value in values:
                hits.append(f"{f.name}:{node.lineno} {node.value!r}")
    assert not hits, "import these from world/vocab.py: " + ", ".join(hits)


def test_the_database_refuses_a_value_outside_the_dictionary(w):
    with pytest.raises(sqlite3.IntegrityError):
        w.conn.execute("INSERT INTO world_actions(id, title, status, created_at) VALUES ('x', 'y', 'maybe', ?)", (now(),))


# ---------------- one gate ----------------
def test_the_owner_writes_directly_and_names_resolve(w):
    pid = w.write("new_person", {"name": "Sam Rivera", "org": "Harbor Co", "aliases": ["Sam"],
                                 "emails": ["sam@example.com"]}).id
    assert [p["id"] for p in w.resolve("sam")] == [pid]
    assert w.resolve("sam@example.com")[0]["org"] == "Harbor Co"
    assert w.proposals() == []


def test_anything_not_from_the_owner_is_only_a_proposal(w):
    r = w.write("new_person", {"name": "Lee Park"}, source="email", source_ref="msg_1")
    assert r.id is None and r.proposal and w.people() == []
    rid = w.accept(r.proposal)
    assert w.person(rid)["name"] == "Lee Park" and w.proposals() == []
    r2 = w.write("new_action", {"title": "send the quote", "person": "Lee Park"}, source="ai")
    w.reject(r2.proposal)
    assert w.actions() == []


def test_a_possible_duplicate_is_flagged_never_merged(w):
    w.write("new_person", {"name": "Sam Rivera", "aliases": ["Sam"]})
    r = w.write("new_person", {"name": "Sam"}, source="calendar")
    assert "possible duplicate" in r.why and len(w.people()) == 1


def test_two_matches_ask_which_one(w):
    w.write("new_person", {"name": "Alex Kim", "org": "Harbor Co", "aliases": ["Alex"]})
    w.write("new_person", {"name": "Alex Moreno", "org": "Northwind", "aliases": ["Alex"]})
    with pytest.raises(Ambiguous) as e:
        w.one("Alex")
    assert "which one" in str(e.value) and len(e.value.people) == 2
    with pytest.raises(Ambiguous):
        w.write("new_action", {"title": "call back", "person": "Alex"})


def test_merge_moves_everything_and_keeps_the_old_name(w):
    a = w.write("new_person", {"name": "Samantha Rivera"}).id
    b = w.write("new_person", {"name": "Sam R"}).id
    w.write("new_action", {"title": "invoice", "person": b, "direction": "them"})
    w.write("same_person", {"keep": a, "merge": b})
    assert [x["person_id"] for x in w.actions()] == [a]
    assert "Sam R" in w.person(a)["aliases"] and len(w.people()) == 1


def test_owed_both_ways_and_closing(w):
    w.write("new_action", {"title": "send the deck", "person": "Jo Lane", "due_on": "2026-11-20"})
    aid = w.write("new_action", {"title": "pay the invoice", "person": "Jo Lane", "direction": "them"}).id
    assert {x["direction"] for x in w.actions()} == {"me", "them"}
    w.close(aid)
    assert [x["title"] for x in w.actions()] == ["send the deck"]


# ---------------- commitments become actions ----------------
def test_a_commitment_with_a_due_date_is_one_action(w):
    t = now()
    w.conn.execute("INSERT INTO memories(id, kind, content, norm, status, created_at, updated_at, due_on) "
                   "VALUES ('m1','commitment','send Jo the plan','send jo the plan','active',?,?,'2026-11-15')", (t, t))
    assert w.sync_commitments()["added"] == 1 and w.sync_commitments()["added"] == 0
    w.conn.execute("UPDATE memories SET status='closed' WHERE id='m1'")
    assert w.sync_commitments()["closed"] == 1 and w.actions() == []


# ---------------- companies kept apart ----------------
def test_two_companies_with_the_same_name_never_mix(tmp_path):
    clients = tmp_path / "clients"
    for company, task in (("harbor", "send the harbor quote"), ("northwind", "review the northwind contract")):
        folder = clients / company / "data" / "kbos"
        folder.mkdir(parents=True)
        world = World(_db(folder / "kbos.sqlite").conn)
        world.write("new_person", {"name": "Sam Rivera"})
        world.write("new_action", {"title": task, "person": "Sam Rivera"})
        assert [a["title"] for a in world.actions()] == [task]        # each sees only its own
    rows = rollup.owed_all([clients])
    assert [r["workspace"] for r in rows] == ["harbor", "northwind"]
    assert [len(r["actions"]) for r in rows] == [1, 1]                   # listed side by side, not merged


def test_the_roll_up_is_blocked_from_inside_a_company():
    cmd = {"tool_name": "Bash", "tool_input": {"command": "kbos owed --all"}, "cwd": "E:/clients/harbor"}
    assert "owner" in (decide(cmd, "E:/KBOS", ["E:/clients"]) or "")
    cmd["cwd"] = "E:/"
    assert decide(cmd, "E:/KBOS", ["E:/clients"]) is None


def test_logging_contact_shows_the_last_one(w):
    w.write("new_person", {"name": "Jo Lane"})
    w.log("Jo Lane", "talked about the renewal", kind="call", when="2026-11-02")
    w.write("new_meeting", {"title": "quarterly review", "held_on": "2026-11-09", "people": ["Jo Lane"]})
    last = w.last_contact(w.one("Jo Lane")["id"])
    assert last["at"] == "2026-11-09" and last["summary"] == "quarterly review"
    with pytest.raises(ValueError):
        w.log("Jo Lane", "x", kind="telepathy")


def test_no_ai_tool_can_reach_the_roll_up():
    """The cross-company view is the owner's: nothing the MCP server or the API serves imports it."""
    for folder in ("mcp", "api"):
        for f in (ROOT / "app" / "src" / "kbos" / folder).rglob("*.py"):
            assert "rollup" not in f.read_text(encoding="utf-8"), f


# ---------------- part 3: the dossier ----------------
from kbos.world.dossier import COVERS, EXCUSED, dossier, render  # noqa: E402


def test_the_dossier_gathers_everything_linked(w):
    t = now()
    w.write("new_person", {"name": "Sam Rivera", "org": "Harbor Co", "aliases": ["Sam"], "emails": ["sam@example.com"]})
    w.write("new_action", {"title": "send the quote", "person": "Sam", "due_on": "2026-11-20"})
    w.write("new_action", {"title": "sign the order", "person": "Sam", "direction": "them"})
    w.write("new_meeting", {"title": "kickoff", "held_on": "2026-11-03", "people": ["Sam"]})
    w.log("Sam", "called about pricing", kind="call", when="2026-11-05")
    w.conn.execute("INSERT INTO memories(id, kind, content, norm, status, created_at, updated_at) VALUES "
                   "('m9','fact','Sam Rivera prefers email to calls','x','active',?,?)", (t, t))
    w.conn.execute("INSERT INTO memories_fts(id, content, subject) VALUES ('m9','Sam Rivera prefers email to calls','')")
    w.conn.execute("INSERT INTO memory_sources(memory_id, source_type, source_id, excerpt, created_at) "
                   "VALUES ('m9','user','u1','I said so',?)", (t,))
    d = dossier(w, "Sam")
    assert d["person"]["org"] == "Harbor Co" and d["aliases"] == ["Sam"]
    assert [a["title"] for a in d["actions"]["you_owe"]] == ["send the quote"]
    assert [a["title"] for a in d["actions"]["they_owe"]] == ["sign the order"]
    assert d["meetings"][0]["title"] == "kickoff" and d["last_contact"]["at"] == "2026-11-05"
    assert d["memories"][0]["source"] == "user"
    text = render(d)
    assert "they owe you: sign the order" in text and "from user" in text


def test_an_ambiguous_name_never_gets_a_dossier(w):
    w.write("new_person", {"name": "Alex Kim", "aliases": ["Alex"]})
    w.write("new_person", {"name": "Alex Moreno", "aliases": ["Alex"]})
    with pytest.raises(Ambiguous):
        dossier(w, "Alex")


def test_every_table_linked_to_a_person_is_in_the_dossier_or_excused(w):
    """The linkage check: add a table with a person_id and forget the dossier, and this fails."""
    linked = set()
    for (table,) in w.conn.execute("SELECT name FROM sqlite_master WHERE type='table'"):
        for fk in w.conn.execute(f"PRAGMA foreign_key_list({table})"):
            if fk["table"] == "world_people":
                linked.add(table)
    assert linked == set(COVERS) | set(EXCUSED)


def test_planted_a_new_linked_table_fails_the_linkage_check(w):
    w.conn.execute("CREATE TABLE world_gifts (person_id TEXT REFERENCES world_people(id))")
    with pytest.raises(AssertionError):
        test_every_table_linked_to_a_person_is_in_the_dossier_or_excused(w)


def test_each_workspace_dossier_shows_only_its_own(tmp_path):
    seen = []
    for company, task in (("harbor", "harbor quote"), ("northwind", "northwind contract")):
        world = World(_db(tmp_path / company / "kbos.sqlite").conn)
        world.write("new_action", {"title": task, "person": "Sam Rivera"})
        seen.append([a["title"] for a in dossier(world, "Sam Rivera")["actions"]["you_owe"]])
    assert seen == [["harbor quote"], ["northwind contract"]]
