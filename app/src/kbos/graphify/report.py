"""GRAPH_REPORT.md: the one page to read first — what's in the graph, how it clusters, the hubs, the surprising
links, what couldn't be parsed, and questions worth asking."""

from __future__ import annotations

from collections import Counter

from .model import EXTRACTED, Graph


def _n(g: Graph, nid: str) -> str:
    node = g.nodes[nid]
    if node.file and node.file == nid:
        return f"`{node.file}`"
    where = f" ({node.file}:{node.line})" if node.file and node.line else (f" ({node.file})" if node.file and node.file != nid else "")
    return f"`{node.label}`{where}"


def write_report(g: Graph, found: dict, stats: dict) -> str:
    kinds = Counter(n.kind for n in g.nodes.values())
    types = Counter(e.type for e in g.edges)
    extracted = sum(e.provenance == EXTRACTED for e in g.edges)
    total = len(g.edges) or 1
    q = f'--graph "{g.name}"'
    out = [f"# Graph report — {g.name}", "",
           f"Folder `{g.root}` · built {g.meta.get('built_at', '')} · {stats.get('files', 0)} files "
           f"({stats.get('parsed', 0)} re-parsed, {stats.get('cached', 0)} unchanged) in {stats.get('seconds', 0):.1f}s", "",
           f"**{len(g.nodes):,} nodes · {len(g.edges):,} edges** — {extracted / total:.0%} EXTRACTED (read straight from the "
           f"files), {1 - extracted / total:.0%} INFERRED (name matches{' and model guesses' if stats.get('inferred_by_model') else ''}, "
           "each with a confidence).", "",
           "| Nodes | | Edges | |", "|---|---:|---|---:|"]
    inf = stats.get("infer") or {}
    if inf:
        out[-2:-2] = [f"Model layer (--infer): {inf['files']} files read, {inf['cached']} unchanged (cached), "
                      f"+{inf['edges']} INFERRED edges, +{inf['concepts']} concepts, ${inf['cost_usd']:.2f}"
                      + (f", {inf['failed']} failed" if inf["failed"] else "")
                      + (" — stopped at --max-cost" if inf["stopped"] else ""), ""]
    kl, tl = kinds.most_common(), types.most_common()
    for i in range(max(len(kl), len(tl))):
        a = kl[i] if i < len(kl) else ("", "")
        b = tl[i] if i < len(tl) else ("", "")
        out.append(f"| {a[0]} | {a[1]} | {b[0]} | {b[1]} |")

    out += ["", "## Hubs (most connected)", ""]
    for nid in found["hubs"]:
        out.append(f"- {_n(g, nid)} — {g.nodes[nid].kind}, {g.nodes[nid].degree} links")

    out += ["", f"## Communities ({len(found['communities'])})", "",
            "Groups of things that link to each other more than to the rest (Louvain).", ""]
    for c in found["communities"][:20]:
        hubs = ", ".join(f"`{g.nodes[h].label}`" for h in c["hubs"][:4])
        out.append(f"- **{c['id']}. {c['label']}** — {c['size']} nodes; hubs {hubs}")
    if len(found["communities"]) > 20:
        out.append(f"- … {len(found['communities']) - 20} smaller ones in graph.json (`community` on each node)")

    out += ["", "## Surprising connections", "",
            "Links between parts of the project that sit far apart in the folder tree and in different communities.", ""]
    for e in found["surprising"] or []:
        out.append(f"- {_n(g, e.src)} **{e.type}** {_n(g, e.dst)} — {e.provenance}"
                   f"{'' if e.provenance == EXTRACTED else f' {e.confidence:.1f}'}, seen at `{e.evidence}`")
    if not found["surprising"]:
        out.append("- none found")

    notes = stats.get("notes") or {}
    out += ["", "## Not fully read", ""]
    if notes:
        for rel, note in list(notes.items())[:25]:
            out.append(f"- `{rel}` — {note}")
        if len(notes) > 25:
            out.append(f"- … and {len(notes) - 25} more")
    else:
        out.append("- every file was parsed")
    if found["orphans"]:
        out += ["", f"Files nothing links to and that link to nothing ({len(found['orphans'])}): "
                + ", ".join(f"`{o}`" for o in found["orphans"][:15]) + (" …" if len(found["orphans"]) > 15 else "")]

    hubs = [g.nodes[h].label for h in found["hubs"][:4]]
    out += ["", "## Ask it", "", "```"]
    if hubs:
        out.append(f'kbos graph explain "{hubs[0]}" {q}')
    if len(hubs) >= 2:
        out.append(f'kbos graph path "{hubs[0]}" "{hubs[-1]}" {q}')
    out += [f'kbos graph ask "what touches the database?" {q}', "```", "",
            "In Claude Code: `/graphify explain <name>`, `/graphify path <a> <b>`, `/graphify ask <question>`; "
            "over MCP: `graph_explain`, `graph_path`, `graph_ask`.", "",
            "Edge provenance: EXTRACTED = the file says so (import, call to a defined/imported name, link, SQL). "
            "INFERRED = matched by name or guessed by a model; check the `evidence` line before relying on it."]
    return "\n".join(out) + "\n"
