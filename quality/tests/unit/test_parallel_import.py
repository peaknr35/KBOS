"""Big imports parse files in worker processes; the result must be identical to the serial path."""

from __future__ import annotations

from kbos.services import Services
from tests.conftest import make_settings


def _tree(root):
    for i in range(70):
        d = root / "proj" / f"part{i % 5}"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"note{i}.md").write_text(f"# Note {i}\n\nThe launch plan step {i} uses granite worktops.", encoding="utf-8")
        (d / f"tool{i}.py").write_text(f"def step_{i}():\n    return {i}\n", encoding="utf-8")
    (root / "proj" / "broken.pdf").write_bytes(b"%PDF-1.4 not really a pdf")


def _import(tmp_path, workers: int):
    src = tmp_path / "src"
    _tree(src)
    svc = Services(make_settings(tmp_path, knowledge={"import_workers": workers}), db_path=tmp_path / "k.sqlite")
    stats = svc.knowledge.ingest_path(src)
    docs = svc.db.conn.execute("SELECT title, source, project, collection FROM documents ORDER BY title").fetchall()
    chunks = svc.db.conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
    return stats, [tuple(r) for r in docs], chunks, svc


def test_parallel_import_matches_serial(tmp_path):
    s1, docs1, chunks1, _ = _import(tmp_path / "serial", workers=1)
    s2, docs2, chunks2, svc = _import(tmp_path / "parallel", workers=3)
    assert svc.knowledge.import_workers(141) == 3
    assert docs1 == docs2 and chunks1 == chunks2 and len(docs2) == 140
    for key in ("files", "added", "updated", "unchanged", "chunks"):
        assert s1[key] == s2[key], key
    assert len(s1["errors"]) == len(s2["errors"]) == 1 and "broken.pdf" in s2["errors"][0]
    again = svc.knowledge.ingest_path(tmp_path / "parallel" / "src")      # re-import: nothing opened, nothing changed
    assert again["unchanged"] == 140 and again["added"] == 0


def test_small_imports_stay_in_process(tmp_path):
    svc = Services(make_settings(tmp_path), db_path=tmp_path / "k.sqlite")
    assert svc.knowledge.import_workers(10) == 1
