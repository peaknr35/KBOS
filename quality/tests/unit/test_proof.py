"""Proof (M57): time saved measured by a person, the same model with vs without KBOS, and the trust ladder that a
review record earns (suggested, never applied)."""

import json

from kbos import onboard as O
from kbos.memory.metamemory import ladder
from kbos.proof import timing
from kbos.services import Services
from tests.conftest import make_settings


def test_time_saved_report_from_measured_cases(services):
    conn = services.db.conn
    for m in (12, 10, 14):
        timing.add(conn, "find the warranty terms", m, "baseline")
    timing.add(conn, "find the warranty terms", 2, "assisted", recurred=False)
    timing.add(conn, "find the warranty terms", 4, "assisted", recurred=True)
    r = timing.report(conn)
    assert r["baseline"]["median_minutes"] == 12 and r["assisted"]["median_minutes"] == 3
    assert r["minutes_saved_per_case"] == 9 and r["percent_faster"] == 75
    assert r["assisted"]["held"] == 1 and r["assisted"]["came_back"] == 1
    assert "9.0 min saved per case (75% faster)" in timing.summary_line(r)


def test_a_timer_runs_from_start_to_agreed_and_counts_the_cost(services):
    conn = services.db.conn
    t = timing.start(conn, "which supplier for copper fittings")
    conn.execute("INSERT INTO events (run_id, type, message, data, created_at) VALUES ('system','usage','x',?,?)",
                 (json.dumps({"cost_usd": 0.0123}), t["started_at"]))
    done = timing.stop(conn, t["id"])
    assert done["minutes"] is not None and done["cost_usd"] == 0.0123
    import pytest
    with pytest.raises(ValueError):
        timing.stop(conn, t["id"])                                         # can't stop twice


def test_time_saved_becomes_measured_proof(services, tmp_path):
    conn = services.db.conn
    folder = tmp_path / "next-yes"
    (folder / "work").mkdir(parents=True)
    (folder / "work" / "harbor-setup.md").write_text("# Work\n\n## What broke\n", encoding="utf-8")
    import pytest
    with pytest.raises(ValueError):
        timing.save(conn, folder, {})                                      # nothing to compare yet
    timing.add(conn, "q", 10, "baseline")
    timing.add(conn, "q", 3, "assisted")
    eid = timing.save(conn, folder, {"org": "Harbor"})
    work = (folder / "work" / "harbor-setup.md").read_text(encoding="utf-8")
    assert "Minutes saved per case | 7.0 (70% faster) | MEASURED" in work and eid in work
    assert eid in (folder / "evidence" / "evidence-log.md").read_text(encoding="utf-8")


async def test_with_vs_without_kbos_on_your_questions(services):
    services.knowledge.ingest_text("Price sheet", "# Prices\nThe weekend callout fee is 180 dollars.", source="note", source_id="p")
    qs = [{"q": "What is the weekend callout fee?", "expect": "180 dollars"}]
    with_kbos, plain = await O.compare(services, qs)
    assert with_kbos[0].sources >= 1 and plain[0].sources == 0           # the plain model never saw your documents
    line = O.compare_line(with_kbos, plain)
    assert "with KBOS" in line and "plain model" in line


def test_the_ladder_levels_change_what_waits(tmp_path):
    def mem(level):
        svc = Services(make_settings(tmp_path / level, memory={"trust_level": level}), db_path=tmp_path / f"{level}.sqlite")
        return svc.memory
    gated, review, auto = mem("gated"), mem("review"), mem("auto")
    assert gated.observe("I live in Lisbon.")[0].action == "propose"
    assert review.observe("I live in Lisbon.")[0].action == "accept"        # new, contradicts nothing: kept
    assert review.observe("I moved to Berlin.")[0].action == "accept"       # your stated change applies (M61)
    assert review.remember("I live in Porto", kind="fact", source=("claude", "mcp")).action == "propose"   # a tool's waits
    assert review.remember("The Harbor app ships in May", kind="fact", source=("claude", "mcp")).action == "propose"
    assert auto.observe("I live in Lisbon.")[0].action == "accept"
    assert auto.observe("I moved to Berlin.")[0].action == "accept"         # auto: your stated change applies


def test_the_ladder_only_suggests_from_your_record(services):
    from kbos.lab.judgments import record
    conn = services.db.conn
    for i in range(20):
        jid = record(conn, "memory_gate", f"I like option {i} for reports", "preference", ref=f"m{i}")
        conn.execute("UPDATE judgments SET outcome=? WHERE id=?", ("right" if i < 19 else "wrong", jid))
    rec = ladder.record(conn)
    assert rec == {"reviewed": 20, "approved": 19, "rejected": 1, "rate": 0.95}
    assert "could move to 'review'" in ladder.suggestion("gated", rec)
    assert ladder.level(services.settings.memory) in ladder.LEVELS          # suggesting never changes the level
    assert "after 20 reviews" in ladder.suggestion("review", {"reviewed": 3, "approved": 3, "rejected": 0, "rate": 1.0})
