"""The vault's ICM layer (wiki/layout.py): a router, one CONTEXT.md per folder, index.md as a short hub over letter
shards, log rotation that loses nothing, and clean titles. Pages never move and the new files are never pages."""

from __future__ import annotations

from pathlib import Path

import pytest

from kbos.wiki import layout


@pytest.fixture
def vault(services, monkeypatch):
    monkeypatch.setattr(layout, "SHARD_MAX", 5)                  # small, so letters split into two-letter shards
    w = services.wiki
    for i in range(12):
        w.write_page(f"Sales idea {i:02d}", "concept", f"Idea {i} for selling.", f"Links to [[Pricing]]. Idea {i}.")
    w.write_page("Pricing", "concept", "How we price.", "The price list.")
    w.write_page("Acme", "entity", "A customer.", "Buys from us; see [[Pricing]].")
    for i in range(3):
        w.log("ingest", f"doc {i}")
    return w


def test_router_contracts_and_hub_are_written_and_are_not_pages(vault):
    before = len(vault.pages())
    r = vault.layout()
    root = vault.root
    assert (root / "AGENTS.md").exists() and (root / "CLAUDE.md").read_text(encoding="utf-8") == "@AGENTS.md\n"
    router = (root / "AGENTS.md").read_text(encoding="utf-8")
    assert "search" in router and "concepts/" in router and len(router.splitlines()) < 50
    ctx = (root / "concepts" / "CONTEXT.md").read_text(encoding="utf-8")
    assert "One job:" in ctx and "[[Pricing]] (13 links)" in ctx                 # most-linked first
    assert len(vault.pages()) == before == r["pages"] == 14                       # CONTEXT.md and shards aren't pages
    hub = (root / "index.md").read_text(encoding="utf-8")
    assert len(hub.splitlines()) < 80 and "concepts/_index/" in hub and "Sales idea" not in hub


def test_shards_split_big_letters_and_hold_every_page(vault):
    vault.layout()
    shard_dir = vault.root / "concepts" / "_index"
    names = sorted(f.stem for f in shard_dir.glob("*.md"))
    assert "sa" in names and "p" in names and "s" not in names                   # 12 "Sales…" > 5 → two letters
    text = "".join(f.read_text(encoding="utf-8") for f in shard_dir.glob("*.md"))
    assert all(f"[[Sales idea {i:02d}]]" in text for i in range(12)) and "[[Pricing]]" in text


def test_log_rotation_keeps_every_entry(vault, monkeypatch):
    monkeypatch.setattr(layout, "LOG_KEEP", 2)
    old = vault.root / "log.md"
    old.write_text(old.read_text(encoding="utf-8") + "\n## [2026-09-03] ingest | September doc\n- detail\n", encoding="utf-8")
    vault.layout()
    vault.layout()                                                                # twice: nothing doubles
    months = {f.stem: f.read_text(encoding="utf-8") for f in (vault.root / "log").glob("*.md")}
    assert "September doc" in months["2026-09"]
    everything = "".join(months.values())
    for i in range(3):
        assert everything.count(f"ingest | doc {i}\n") == 1
    assert len(layout.split_log((vault.root / "log.md").read_text(encoding="utf-8"))[1]) == 2
    assert vault.log_entries(5)[0]["title"] in ("doc 2", "September doc")


def test_layout_twice_changes_nothing(vault):
    vault.layout()
    snap = {f: f.stat().st_mtime_ns for f in vault.root.rglob("*.md")}
    vault.layout()
    assert {f: f.stat().st_mtime_ns for f in vault.root.rglob("*.md")} == snap


def test_titles_are_cleaned_on_write_and_fixed_with_links(vault):
    assert layout.clean_title("# Chat Transcript: Memory\n\n## User\nhi") == "Chat Transcript: Memory"
    assert layout.clean_title("Human\\-Inspired loops") == "Human-Inspired loops"
    assert len(layout.clean_title("word " * 60)) <= 120
    p = vault.write_page("# Pasted chat\n\n## User\nlong text", "source", "A chat.", "Body")
    assert p["title"] == "Pasted chat"
    bad = vault.root / "sources" / "old-bad.md"                                   # a page written before the fix
    bad.write_text("---\ntitle: \"# Old chat\\n\\n## User\\nquestion\"\ntype: source\nsummary: x\n---\n\n# Old chat\n\nBody\n",
                   encoding="utf-8")
    (vault.root / "concepts" / "linker.md").write_text(
        "---\ntitle: Linker\ntype: concept\n---\n\nSee [[# Old chat\n\n## User\nquestion]] and [[Acme]].\n", encoding="utf-8")
    assert [c["new"] for c in vault.fix_titles(dry_run=True)] == ["Old chat"]
    vault.fix_titles()
    assert "title: Old chat" in bad.read_text(encoding="utf-8")
    assert "[[Old chat]] and [[Acme]]" in (vault.root / "concepts" / "linker.md").read_text(encoding="utf-8")
    assert vault.fix_titles(dry_run=True) == [] and vault.find("Old chat")
    odd = vault.root / "sources" / "odd.md"                                       # a backslash in the title
    odd.write_text("---\ntitle: 'C:\\code\\notes \\- draft'\ntype: source\n---\n\n# C:\\code\\notes \\- draft\n\nx\n", encoding="utf-8")
    assert [c["new"] for c in vault.fix_titles()] == ["C:\\code\\notes - draft"]


def test_a_page_named_like_a_system_file_is_moved_not_overwritten(services):
    w = services.wiki
    w.ensure()
    (w.root / "sources").mkdir(exist_ok=True)
    page = w.root / "sources" / "context.md"                                     # written by an older KBOS
    page.write_text("---\ntitle: Context\ntype: source\nsummary: my note about context\n---\n\nMy real note.\n", encoding="utf-8")
    r = w.layout()
    assert r["moved"] and (w.root / "sources" / "context-page.md").read_text(encoding="utf-8").endswith("My real note.\n")
    assert "kbos: system" in (w.root / "sources" / "CONTEXT.md").read_text(encoding="utf-8")
    assert w.read("Context")["body"].strip() == "My real note."
    assert w.write_page("Index", "concept", "s", "b")["path"].endswith("index-page.md")   # never a reserved name again
    assert layout.clean_title("PS E:\\\\> curl") == layout.clean_title(layout.clean_title("PS E:\\\\> curl"))


def test_backup_before_the_first_layout(services):
    from kbos.cli.main import _backup_vault
    w = services.wiki
    w.write_page("Pricing", "concept", "How we price.", "x")
    (w.root / "AGENTS.md").unlink(missing_ok=True)
    dest = _backup_vault(services)
    assert dest and Path(dest, "index.md").exists() and Path(dest, "log.md").exists()
    w.layout()
    assert _backup_vault(services) is None                                         # nothing old left to keep
