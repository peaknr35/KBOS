"""graph.html: one offline file — the 3D viewer (viewer.js, built from app/web/src/graphview/ with three.js inside)
plus the graph's most connected nodes inlined as data. The full graph is always in graph.json."""

from __future__ import annotations

import html
import json
from pathlib import Path

from .model import EXTRACTED, Graph

MAX_NODES = 2000
MAX_EDGES = 16000
HIDDEN_KINDS = {"folder", "section"}          # structure the tree already shows; in graph.json, not on the map
VIEWER = Path(__file__).with_name("viewer.js")

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__ · graph</title>
<style>
:root { color-scheme: dark; --bg:#05070d; --panel:#0d1220ee; --line:#1e293b; --text:#e2e8f0; --dim:#94a3b8; --accent:#7dd3fc; }
* { box-sizing: border-box; } html, body { margin:0; height:100%; background:var(--bg); color:var(--text);
  font: 13px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; overflow:hidden; }
#map { position:fixed; inset:0; } #labels { position:fixed; inset:0; pointer-events:none; overflow:hidden; }
.lbl { position:absolute; left:0; top:0; white-space:nowrap; font-size:11.5px; font-weight:500; text-shadow:0 1px 4px #000,0 0 2px #000; }
.panel { position:fixed; background:var(--panel); border:1px solid var(--line); border-radius:10px; padding:12px 14px; backdrop-filter: blur(6px); }
#side { top:12px; left:12px; width:290px; max-height:calc(100% - 24px); overflow:auto; }
#side h1 { font-size:16px; margin:0 0 2px; } #stats { color:var(--dim); font-size:12px; margin-bottom:10px; }
input[type=search], select { width:100%; background:#0b1020; color:var(--text); border:1px solid var(--line); border-radius:6px; padding:6px 8px; font:inherit; }
#results a { display:block; padding:3px 2px; cursor:pointer; color:var(--text); } #results a:hover { color:var(--accent); }
#results small, .ev, .meta { color:var(--dim); font-size:11.5px; }
.row { display:flex; gap:8px; align-items:center; margin:10px 0 6px; } .row label { white-space:nowrap; color:var(--dim); }
#types label { display:flex; align-items:center; gap:6px; padding:1px 0; cursor:pointer; }
#types i { width:14px; height:3px; border-radius:2px; display:inline-block; }
h4 { margin:12px 0 4px; font-size:11px; letter-spacing:.06em; text-transform:uppercase; color:var(--dim); }
#details { top:12px; right:12px; width:360px; max-height:calc(100% - 24px); overflow:auto; }
#details h2 { font-size:15px; margin:0 26px 4px 0; word-break:break-word; } #details h3 { font-size:12px; margin:12px 0 4px; color:var(--accent); }
#details ul { margin:0; padding-left:16px; } #details li { margin:2px 0; } #details a { color:var(--text); cursor:pointer; text-decoration:underline dotted; }
.x { position:absolute; top:8px; right:10px; background:none; border:0; color:var(--dim); font-size:18px; cursor:pointer; }
.chip { color:#05070d; border-radius:4px; padding:0 5px; font-size:11px; font-weight:600; }
.ext { color:#86efac; font-size:10.5px; } .inf { color:#fdba74; font-size:10.5px; }
#tip { position:fixed; left:0; top:0; pointer-events:none; background:#0b1020f0; border:1px solid var(--line); border-radius:6px; padding:5px 8px; font-size:12px; }
#help { bottom:12px; left:12px; color:var(--dim); font-size:11.5px; padding:6px 10px; }
@media (max-width: 720px) { #side { width:calc(100% - 24px); max-height:40%; } #details { top:auto; bottom:12px; left:12px; width:auto; max-height:45%; } #help { display:none; } }
</style></head>
<body>
<div id="map"></div><div id="labels"></div>
<div id="side" class="panel">
  <h1 id="title"></h1><div id="stats"></div>
  <input id="search" type="search" placeholder="Find a file, class, function, table…" autocomplete="off">
  <div id="results"></div>
  <div class="row"><label for="colorby">Colour by</label><select id="colorby"><option value="kind">kind</option><option value="community">community</option></select></div>
  <h4>Edge types</h4><div id="types"></div>
  <label class="row"><input id="inferred" type="checkbox" checked> show INFERRED edges (dimmer)</label>
</div>
<div id="details" class="panel" hidden></div>
<div id="tip" hidden></div>
<div id="help" class="panel">drag to turn · scroll to zoom · click a node for its links and where each came from</div>
<script>window.KBOS_GRAPH = __DATA__;</script>
<script>__VIEWER__</script>
</body></html>
"""


def view_data(g: Graph) -> dict:
    shown = [n for n in g.nodes.values() if n.kind not in HIDDEN_KINDS]
    shown.sort(key=lambda n: -n.degree)
    shown = shown[:MAX_NODES]
    at = {n.id: i for i, n in enumerate(shown)}
    types = sorted({e.type for e in g.edges if e.type != "contains"})
    tix = {t: i for i, t in enumerate(types)}
    edges = [e for e in g.edges if e.type != "contains" and e.src in at and e.dst in at]
    edges.sort(key=lambda e: (e.type == "defines", e.provenance != EXTRACTED))
    return {
        "name": g.name, "root": g.root, "built_at": g.meta.get("built_at", ""),
        "total_nodes": len(g.nodes), "total_edges": len(g.edges), "types": types,
        "communities": [{"id": c["id"], "label": c["label"]} for c in g.meta.get("communities", [])],
        "nodes": [[n.id, n.label, n.kind, n.file, n.line, n.community, n.degree, n.summary] for n in shown],
        "edges": [[at[e.src], at[e.dst], tix[e.type], 1 if e.provenance == EXTRACTED else e.confidence, e.evidence]
                  for e in edges[:MAX_EDGES]],
    }


def write_html(g: Graph, path: Path) -> None:
    data = json.dumps(view_data(g), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    viewer = VIEWER.read_text(encoding="utf-8") if VIEWER.exists() else (
        "document.getElementById('stats').textContent='viewer.js missing — run: cd app/web && npm run build:graphview';")
    head, rest = PAGE.replace("__TITLE__", html.escape(g.name)).split("__DATA__")
    mid, tail = rest.split("__VIEWER__")                 # split, not replace: the data may contain either marker
    path.write_text(head + data + mid + viewer.replace("</script", "<\\/script") + tail, encoding="utf-8")
