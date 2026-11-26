"""M25: the specialist catalog: import an agency-style folder, curate it, and give a worker a specialist's lens."""

from __future__ import annotations

from kbos.runtime import scheduler, specialists as sp
from kbos.runtime.schemas import parse_spec, render_spec
from kbos.runtime.worker import worker_main
from kbos.services import Services
from tests.conftest import make_settings

AGENT = """---
name: {name}
description: {desc}
emoji: 🧪
vibe: Tests things.
---
# {name}

You are {name}. {body}
"""


def _library(root):
    (root / "engineering").mkdir(parents=True)
    (root / "marketing").mkdir()
    (root / "integrations" / "cursor").mkdir(parents=True)
    (root / "engineering" / "a.md").write_text(AGENT.format(name="Backend Architect", desc="Designs APIs and schemas.",
                                                            body="Always draw the data model first."), encoding="utf-8")
    (root / "engineering" / "b.md").write_text(AGENT.format(name="API Tester", desc="Breaks APIs.", body="Try every edge."),
                                               encoding="utf-8")
    (root / "marketing" / "c.md").write_text(AGENT.format(name="Growth Hacker", desc="Finds growth channels.", body="Test cheap."),
                                             encoding="utf-8")
    (root / "integrations" / "cursor" / "d.md").write_text(AGENT.format(name="Converted Copy", desc="x", body="y"), encoding="utf-8")
    (root / "README.md").write_text("# not an agent\n", encoding="utf-8")
    (root / "LICENSE").write_text("MIT", encoding="utf-8")


def test_import_maps_roles_skips_non_agents_and_is_idempotent(tmp_path):
    s = make_settings(tmp_path)
    lib = tmp_path / "lib"
    _library(lib)
    r = sp.import_folder(s, lib)
    assert r["added"] == 3 and r["licence"] == "LICENSE"
    cat = {x["slug"]: x for x in sp.catalog(s)}
    assert cat["backend-architect"]["role"] == "coder" and cat["backend-architect"]["division"] == "engineering"
    assert cat["api-tester"]["role"] == "verifier"          # a tester checks, whatever its division
    assert cat["growth-hacker"]["role"] == "analyst"
    assert "converted-copy" not in cat                       # integrations/ holds generated copies, not agents
    assert "code-reviewer" in cat and cat["code-reviewer"]["source"] == "kbos"   # shipped ones are always there
    assert sp.import_folder(s, lib)["added"] == 0             # nothing new the second time
    assert (s.specialists_dir / "engineering" / "backend-architect.md").exists()


def test_star_role_and_digest(tmp_path):
    s = make_settings(tmp_path)
    lib = tmp_path / "lib"
    _library(lib)
    sp.import_folder(s, lib)
    assert {x["slug"] for x in sp.catalog(s) if x["starred"]} >= {"code-reviewer", "finance-analyst"}   # default stars
    sp.set_star(s, "growth-hacker", True)
    sp.set_star(s, "code-reviewer", False)
    starred = {x["slug"] for x in sp.catalog(s) if x["starred"]}
    assert "growth-hacker" in starred and "code-reviewer" not in starred
    sp.set_role(s, "growth-hacker", "researcher")
    assert sp.get(s, "growth-hacker")["role"] == "researcher" and "Test cheap." in sp.get(s, "@growth-hacker")["body"]
    d = sp.digest(s, "design the schema and API for the backend")
    assert "@backend-architect" in d and "@growth-hacker" in d   # a match, and a star
    assert len(d.splitlines()) <= len([x for x in sp.catalog(s) if x["starred"]]) + sp.DIGEST_MATCHES


def test_lens_is_capped():
    big = {"name": "Big", "emoji": "", "body": "x\n" * 10000}
    assert len(sp.lens(big)) < sp.MAX_LENS_CHARS + 400


def test_crew_line_round_trips_a_specialist():
    md = ("# T\n\n**Objective:** o\n\n**Deliverable:** report\n\n## Research questions\n- q\n\n## Crew\n"
          "- api [coder @backend-architect]: design the API\n- check [analyst] (after: api): review it\n")
    crew = parse_spec(md)["crew"]
    assert crew[0]["specialist"] == "backend-architect" and "specialist" not in crew[1]
    assert "[coder @backend-architect]" in render_spec(parse_spec(md))


async def test_worker_gets_the_lens_with_kbos_rules_after_it(tmp_path):
    s = make_settings(tmp_path)
    svc = Services(s, db_path=tmp_path / "k.sqlite")
    svc.knowledge.ingest_text("Atlas", "# Atlas\n\nThe Atlas ledger API uses Postgres 16.")
    seen = []
    real = svc.provider

    def spy(*a, **k):
        llm = real(*a, **k)
        orig = llm.complete

        async def complete(req):
            seen.append(req.system)
            return await orig(req)
        llm.complete = complete
        return llm
    svc.provider = spy
    spec = ("# Review\n\n**Objective:** review the API\n\n**Deliverable:** report\n\n**Done when:** a review\n\n"
            "## Research questions\n- Is the Atlas ledger API sound?\n\n## Constraints\n- evidence only\n\n## Crew\n"
            "- review [analyst @code-reviewer]: review the Atlas ledger API\n")
    run = scheduler.create_run(svc, "Review the Atlas API", spec=spec, approved=True)
    await worker_main(svc, once=True, poll=0.01, worker_id="t")
    assert scheduler.run_detail(svc, run["id"])["status"] == "done"
    with_lens = [x for x in seen if "Specialist lens: 🔍 Code Reviewer" in x]
    assert with_lens, "the analyst task should carry the code-reviewer lens"
    sys_prompt = with_lens[0]
    assert sys_prompt.index("Specialist lens") < sys_prompt.index("# Your stage contract")   # KBOS rules come after
