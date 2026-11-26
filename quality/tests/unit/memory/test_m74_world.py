"""M74 bug sweep, part B (world, inbox, summary): S1-1, S1-5, S1-7, S1-8, S1-9, S1-10. Stand-in names only."""

from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess

import pytest

from kbos.inbox import save as S
from kbos.memory.reports import owner_summary as O
from kbos.world import email as E
from kbos.world import rollup, transcripts
from kbos.world import workspaces as W


@pytest.fixture()
def svc(tmp_path, monkeypatch):
    from kbos.config import load_settings
    from kbos.services import Services
    monkeypatch.setenv("KBOS_PATHS__DATA_DIR", str(tmp_path / "data"))
    return Services(load_settings())


# S1-1: a hand-edited summary is held at most once a day, not on every sleep tick
def test_s1_1_a_hand_edit_is_held_once_a_day_not_every_tick(svc):
    folder = svc.settings.summary_dir
    path = O.rewrite_if_due(svc)["written"]
    with open(path, "a", encoding="utf-8") as f:
        f.write("- my own note\n")
    state = json.loads((folder / "state.json").read_text(encoding="utf-8"))
    state["last"] = "2000-01-01"                                   # a later day comes round
    (folder / "state.json").write_text(json.dumps(state), encoding="utf-8")
    first = O.rewrite_if_due(svc)
    assert first and first.get("held")
    assert O.rewrite_if_due(svc) is None and O.rewrite_if_due(svc) is None
    assert len(list((folder / "held").iterdir())) == 1
    assert "my own note" in open(path, encoding="utf-8").read()


# S1-5: compact summaries and bash-mode rows are not the user's words
def test_s1_5_compact_summaries_and_bash_blocks_are_not_saved(tmp_path):
    rows = [{"type": "user", "message": {"role": "user", "content": "I prefer tea over coffee."}},
            {"type": "user", "isCompactSummary": True,
             "message": {"role": "user", "content": "This session is being continued. The user prefers Fridays."}},
            {"type": "user", "message": {"role": "user", "content": "<bash-input>cat notes.txt</bash-input>"}},
            {"type": "user", "message": {"role": "user",
                                         "content": "<bash-stdout>tool output line</bash-stdout><bash-stderr>oops</bash-stderr>"}},
            {"type": "user", "message": {"role": "user", "content": "<bash-input>ls</bash-input> and keep this"}}]
    tr = tmp_path / "t.jsonl"
    tr.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
    assert S.user_messages(tr) == ["I prefer tea over coffee.", "and keep this"]


# S1-7: with core.hooksPath set, the hook goes where git runs it, or says it isn't active
def _git(folder, *args):
    return subprocess.run(["git", "-c", "user.email=t@example.com", "-c", "user.name=t", *args], cwd=folder,
                          capture_output=True, text=True)


needs_git = pytest.mark.skipif(not shutil.which("git"), reason="needs git")


@needs_git
def test_s1_7_hook_goes_into_the_configured_hooks_path(tmp_path):
    reg, folder = tmp_path / "ws.json", tmp_path / "proj"
    folder.mkdir()
    _git(folder, "init", "-q")
    _git(folder, "config", "core.hooksPath", ".githooks")
    d = W.add(reg, "proj", folder)
    assert d["hook"] == "added"
    assert W.HOOK_MARK in (folder / ".githooks" / "pre-commit").read_text(encoding="utf-8")
    assert not (folder / ".git" / "hooks" / "pre-commit").exists()
    assert W.add(reg, "proj", folder)["hook"] == "already there"


@needs_git
def test_s1_7_an_existing_hook_in_the_hooks_path_is_kept(tmp_path):
    reg, folder = tmp_path / "ws.json", tmp_path / "proj"
    (folder / ".githooks").mkdir(parents=True)
    _git(folder, "init", "-q")
    _git(folder, "config", "core.hooksPath", ".githooks")
    (folder / ".githooks" / "pre-commit").write_text("#!/bin/sh\necho mine\n", encoding="utf-8")
    assert W.add(reg, "proj", folder)["hook"] == "kept yours"
    assert "mine" in (folder / ".githooks" / "pre-commit").read_text(encoding="utf-8")


@needs_git
def test_s1_7_a_hooks_path_outside_the_folder_is_reported_not_active(tmp_path):
    reg, folder, shared = tmp_path / "ws.json", tmp_path / "proj", tmp_path / "shared-hooks"
    folder.mkdir()
    shared.mkdir()
    _git(folder, "init", "-q")
    _git(folder, "config", "core.hooksPath", shared.as_posix())
    d = W.add(reg, "proj", folder)
    assert d["hook"] == f"not active: core.hooksPath is {shared.as_posix()}"
    assert not (shared / "pre-commit").exists() and not (folder / ".git" / "hooks" / "pre-commit").exists()


# S1-8: a '#' (or '?', '%') in a company folder name keeps the roll-up read-only and finds the real database
@pytest.mark.parametrize("company", ["R&D #2", "100% Labs"])
def test_s1_8_odd_folder_names_stay_read_only(tmp_path, company):
    d = tmp_path / company / "data"
    d.mkdir(parents=True)
    c = sqlite3.connect(d / "kbos.sqlite")
    c.executescript("CREATE TABLE world_people(id TEXT, name TEXT);"
                    "CREATE TABLE world_actions(id, title, direction, due_on, status, person_id);"
                    "INSERT INTO world_actions VALUES('a','send deck','me',NULL,'open',NULL);")
    c.commit()
    c.close()
    before = sorted(p.name for p in tmp_path.rglob("*"))
    out = rollup.owed_all([tmp_path])
    assert out == [{"workspace": company, "actions": [{"title": "send deck", "direction": "me", "due_on": None,
                                                       "person": None}]}]
    assert sorted(p.name for p in tmp_path.rglob("*")) == before        # no stray empty file created


# S1-9: polite closers, refusals and agenda labels are not actions or people
def test_s1_9_closers_refusals_and_labels_are_skipped():
    t = ("Agenda: pricing review\n"
         "Notes: bring the numbers\n"
         "Sam Reyes: Thanks all. Let me know if you have any questions about the deck.\n"
         "Sam Reyes: I will not be able to join on Friday, sorry.\n"
         "Sam Reyes: I won't make the offsite this time around.\n"
         "Ana: I can't promise anything yet but I'll send the contract by Friday.\n")
    spoken = transcripts.lines(t)
    assert {s for s, _ in spoken} == {"Sam Reyes", "Ana"}
    acts = transcripts.actions(spoken, me="Ana")
    assert [a["title"] for a in acts] == ["send the contract by Friday"]


# S1-10: a rule that could never match is refused
@pytest.mark.parametrize("who", ["sam", "@example", "sam@example", "@", "sam@"])
def test_s1_10_rules_that_can_never_match_are_refused(tmp_path, who):
    with pytest.raises(ValueError):
        E.learn(tmp_path / "rules.json", who, "important")


@pytest.mark.parametrize("who", ["sam@example.com", "@example.com", "first.last+tag@mail.example.co.uk"])
def test_s1_10_full_addresses_and_domains_are_accepted(tmp_path, who):
    E.learn(tmp_path / "rules.json", who, "later")
