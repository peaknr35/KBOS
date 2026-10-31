"""Seeding memory from a Claude memory export and a Perplexity data export (synthetic fixtures, no real data)."""

from __future__ import annotations

import json

from kbos.memory.semantic.importers import detect, run_import


def _claude(tmp_path):
    root = tmp_path / "claude-memory-x" / "claude-memory-x"
    (root / "areas").mkdir(parents=True)
    (root / "preferences.md").write_text('---\nname: "preferences"\n---\n\n- Prefers comprehensive, immediately actionable outputs\n', encoding="utf-8")
    (root / "areas" / "codsee.md").write_text('---\nname: "codsee"\n---\n\n- Building CODSEE: packs a repo into one AI-friendly file\n'
                                              "- Related to [[repo-reverse]] but distinct\n", encoding="utf-8")
    return tmp_path / "claude-memory-x"


def _perplexity(tmp_path):
    from openpyxl import Workbook
    d = tmp_path / "personal data held by Perplexity.ai"
    d.mkdir()
    wb = Workbook()
    ws = wb.active
    ws.title = "Memory"
    ws.append(["USER_ID", "MEMORY_KEY", "MEMORY_VALUE", "FIRST_CREATED_AT", "LAST_UPDATED_AT"])
    ws.append(["u1", "k1", "Works at Acme Motors in Springfield on the assembly line", "2025", "2025"])
    ws.append(["u1", "k2", "Prefers comprehensive, immediately actionable outputs", "2025", "2025"])
    s = wb.create_sheet("AI Assistant Settings")
    s.append(["ID", "USER_ID", "BIO", "OCCUPATION", "DATE_OF_BIRTH", "GENDER", "LOCATION_LAT", "LOCATION_CITY", "ANSWER_STYLING_PREFERENCES"])
    s.append(["1", "u1", "Builder of AI tools", "Line associate", "1999-01-01", "x", "40.12", "Springfield", "Bullets, then details"])
    a = wb.create_sheet("Account Information")
    a.append(["NAME", "EMAIL"])
    a.append(["Someone", "someone@example.com"])
    wb.save(d / "user-data-1.xlsx")
    (d / "conversations-1.json").write_text(json.dumps({"conversations": [{"context_uuid": "c1", "context_title": "Ledger choice",
        "created_at": "2025-01-02T10:00:00", "updated_at": "2025-01-02T10:05:00", "mode": "COPILOT", "entries": [
            {"query": "We decided to use Postgres for the ledger. What indexes should I add?", "answer": "Add an index on account_id."},
            {"query": "what is a b-tree?", "answer": "A balanced tree."}]}]}), encoding="utf-8")
    return d


def test_claude_export_becomes_trusted_medium_memories_with_projects(services, tmp_path):
    folder = _claude(tmp_path)
    assert detect(folder) == "claude"
    assert run_import(services, folder, dry_run=True)["memories_found"] == 3
    r = run_import(services, folder)
    assert r["memories"]["accept"] == 3
    mems = {m["content"]: m for m in services.memory.list()}
    assert mems["Prefers comprehensive, immediately actionable outputs"]["kind"] == "preference"
    codsee = mems["Building CODSEE: packs a repo into one AI-friendly file"]
    assert codsee["trust"] == "medium" and codsee["project"] == "codsee"
    assert "Related to repo reverse but distinct" in mems                      # [[links]] cleaned
    again = run_import(services, folder)
    assert again["memories"].get("accept", 0) == 0 and again["memories"]["duplicate"] == 3   # re-run is safe


def test_perplexity_export_keeps_the_full_profile_and_indexes_threads(services, tmp_path):
    run_import(services, _claude(tmp_path))
    folder = _perplexity(tmp_path)
    assert detect(folder) == "perplexity"
    r = run_import(services, folder)
    text = " ".join(m["content"] for m in services.memory.list())
    assert "Acme Motors" in text and "I live in Springfield" in text and "Answer style I prefer: Bullets, then details" in text
    for personal in ("1999-01-01", "40.12", "someone@example.com"):           # the owner chose to keep their full profile
        assert personal in text
    assert "u1" not in text                                                    # internal account ids stay out
    dup = [m for m in services.memory.list() if m["content"].startswith("Prefers comprehensive")]
    assert len(dup) == 1 and len(services.memory.get(dup[0]["id"])["sources"]) == 2   # same fact from both: one memory, 2 sources
    assert r["threads_found"] == 1 and r["learned_from_questions"] >= 1         # "We decided to use Postgres…" from YOUR question
    hit = services.knowledge.search("ledger indexes account_id")[0]
    assert hit.title == "Ledger choice" and hit.project == "Perplexity history"
