"""Importing can't be stalled or blown up by one bad file: alias bombs refused, set-aside files skipped until changed."""

import os
import time

from kbos import knowledge as kn
from kbos.wiki import parse_page


def test_front_matter_with_yaml_aliases_is_refused():
    bomb = "---\na: &a [x, x, x, x]\nb: &b [*a, *a, *a, *a]\nc: [*b, *b, *b, *b]\n---\nbody"
    meta, body = parse_page(bomb)
    assert meta == {} and body.strip() == "body"
    meta, _ = parse_page("---\ntitle: Fine\nsources: [a.md]\n---\nbody")
    assert meta == {"title": "Fine", "sources": ["a.md"]}


def test_large_pdfs_are_skipped_by_size(tmp_path, monkeypatch):
    f = tmp_path / "scan.pdf"
    f.write_bytes(b"%PDF-1.4\n")
    assert kn.indexable(f, tmp_path)
    monkeypatch.setattr(kn, "MAX_BINARY_BYTES", 4)
    assert not kn.indexable(f, tmp_path)


def test_a_quarantined_file_is_skipped_until_it_changes(services, tmp_path):
    k = services.knowledge
    f = tmp_path / "bad.md"
    f.write_text("# hello\n\nworld\n", encoding="utf-8")
    stats = {"files": 0, "unchanged": 0, "errors": []}
    k._quarantine(f, "reading it took over 300 s", stats)
    assert "set aside" in stats["errors"][0]
    assert k._needs_import(f, None, stats) is None and stats["quarantined"] == 1
    later = time.time() + 5
    os.utime(f, (later, later))                                   # edited since: tried again
    assert k._needs_import(f, None, stats) == "main"


def test_a_crashing_reader_sets_the_file_aside(services, tmp_path, monkeypatch):
    from concurrent.futures.process import BrokenProcessPool

    class _Pool:
        def __init__(self, *a, **k):
            pass

        def submit(self, *a, **k):
            class _F:
                def result(self, timeout=None):
                    raise BrokenProcessPool("worker died")
            return _F()

        def shutdown(self, *a, **k):
            pass
    import concurrent.futures
    monkeypatch.setattr(concurrent.futures, "ProcessPoolExecutor", _Pool)
    f = tmp_path / "huge.docx"
    f.write_bytes(b"PK")
    stats = {"files": 0, "unchanged": 0, "errors": [], "chunks": 0}
    services.knowledge._parse_isolated(f, "main", None, stats)
    assert str(f.resolve()) in services.knowledge.quarantined()
    assert "crashed the reader" in stats["errors"][0]
