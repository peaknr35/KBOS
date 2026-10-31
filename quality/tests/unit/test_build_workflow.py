"""M44-M45: the debt ledger, the design gate, diff impact, symbol lookup and the --ship review seats."""

import asyncio
from pathlib import Path

from kbos.graphify import build
from kbos.graphify import query as q
from kbos.graphify.model import Graph
from kbos.runtime import codecheck, debt
from kbos.runtime.designcheck import check_text

# ---------------- debt ledger (Ponytail) ----------------


def test_debt_is_recorded_listed_and_paid_back(services):
    conn = services.db.conn
    d = debt.add(conn, "Skipped retries on the export; add backoff when it runs nightly", "app/export.py", scope="project:Harbor")
    assert debt.open_count(conn) == 1 and debt.listing(conn)[0]["path"] == "app/export.py"
    assert debt.resolve(conn, d["id"]) and debt.open_count(conn) == 0
    assert not debt.resolve(conn, d["id"])                      # paying twice does nothing
    assert len(debt.listing(conn, open_only=False)) == 1


def test_the_coder_can_record_debt_with_a_tool(services):
    from kbos.tools.actions import record_debt
    out = asyncio.run(record_debt(services, {"note": "No pagination yet", "path": "api.py"}, None))
    assert out["summary"].startswith("Debt noted") and debt.open_count(services.db.conn) == 1


def test_the_coder_climbs_the_simplicity_ladder():
    from kbos.runtime.personas import load_personas
    coder = load_personas()["coder"]
    assert {"find_symbol", "record_debt"} <= set(coder.allowed_tools)
    assert "simplest thing first" in coder.instructions and "Never remove input validation" in coder.instructions


# ---------------- design gate (UI UX Pro Max) ----------------


def test_design_gate_catches_the_rules_and_allows_good_ui():
    bad = ('<img src="a.png">\n<div onClick={go}>Open</div>\n<button><X size={14} /></button>\n'
           '.tiny { font-size: 9px; }\nbutton { outline: none; }\n')
    probs = check_text("Bad.tsx", bad)
    assert {p.split("[", 1)[1].split("]")[0] for p in probs} == {"img-alt", "click-div", "icon-button", "tiny-text", "focus"}
    good = ('<img src="a.png" alt="" />\n<button onClick={go}>Open</button>\n<button aria-label="Close"><X /></button>\n'
            '.t { font-size: 12px; } button:focus-visible { outline: 2px solid var(--accent); }\n')
    assert check_text("Good.tsx", good) == []
    assert any("[raw-hex]" in p for p in check_text("a.css", ".a { color: #ff0000; }", advice=True))
    assert check_text("a.css", ".a { color: #ff0000; }") == []           # advice never blocks


def test_codecheck_sends_ui_files_through_the_design_gate(tmp_path):
    f = tmp_path / "Card.tsx"
    f.write_text('<img src="x.png">\n', encoding="utf-8")
    assert codecheck.check_file(f) and "img-alt" in codecheck.check_file(f)[0]


# ---------------- impact and symbols (Understand-Anything, Serena) ----------------

FILES = {
    "app/db.py": "def query():\n    return 1\n",
    "app/service.py": "from .db import query\n\ndef run():\n    return query()\n",
    "app/api.py": "from .service import run\n\ndef handler():\n    return run()\n",
    "app/__init__.py": "",
    "tests/test_service.py": "from app.service import run\n\ndef test_run():\n    assert run() == 1\n",
}


def _graph(tmp_path, settings) -> Graph:
    root = tmp_path / "proj"
    for rel, body in FILES.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(body, encoding="utf-8")
    return Graph.load(Path(build(root, settings)["out"]) / "graph.json")


def test_impact_walks_from_the_change_to_its_users_and_tests(tmp_path, settings):
    g = _graph(tmp_path, settings)
    r = q.impact(g, ["app/db.py", "app/new_file.py"])
    assert r["changed"] == ["app/db.py"] and r["not_in_graph"] == ["app/new_file.py"]
    first = {x["file"] for x in r["levels"][0]}
    assert "app/service.py" in first
    everything = {x["file"] for lv in r["levels"] for x in lv if "file" in x}
    assert "app/api.py" in everything and "tests/test_service.py" in r["tests"]
    assert "Directly affected" in q.impact_text(r)


def test_find_symbol_returns_where_it_lives_and_who_uses_it(tmp_path, settings):
    g = _graph(tmp_path, settings)
    hit = q.symbols(g, "query")[0]
    assert hit["file"] == "app/db.py" and hit["line"] == 1 and hit["used_by"] >= 1


# ---------------- review seats (gstack) ----------------


def test_ship_seats_exist(settings):
    from kbos.runtime.council import SHIP_SEATS, load_seats
    seats = load_seats(settings)
    assert set(SHIP_SEATS) <= set(seats)
    assert all(not seats[k].get("default") for k in SHIP_SEATS)        # never on the business board by default


def test_design_gate_reads_whole_tags():
    ok = ('<img\n  src="a.png"\n  alt="logo"\n/>\n<img onLoad={() => x()} alt="" />\n'
          '<div onClick={() => go()} role="button">x</div>\n<div {...pressable(() => go())}>x</div>\n')
    assert check_text("Ok.tsx", ok) == []
    assert check_text("a.css", "a { outline:\n none; }") != []           # spread over two lines: flagged, never a crash


def test_impact_keeps_every_test_even_past_the_cut(tmp_path, settings):
    g = _graph(tmp_path, settings)
    r = q.impact(g, [str(tmp_path / "proj" / "app" / "db.py")], per_level=1)   # an absolute path works too
    assert r["changed"] == ["app/db.py"] and "tests/test_service.py" in r["tests"]
