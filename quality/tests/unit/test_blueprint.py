"""The business blueprint team (M36): decisions.md becomes draft decisions you confirm (never decided ones), its
open questions become unknowns tied to those drafts, and importing twice adds nothing."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from kbos.memory.semantic import unknowns as U
from kbos.paths import TEAMS_DIR
from kbos.runtime.blueprint import BlueprintError, import_run, parse

DECISIONS_MD = """# Decisions

## D1: One application and one database
Choice: A single web app with SQLite.
Why: One owner, under 50 quotes a week.
Trade-off: Slow imports hold a request.
Revisit when: more than 5 staff quote at once.

## D2 - Quotes are versioned, never edited
- **Choice:** Each change makes a new quote version.
- **Why:** Customers dispute old prices.
- **Trade-off:** More rows.
- **Revisit when:** storage passes 1 GB.

## Open questions
- Do customers accept quotes by email or on a page? (affects D1)
- Must old versions be visible to customers? (affects D2)
- Who signs off a discount over 20%? (affects D9)
"""


def _run(services, md: str, run_id: str = "run_bp1") -> str:
    d = Path(services.settings.data_dir) / "runs" / run_id / "files"
    d.mkdir(parents=True, exist_ok=True)
    (d / "decisions.md").write_text(md, encoding="utf-8")
    return run_id


def test_parse_reads_both_section_styles():
    p = parse(DECISIONS_MD)
    assert [d["key"] for d in p["decisions"]] == ["D1", "D2"]
    assert p["decisions"][1]["choice"] == "Each change makes a new quote version."
    assert p["decisions"][0]["revisit"] == "more than 5 staff quote at once."
    assert [q["affects"] for q in p["questions"]] == ["D1", "D2", "D9"]


def test_import_makes_drafts_and_unknowns_once(services):
    rid = _run(services, DECISIONS_MD)
    r = import_run(services, rid)
    assert len(r["decisions"]) == 2 and all(d["status"] == "open" and d["decided_by"] == "kbos" for d in r["decisions"])
    assert r["decisions"][0]["flips_if"] == ["more than 5 staff quote at once."]
    assert len(r["unknowns"]) == 2 and all(u["decision_id"] for u in r["unknowns"])
    assert r["skipped"] == ["Who signs off a discount over 20%? (no D9 in decisions.md)"]
    again = import_run(services, rid)
    assert again["decisions"] == [] and again["unknowns"] == []
    assert len(U.listing(services.db.conn, limit=50)) == 2


def test_import_refuses_what_it_cant_use(services):
    with pytest.raises(BlueprintError, match="no decisions.md"):
        import_run(services, "run_missing")
    with pytest.raises(BlueprintError, match="run id"):
        import_run(services, "../etc")
    with pytest.raises(BlueprintError, match="no '## D1"):
        import_run(services, _run(services, "# Decisions\n\nNothing yet.", "run_empty"))


def test_the_shipped_team_owes_the_blueprint_files():
    team = yaml.safe_load((TEAMS_DIR / "business-blueprint.yaml").read_text(encoding="utf-8"))
    owed = [o for s in team["seats"] for o in s["outputs"]]
    assert owed == ["intake.md", "problem.md", "workflows.md", "architecture.md", "data-model.md", "review.md",
                    "decisions.md", "slices.md"]
    assert [s["label"] for s in team["seats"]] == ["intake", "problem", "designs", "critic", "slices"]
    assert all(s.get("after") for s in team["seats"][1:])                       # each seat waits for the one before
