"""Answers stay inside their sources: semantic floor, names the notes never mention, per-document semantic list,
deterministic answer checks, wiki compile check, forgotten memories, memory rank fusion, .env reload."""

import os
from types import SimpleNamespace

from kbos import config
from kbos.knowledge import _best_per_document, names_in
from kbos.knowledge.answer_checks import check
from kbos.knowledge.search import search
from kbos.wiki.compile import verified


def _item(i, passage, title="Doc"):
    return SimpleNamespace(id=f"S{i}", title=title, heading="", passage=passage)


def test_a_loose_semantic_match_does_not_count_as_covering_the_question(services):
    k = services.knowledge
    k.ingest_text("Gardening", "Tomatoes need full sun and deep watering twice a week.")
    cid = services.db.conn.execute("SELECT id FROM chunks LIMIT 1").fetchone()[0]
    loose = search(services.db.conn, "quarterly revenue forecast", 4, semantic=[(cid, 0.55)])
    assert loose and loose[0].coverage == 0.0 and loose[0].similarity == 0.55
    close = search(services.db.conn, "quarterly revenue forecast", 4, semantic=[(cid, 0.91)])
    assert close[0].coverage == 0.91


def test_names_in_finds_names_but_not_question_words():
    assert names_in("What did we agree with Northwind about the Harbor launch?") == {"northwind", "harbor"}
    assert names_in("How do I reset it?") == set()


def test_a_question_about_a_name_the_notes_never_mention_is_weak(services):
    services.knowledge.ingest_text("Pricing", "The enterprise tier costs 110 per seat per month for every account.")
    packet = services.knowledge.evidence("What does Zephyrine pay for the enterprise tier per seat?")
    assert packet.strong is False and "zephyrine" in packet.weak_reason


def test_semantic_list_keeps_one_passage_per_document(services):
    k = services.knowledge
    k.ingest_text("Long", "\n\n".join(f"# Part {i}\n\n" + ("word " * 300) for i in range(4)))
    k.ingest_text("Short", "A different document entirely.")
    rows = services.db.conn.execute("SELECT id, document_id FROM chunks ORDER BY id").fetchall()
    ranked = [(r[0], 0.9 - n * 0.01) for n, r in enumerate(rows)]
    out = _best_per_document(services.db.conn, ranked, 10)
    assert len(out) == len({r[1] for r in rows})


def test_answer_checks_flag_what_the_sources_dont_say():
    items = [_item(1, "Revenue was 4.2 million in 2025. The team said \"we ship in March\".")]
    answer = ("Revenue was 4.2 million in 2025 [S1]. The team said \"we ship in March\" [S1].\n\n"
              "Margins reached 37% after the Northwind deal, and the board approved it in April.\n\n"
              "They also said \"we will double headcount\" [S9].")
    c = check(answer, items, "How did revenue go?")
    assert c["unknown_citations"] == ["S9"]
    assert c["uncited_paragraphs"] == 1
    assert c["unverified_quotes"] == ["we will double headcount"]
    assert c["unsupported_numbers"] == ["37"]
    clean = check("Revenue was 4.2 million in 2025 [S1].", items)
    assert clean == {"unknown_citations": [], "uncited_paragraphs": 0, "unverified_quotes": [], "unsupported_numbers": []}


def test_wiki_compile_drops_lines_with_figures_no_source_states():
    body = "# Acme\n\nAcme has 40 staff.\nAcme raised 12 million in 2024.\nSee [[Harbor]]."
    kept, dropped = verified(body, "Acme employs 40 people and was founded in 2019.")
    assert "40 staff" in kept and "[[Harbor]]" in kept
    assert dropped == ["Acme raised 12 million in 2024."]


def test_a_forgotten_memory_is_not_relearned_from_conversation(services):
    mem = services.memory
    d = mem.remember("I prefer dark mode in every editor", kind="preference")
    mem.forget(d.memory_id)
    again = mem.observe("I prefer dark mode in every editor")
    assert all(x.action != "accept" for x in again)
    said = mem.remember("I prefer dark mode in every editor", kind="preference")
    assert said.action == "propose" and "forgot this before" in said.reason


def test_memory_recall_fuses_keyword_and_semantic_ranks(services):
    mem = services.memory
    a = mem.remember("Deploys go out on Tuesdays after the standup", kind="fact").memory_id
    b = mem.remember("The release train leaves weekly; ship windows are midweek", kind="fact").memory_id
    from kbos.memory.retrieval.recall import recall
    packet = recall(services.db.conn, "when do deploys go out", semantic=[b, a])
    assert {a, b} <= set(packet.ids) and packet.ids[0] == a        # found by both lists: first


def test_env_changes_apply_without_a_restart(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("KBOS_TEST_PLUGIN_KEY=one\n", encoding="utf-8")
    monkeypatch.setattr(config, "ENV_FILE", env)
    monkeypatch.setattr(config, "_env_file", {"mtime": None, "keys": set()})
    monkeypatch.delenv("KBOS_NO_DOTENV", raising=False)
    monkeypatch.delenv("KBOS_TEST_PLUGIN_KEY", raising=False)
    try:
        assert config.secret("KBOS_TEST_PLUGIN_KEY") == "one"
        env.write_text("KBOS_TEST_PLUGIN_KEY=two\n", encoding="utf-8")
        os.utime(env, (env.stat().st_mtime + 5, env.stat().st_mtime + 5))
        assert config.secret("KBOS_TEST_PLUGIN_KEY") == "two"
        env.write_text("", encoding="utf-8")
        os.utime(env, (env.stat().st_mtime + 10, env.stat().st_mtime + 10))
        assert config.secret("KBOS_TEST_PLUGIN_KEY") == ""
    finally:
        os.environ.pop("KBOS_TEST_PLUGIN_KEY", None)
