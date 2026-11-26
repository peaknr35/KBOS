"""ICM on ingest (M75): every ingested folder gets an ICM map, documents carry their role, and files move only on the
owner's word, one folder group at a time, with an undo. Built on a deliberately messy folder of stand-in files."""

from __future__ import annotations

import json
import subprocess
import shutil
from pathlib import Path

import pytest

from kbos.knowledge import icm


def _messy(root: Path) -> Path:
    files = {
        "README.md": "# Harbor Bakery\n\nOrders, recipes and suppliers for the bakery.\n",
        "brand-guidelines.md": "Colours and tone for every flyer.\n",
        "pricing-spec.md": "How we price a wedding cake.\n",
        "notes.md": "Met the flour supplier on Monday.\n",
        "notes - Copy.md": "Met the flour supplier on Monday, draft.\n",
        "recipes/sourdough.md": "Flour, water, salt, time.\n",
        "recipes/sourdough (1).md": "Flour, water, salt, more time.\n",
        "recipes/CONTEXT.md": "# recipes\n\n## Purpose\nEvery recipe we bake, one file each.\n",
        "templates/invoice-template.md": "Invoice no. __\n",
        "old/2019-menu.md": "Menu from 2019.\n",
        "orders/november.md": "12 cakes, 40 loaves.\n",
        "orders/november-dup.md": "12 cakes, 40 loaves.\n",                 # same bytes as november.md: a duplicate
    }
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    return root


@pytest.fixture()
def svc(tmp_path, monkeypatch):
    from kbos.config import load_settings
    from kbos.services import Services
    monkeypatch.setenv("KBOS_PATHS__DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("KBOS_JUDGE__ENABLED", "false")
    return Services(load_settings())


def test_roles_follow_the_icm_rules(tmp_path):
    root = tmp_path / "bakery"
    root.mkdir()
    cases = {"README.md": "catalog", "recipes/CONTEXT.md": "contract", "pricing-spec.md": "contract",
             "brand-guidelines.md": "factory", "templates/invoice-template.md": "factory", "notes.md": "product",
             "notes - Copy.md": "dead", "recipes/sourdough (1).md": "dead", "old/2019-menu.md": "dead"}
    for rel, role in cases.items():
        assert icm.classify(root / rel, root)[0] == role, rel


def test_ingest_builds_the_map_and_labels_documents(svc, tmp_path):
    root = _messy(tmp_path / "bakery")
    stats = svc.knowledge.ingest_path(root)
    info = stats["icm"]
    assert "error" not in info and info["labelled"] > 0
    m = icm.load(svc.settings.icm_dir, "bakery")
    assert m["roles"]["catalog"] >= 1 and m["roles"]["dead"] >= 3
    recipes = next(f for f in m["folders"] if f["path"] == "recipes")
    assert recipes["has_contract"] and recipes["purpose"] == "Every recipe we bake, one file each."
    out = Path(info["map"])
    assert (out / "router.md").is_file() and (out / "folders" / "recipes" / "CONTEXT.md").is_file()
    meta = json.loads(svc.db.conn.execute("SELECT metadata FROM documents WHERE location LIKE ?",
                                          ("%pricing-spec.md",)).fetchone()[0])
    assert meta["icm_role"] == "contract"
    assert not (root / "CONTEXT.md").exists() and (root / "notes - Copy.md").exists()   # the owner's folder is untouched


def test_a_broken_map_never_fails_the_ingest(svc, tmp_path, monkeypatch):
    root = _messy(tmp_path / "bakery")
    monkeypatch.setattr(icm, "build", lambda *a, **k: 1 / 0)
    stats = svc.knowledge.ingest_path(root)
    assert stats["added"] > 0 and "ZeroDivisionError" in stats["icm"]["error"]


def test_the_plan_is_conservative(svc, tmp_path):
    root = _messy(tmp_path / "bakery")
    svc.knowledge.ingest_path(root)
    moves = icm.plan_moves(icm.load(svc.settings.icm_dir, "bakery"))
    by_from = {mv["from"]: mv["to"] for mv in moves}
    assert by_from["notes - Copy.md"].startswith("_archive/")
    assert by_from["recipes/sourdough (1).md"].startswith("_archive/")
    assert by_from["brand-guidelines.md"] == "references/brand-guidelines.md"
    assert any(t.startswith("_archive/duplicates/") for t in by_from.values())
    assert "notes.md" not in by_from and "old/2019-menu.md" not in by_from   # work and already-archived stay put


@pytest.mark.skipif(not shutil.which("git"), reason="needs git")
def test_nothing_inside_a_git_repository_moves(svc, tmp_path):
    root = _messy(tmp_path / "bakery")
    subprocess.run(["git", "init", "-q"], cwd=root / "recipes", check=True)
    svc.knowledge.ingest_path(root)
    moves = icm.plan_moves(icm.load(svc.settings.icm_dir, "bakery"))
    assert not any(mv["from"].startswith("recipes/") for mv in moves)


def test_apply_moves_one_folder_and_undo_restores_it(svc, tmp_path):
    root = _messy(tmp_path / "bakery")
    svc.knowledge.ingest_path(root)
    m = icm.load(svc.settings.icm_dir, "bakery")
    moves = icm.plan_moves(m)
    undo_dir = svc.settings.icm_dir / icm.slug(Path(m["root"]))
    r = icm.apply(m, moves, "recipes", undo_dir)
    assert [mv["from"] for mv in r["moved"]] == ["recipes/sourdough (1).md"]
    assert not (root / "recipes" / "sourdough (1).md").exists() and (root / "notes - Copy.md").exists()
    back = icm.undo(undo_dir)
    assert len(back["restored"]) == 1 and (root / "recipes" / "sourdough (1).md").is_file()
    assert icm.undo(undo_dir)["note"] == "nothing to undo"


def test_apply_never_overwrites(svc, tmp_path):
    root = _messy(tmp_path / "bakery")
    svc.knowledge.ingest_path(root)
    m = icm.load(svc.settings.icm_dir, "bakery")
    moves = icm.plan_moves(m)
    target = next(mv for mv in moves if mv["from"] == "brand-guidelines.md")
    (root / target["to"]).parent.mkdir(parents=True, exist_ok=True)
    (root / target["to"]).write_text("someone else's file\n", encoding="utf-8")
    r = icm.apply(m, [target], None, tmp_path / "undo")
    assert r["moved"] == [] and r["skipped"][0]["reason"] == "destination exists"
    assert (root / target["to"]).read_text(encoding="utf-8") == "someone else's file\n"


def test_the_cli_moves_only_on_apply_and_kbos_follows(svc, tmp_path, monkeypatch, capsys):
    from argparse import Namespace

    from kbos.cli import main as M
    from kbos.cli.commands.knowledge import cmd_icm
    monkeypatch.setattr(M, "_svc", lambda: svc)
    root = _messy(tmp_path / "bakery")
    svc.knowledge.ingest_path(root)
    cmd_icm(Namespace(action="moves", target="bakery", folder=None, all=False))
    assert "Nothing has moved" in capsys.readouterr().out and (root / "notes - Copy.md").exists()
    cmd_icm(Namespace(action="apply", target="bakery", folder=".", all=False))
    assert not (root / "notes - Copy.md").exists()
    locs = [r[0] for r in svc.db.conn.execute("SELECT location FROM documents")]
    assert not any(loc.endswith("notes - Copy.md") and "_archive" not in loc for loc in locs)
