"""M42: the spec pipeline (constitution → spec → plan → tasks) and the board's task graph."""

import asyncio
import json

import pytest

from kbos.runtime import spec as S


def test_start_writes_only_the_constitution(services):
    m = S.start(services, "A CSV export for the jobs screen", project="Harbor")
    assert m["stages_done"] == ["constitution"] and m["next_stage"] == "spec"
    text = open(f"{m['folder']}/01-constitution.md", encoding="utf-8").read()
    assert "Simplest thing first" in text


def test_all_stages_end_in_a_clean_task_graph(services):
    m = S.start(services, "A CSV export for the jobs screen")
    m = asyncio.run(S.advance(services, m["id"], all_stages=True))
    assert m["stages_done"] == list(S.STAGES)
    keys = [t["key"] for t in m["tasks"]]
    assert keys and len(keys) == len(set(keys))
    for i, t in enumerate(m["tasks"]):
        assert 1 <= t["complexity"] <= 10
        assert set(t["depends_on"]) <= set(keys[:i])          # earlier tasks only: never a cycle


def test_edited_plan_drives_the_fallback_task_list(services):
    m = S.start(services, "x")
    d = m["folder"]
    for stage in ("spec", "plan"):
        open(f"{d}/{S.FILES[stage]}", "w", encoding="utf-8").write("## Steps\n1. Add the column\n2. Write the export\n3. Add a button\n")
    items = S._from_plan(open(f"{d}/03-plan.md", encoding="utf-8").read())
    assert [t["depends_on"] for t in items] == [[], ["t1"], ["t2"]]


def test_complexity_guess_rises_with_scope():
    small = S.complexity_guess({"title": "Fix a typo"})
    big = S.complexity_guess({"title": "Migrate auth", "brief": "Rewrite board/__init__.py, api/auth.py and storage/db.py " * 6,
                              "depends_on": ["a", "b"]})
    assert small < big <= 10


def test_board_refuses_too_big_tasks(services):
    m = S.start(services, "x")
    open(f"{m['folder']}/04-tasks.json", "w", encoding="utf-8").write(json.dumps(
        [{"key": "t1", "title": "Everything", "brief": "", "done_when": "", "depends_on": [], "complexity": 9}]))
    with pytest.raises(S.SpecError, match="split these first"):
        S.to_board(services, m["id"])


def test_cards_wait_for_their_dependencies_then_move_on_their_own(services):
    m = S.start(services, "x")
    open(f"{m['folder']}/04-tasks.json", "w", encoding="utf-8").write(json.dumps([
        {"key": "t1", "title": "Add the column", "brief": "", "done_when": "", "depends_on": [], "complexity": 2},
        {"key": "t2", "title": "Write the export", "brief": "", "done_when": "", "depends_on": ["t1"], "complexity": 4}]))
    a, b = S.to_board(services, m["id"])
    assert a["status"] == "next" and b["status"] == "inbox" and b["depends_on"] == [a["id"]]
    board = services.board
    assert board.next()["id"] == a["id"]
    from kbos.board import BoardError
    with pytest.raises(BoardError, match="blocked by"):                  # blocked: says so, instead of looking moved
        board.move(b["id"], "doing")
    assert board.get(b["id"])["status"] == "inbox"
    board.move(a["id"], "done")
    assert board.get(b["id"])["status"] == "next"                        # unblocked on its own
    assert board.next()["id"] == b["id"]


def test_depending_on_a_missing_card_is_an_error(services):
    from kbos.board import BoardError
    with pytest.raises(BoardError):
        services.board.add("x", depends_on=["card_nope"])


def test_long_and_forward_dependency_keys_survive_cleaning():
    items = S._clean([
        {"key": "write-the-export-function-for-csv", "title": "Export", "depends_on": ["setup-database-schema-migration"]},
        {"key": "setup-database-schema-migration", "title": "Schema"},
        {"key": "a", "title": "A", "depends_on": ["b"]},
        {"key": "b", "title": "B", "depends_on": ["a"]},                  # a cycle: one edge is dropped, never both kept
    ])
    by = {t["title"]: t for t in items}
    assert by["Export"]["depends_on"] == [by["Schema"]["key"]]          # forward reference, translated to the cleaned key
    assert not (by["A"]["depends_on"] and by["B"]["depends_on"])


def test_a_hand_edited_task_file_is_rechecked(services):
    m = S.start(services, "x")
    open(f"{m['folder']}/04-tasks.json", "w", encoding="utf-8").write(json.dumps([
        {"key": "t2", "title": "Second", "depends_on": ["t1"]},          # no brief/done_when, and depends on a later task
        {"key": "t1", "title": "First"}]))
    first, second = sorted(S.to_board(services, m["id"]), key=lambda c: c["title"])
    assert second["title"] == "Second" and second["depends_on"] == [first["id"]] and second["status"] == "inbox"
    assert first["status"] == "next"


def test_claim_and_waiting_respect_the_graph(services):
    b = services.board
    a = b.add("A")
    c = b.add("C", depends_on=[a["id"]])
    b.move(c["id"], "waiting")
    b.move(a["id"], "done")
    assert b.get(c["id"])["status"] == "next"                           # a Waiting card unblocks too
    b.move(a["id"], "doing")                                            # the dependency reopened
    from kbos.board import BoardError
    with pytest.raises(BoardError):
        b.move(c["id"], "next")
