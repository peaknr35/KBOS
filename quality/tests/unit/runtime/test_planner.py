"""Smart import: docs always, code budgeted per project, other people's repos as reference docs, junk and duplicates out."""

from __future__ import annotations

from pathlib import Path

from kbos.storage import tx


def _w(p: Path, text: str = "x = 1\n" * 50) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def _drive(tmp_path) -> Path:
    d = tmp_path / "drive"
    mine = d / "My App"
    _w(mine / "README.md", "# My App\n\nMy own project.")
    _w(mine / "notes" / "plan.md", "# Plan\n\nShip in March.")
    for i in range(8):
        _w(mine / "src" / "deep" / f"mod{i}.py", f"# module {i}\n" + "y = 2\n" * 40)
    _w(mine / "main.py", "# entry\n" + "z = 3\n" * 40)
    _w(mine / "dist2" / "app.min.js", "minified();" * 50)            # junk by name
    _w(mine / "page_files" / "x.js", "saved web page asset" * 20)     # saved web page folder
    _w(mine / "copy-a.md", "# Same\n\nIdentical text here.")
    _w(mine / "copy-b.md", "# Same\n\nIdentical text here.")          # duplicate content
    clone = d / "someones-lib-main"                                    # a GitHub zip without CONTEXT.md
    _w(clone / "README.md", "# Lib\n\nSomeone else's library.")
    _w(clone / "lib.py", "def f(): pass\n" * 30)
    own_zip = d / "My-Workspace-main"                                  # MY workspace downloaded as a zip: has CONTEXT.md
    _w(own_zip / "CONTEXT.md", "# Workspace\n\nRouter.")
    _w(own_zip / "tool.py", "def g(): pass\n" * 30)
    gitrepo = d / "forked-thing"
    _w(gitrepo / ".git" / "config", '[remote "origin"]\n\turl = https://github.com/otherperson/forked-thing.git\n')
    _w(gitrepo / "docs" / "guide.md", "# Guide\n\nHow it works.")
    _w(gitrepo / "core.py", "def h(): pass\n" * 30)
    return d


def test_plan_keeps_docs_budgets_code_and_marks_external(services, tmp_path):
    d = _drive(tmp_path)
    k = services.settings.knowledge
    k.project_containers = [str(d)]
    k.code_budget_per_project = 3
    k.github_owners = ["me"]
    plan = services.knowledge.plan(d)
    names = {f.name: coll for f, coll in plan.files}
    assert "README.md" in names and "plan.md" in names                  # your docs: always
    assert names["main.py"] is None                                       # entry point ranks into the budget
    mine_code = [f for f, _ in plan.files if f.suffix == ".py" and "My App" in str(f)]
    assert len(mine_code) == 3 and plan.counts["code_over_budget"] == 6
    assert "app.min.js" not in names and "x.js" not in names              # junk / saved web page assets
    assert sum(1 for f, _ in plan.files if f.name.startswith("copy-")) == 1 and plan.counts["duplicates"] == 1
    # someone else's clone + a forked git repo: docs only, as reference
    assert names.get("lib.py") is None and "lib.py" not in names and plan.counts["external_code_skipped"] >= 2
    refs = {f.name for f, coll in plan.files if coll == "reference"}
    assert {"guide.md"} <= refs and any(f.name == "README.md" and "someones-lib-main" in str(f) for f, c in plan.files if c == "reference")
    # my own workspace zip (has CONTEXT.md) is NOT treated as external
    assert names.get("tool.py", "missing") is None
    assert len(plan.external) == 2


def test_sync_prune_drops_files_the_plan_no_longer_includes(services, tmp_path):
    d = _drive(tmp_path)
    k = services.settings.knowledge
    k.project_containers = [str(d)]
    k.code_budget_per_project = 100
    services.knowledge.ingest_path(d)
    before = services.db.conn.execute("SELECT COUNT(*) FROM documents WHERE source='code'").fetchone()[0]
    k.code_budget_per_project = 2                                         # tighter policy
    stats = services.knowledge.ingest_path(d)
    removed = services.knowledge.prune(d, keep=services.knowledge.last_plan.keep)
    after = services.db.conn.execute("SELECT COUNT(*) FROM documents WHERE source='code'").fetchone()[0]
    assert removed == before - after and after < before and stats["plan"]["import"] == len(services.knowledge.last_plan.files)


def test_nested_transaction_is_a_savepoint(services):
    conn = services.db.conn
    conn.execute("CREATE TABLE t (a)")
    conn.execute("BEGIN")
    with tx(conn):
        conn.execute("INSERT INTO t VALUES (1)")
    try:
        with tx(conn):
            conn.execute("INSERT INTO t VALUES (2)")
            raise RuntimeError("bad file")
    except RuntimeError:
        pass
    conn.execute("COMMIT")
    assert [r[0] for r in conn.execute("SELECT a FROM t")] == [1]          # only the failing file rolled back
