import { useEffect, useMemo, useRef, useState } from "react";
import { Network, Search, X } from "lucide-react";
import { api } from "../lib/api";

/** How the wiki's pages connect, as a map you can walk: in 3D (components/wikigraph3d.ts) where WebGL works, else flat.
 *  Nothing chosen: the most-connected pages and the links between them. A page chosen: it sits in the middle with what
 *  it links to and what links to it. Click any page to move there (it also opens and lights up in the brain).
 *  Every line is a real [[link]] from /api/wiki/graph; nothing is decorative. */

interface Node { slug: string; title: string; type: string; summary: string }
interface Graph { nodes: Node[]; edges: [string, string][] }

const TYPE_COLOR: Record<string, string> = {
  project: "#7dd3fc", entity: "#f0abfc", concept: "#fcd34d", source: "#94a3b8", answer: "#86efac", overview: "#fda4af",
};
const HUBS = 24;          // pages in the overview
const SIDE = 16;          // neighbours shown per side around a chosen page
const W = 900, H = 460, CX = W / 2, CY = H / 2;
const HUBS_3D = 120;      // pages in the 3D overview
const NEAR_3D = 70;       // neighbours around a chosen page in 3D

export function WikiGraph({ selected: ref, onSelect, refresh = 0 }: { selected: string | null; onSelect: (slug: string | null) => void; refresh?: number }) {
  const [g, setG] = useState<Graph | null>(null);
  const [failed, setFailed] = useState(false);
  const [find, setFind] = useState("");
  const [flat, setFlat] = useState(false);              // true when 3D can't run here (no WebGL)
  const [hover, setHover] = useState<string | null>(null);
  const host = useRef<HTMLDivElement>(null), labels = useRef<HTMLDivElement>(null);
  const scene = useRef<import("./wikigraph3d").WikiGraph3D | null>(null);
  const select = useRef(onSelect);
  select.current = onSelect;

  useEffect(() => {
    api<Graph>("/api/wiki/graph").then((x) => { setG(x); setFailed(false); }).catch(() => setFailed(true));
  }, [refresh]);

  const idx = useMemo(() => {
    const byslug = new Map<string, Node>(), out = new Map<string, Set<string>>(), inn = new Map<string, Set<string>>();
    for (const n of g?.nodes || []) { byslug.set(n.slug, n); out.set(n.slug, new Set()); inn.set(n.slug, new Set()); }
    for (const [a, b] of g?.edges || []) { out.get(a)?.add(b); inn.get(b)?.add(a); }
    const degree = (s: string) => (out.get(s)?.size || 0) + (inn.get(s)?.size || 0);
    const bytitle = new Map((g?.nodes || []).map((n) => [n.title.toLowerCase(), n.slug]));
    return { byslug, bytitle, out, inn, degree };
  }, [g]);
  // the reader may open a page by slug or by title (a followed [[link]]): centre on it either way
  const selected = ref && (idx.byslug.has(ref) ? ref : idx.bytitle.get(ref.toLowerCase()) || null);

  const layout = useMemo(() => {
    if (!g) return null;
    type P = { slug: string; x: number; y: number; r: number; role: "center" | "out" | "in" | "both" | "hub" };
    const pts: P[] = [], lines: [string, string, string][] = [];   // [from, to, kind]
    const radius = (s: string) => 4 + Math.min(10, Math.sqrt(idx.degree(s)));
    if (!selected || !idx.byslug.has(selected)) {
      const hubs = [...idx.byslug.keys()].sort((a, b) => idx.degree(b) - idx.degree(a)).slice(0, HUBS);
      const set = new Set(hubs);
      hubs.forEach((s, i) => {
        const t = (i / hubs.length) * Math.PI * 2 - Math.PI / 2;
        pts.push({ slug: s, x: CX + Math.cos(t) * 330, y: CY + Math.sin(t) * 185, r: radius(s), role: "hub" });
      });
      for (const a of hubs) for (const b of idx.out.get(a) || []) if (set.has(b)) lines.push([a, b, "hub"]);
      return { pts, lines, more: { out: 0, in: 0 } };
    }
    const outs = [...(idx.out.get(selected) || [])], ins = [...(idx.inn.get(selected) || [])];
    const both = outs.filter((s) => idx.inn.get(selected)?.has(s));
    const onlyOut = outs.filter((s) => !both.includes(s)).sort((a, b) => idx.degree(b) - idx.degree(a));
    const onlyIn = ins.filter((s) => !both.includes(s)).sort((a, b) => idx.degree(b) - idx.degree(a));
    pts.push({ slug: selected, x: CX, y: CY, r: 14, role: "center" });
    const arc = (list: string[], from: number, to: number, role: P["role"], rx: number, ry: number) =>
      list.forEach((s, i) => {
        const t = list.length === 1 ? (from + to) / 2 : from + ((to - from) * i) / (list.length - 1);
        pts.push({ slug: s, x: CX + Math.cos(t) * rx, y: CY + Math.sin(t) * ry, r: radius(s), role });
      });
    arc(onlyOut.slice(0, SIDE), -Math.PI / 2.6, Math.PI / 2.6, "out", 360, 190);
    arc(onlyIn.slice(0, SIDE), Math.PI - Math.PI / 2.6, Math.PI + Math.PI / 2.6, "in", 360, 190);
    arc(both.slice(0, 8), -Math.PI / 2 - 0.5, -Math.PI / 2 + 0.5, "both", 300, 200);
    for (const p of pts) if (p.role !== "center") lines.push([p.role === "in" ? p.slug : selected, p.role === "in" ? selected : p.slug, p.role]);
    return { pts, lines, more: { out: Math.max(0, onlyOut.length - SIDE), in: Math.max(0, onlyIn.length - SIDE) } };
  }, [g, idx, selected]);

  // the 3D subgraph: overview = the most-connected pages; a chosen page = it, its neighbours, and links among them all
  const sub3d = useMemo(() => {
    if (!g) return null;
    const take = selected
      ? [selected, ...[...new Set([...(idx.out.get(selected) || []), ...(idx.inn.get(selected) || [])])]
          .sort((a, b) => idx.degree(b) - idx.degree(a)).slice(0, NEAR_3D)]
      : [...idx.byslug.keys()].sort((a, b) => idx.degree(b) - idx.degree(a)).slice(0, HUBS_3D);
    const keep = new Set(take);
    const nodes = take.map((slug) => {
      const n = idx.byslug.get(slug)!;
      return { slug, title: n.title, type: n.type, degree: idx.degree(slug), role: (slug === selected ? "center" : selected ? "near" : "hub") as "center" | "near" | "hub" };
    });
    const edges: { a: string; b: string; kind: "out" | "in" | "both" | "near" | "hub" }[] = [];
    const seen = new Set<string>();
    for (const a of take) for (const b of idx.out.get(a) || []) {
      if (!keep.has(b)) continue;
      const key = a < b ? `${a}|${b}` : `${b}|${a}`;
      if (seen.has(key)) continue;
      seen.add(key);
      const mutual = idx.out.get(b)?.has(a);
      const kind = !selected ? "hub" : a === selected || b === selected ? (mutual ? "both" : a === selected ? "out" : "in") : "near";
      edges.push({ a, b, kind });
    }
    return { nodes, edges };
  }, [g, idx, selected]);

  useEffect(() => {                                       // start the 3D scene once; fall back to the flat map
    let disposed = false;
    (async () => {
      try {
        const { WikiGraph3D } = await import("./wikigraph3d");
        if (disposed || !host.current || !labels.current) return;
        scene.current = new WikiGraph3D(host.current, labels.current, {
          onHover: setHover,
          onClick: (slug) => select.current(slug),
        });
        if (sub3d) scene.current.setGraph(sub3d.nodes, sub3d.edges);
      } catch (e) {
        console.error(e);
        setFlat(true);
      }
    })();
    return () => { disposed = true; scene.current?.dispose(); scene.current = null; };
  }, []); // eslint-disable-line

  useEffect(() => { if (sub3d) scene.current?.setGraph(sub3d.nodes, sub3d.edges); }, [sub3d]);

  const matches = useMemo(() => {
    const q = find.trim().toLowerCase();
    if (!q || !g) return [];
    return g.nodes.filter((n) => n.title.toLowerCase().includes(q)).sort((a, b) => idx.degree(b.slug) - idx.degree(a.slug)).slice(0, 8);
  }, [find, g, idx]);

  const at = new Map(layout?.pts.map((p) => [p.slug, p]) || []);
  const cur = selected ? idx.byslug.get(selected) : null;

  return (
    <div className="card">
      <div className="row" style={{ justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
        <h3 style={{ margin: 0 }}><Network size={15} /> Connections</h3>
        <div className="row" style={{ gap: 6, flexWrap: "nowrap", position: "relative" }}>
          <Search size={14} className="muted" />
          <input className="input" style={{ width: 240 }} placeholder="Find a page to centre…" value={find} onChange={(e) => setFind(e.target.value)} />
          {cur && <button className="btn btn-sm btn-ghost" onClick={() => onSelect(null)} title="Back to the overview"><X size={14} /> Overview</button>}
          {matches.length > 0 && (
            <div className="glass" style={{ position: "absolute", top: 36, right: 0, zIndex: 5, width: 320, padding: 6 }}>
              {matches.map((n) => (
                <button key={n.slug} className="reader-link" onClick={() => { onSelect(n.slug); setFind(""); }}>
                  <b>{n.title}</b> <span className="muted small">{idx.degree(n.slug)} links</span>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
      <p className="small muted" style={{ margin: "6px 0 8px" }}>
        {!flat ? (cur
          ? <>Centred on <b>{cur.title}</b>: links to {idx.out.get(cur.slug)?.size || 0} pages, linked from {idx.inn.get(cur.slug)?.size || 0}{(sub3d?.nodes.length || 0) - 1 < new Set([...(idx.out.get(cur.slug) || []), ...(idx.inn.get(cur.slug) || [])]).size ? ` · showing the ${NEAR_3D} most-connected` : ""}. Drag to turn, scroll to zoom, right-drag to pan, click a page to move there.</>
          : <>Your {HUBS_3D} most-connected pages; linked pages pull together. Drag to turn, scroll to zoom, right-drag to pan. Hover a page to light its links; click it to fly there (it also lights up in the brain).</>)
          : cur ? <>Centred on <b>{cur.title}</b>: links to {idx.out.get(cur.slug)?.size || 0} pages (right), linked from {idx.inn.get(cur.slug)?.size || 0} (left), both ways at the top{layout && (layout.more.out || layout.more.in) ? ` · showing the most-connected ${SIDE} per side` : ""}.</>
          : <>Your {HUBS} most-connected pages and the links between them. Click a page to see everything it connects to; it also lights up in the brain.</>}
      </p>
      {!flat && !failed && (
        <div style={{ position: "relative", height: 520, borderRadius: 12, overflow: "hidden", background: "radial-gradient(ellipse at center, rgba(30,41,59,.35), rgba(2,4,8,.2))" }}>
          <div ref={host} style={{ position: "absolute", inset: 0, cursor: "grab" }} />
          <div ref={labels} style={{ position: "absolute", inset: 0, pointerEvents: "none", overflow: "hidden" }} />
          {!g && <div className="muted small" style={{ position: "absolute", left: 12, top: 10 }}>Loading the link graph…</div>}
          {hover && idx.byslug.get(hover) && (
            <div className="glass small" style={{ position: "absolute", left: 12, bottom: 12, padding: "8px 10px", maxWidth: 420, pointerEvents: "none" }}>
              <b>{idx.byslug.get(hover)!.title}</b> <span className="muted">· {idx.byslug.get(hover)!.type} · {idx.degree(hover)} links</span>
              <div className="muted" style={{ marginTop: 2 }}>{idx.byslug.get(hover)!.summary.slice(0, 180)}</div>
            </div>
          )}
        </div>
      )}
      {!flat && !failed ? null : failed ? <div className="muted small">Couldn't load the link graph.</div>
        : !layout ? <div className="muted small">Loading the link graph…</div>
        : layout.pts.length === 0 ? <div className="muted small">No pages yet.</div> : (
        <svg viewBox={`0 0 ${W} ${H}`} style={{ width: "100%", height: "auto", display: "block" }} role="img" aria-label="Wiki page connections">
          {layout.lines.map(([a, b, kind], i) => {
            const pa = at.get(a), pb = at.get(b);
            if (!pa || !pb) return null;
            return <line key={i} x1={pa.x} y1={pa.y} x2={pb.x} y2={pb.y} stroke={kind === "in" ? "#7dd3fc" : kind === "both" ? "#86efac" : "#fcd34d"}
              strokeOpacity={kind === "hub" ? 0.35 : 0.6} strokeWidth={kind === "hub" ? 1 : 1.4} />;
          })}
          {layout.pts.map((p) => {
            const n = idx.byslug.get(p.slug)!;
            const right = p.x >= CX && p.role !== "center";
            const label = n.title.length > 30 ? n.title.slice(0, 29) + "…" : n.title;
            return (
              <g key={p.slug} style={{ cursor: "pointer" }} onClick={() => onSelect(p.slug)}>
                <title>{`${n.title} (${n.type}) · ${idx.degree(p.slug)} links\n${n.summary}`}</title>
                <circle cx={p.x} cy={p.y} r={p.r} fill={TYPE_COLOR[n.type] || "#cbd5e1"} fillOpacity={p.role === "center" ? 1 : 0.85}
                  stroke={p.role === "center" ? "#fff" : "none"} strokeWidth={2} />
                <text x={p.role === "center" ? p.x : p.x + (right ? p.r + 5 : -(p.r + 5))} y={p.role === "center" ? p.y + p.r + 16 : p.y + 4}
                  textAnchor={p.role === "center" ? "middle" : right ? "start" : "end"} fontSize={p.role === "center" ? 14 : 11.5}
                  fill="currentColor" style={{ fontWeight: p.role === "center" ? 700 : 400 }}>{label}</text>
              </g>
            );
          })}
          {layout.more.out > 0 && <text x={W - 10} y={H - 8} textAnchor="end" fontSize={11} fill="currentColor" opacity={0.6}>+{layout.more.out} more it links to</text>}
          {layout.more.in > 0 && <text x={10} y={H - 8} fontSize={11} fill="currentColor" opacity={0.6}>+{layout.more.in} more linking here</text>}
        </svg>
      )}
      <div className="row small muted" style={{ gap: 12, flexWrap: "wrap", marginTop: 6 }}>
        {Object.entries(TYPE_COLOR).map(([t, c]) => <span key={t}><span style={{ display: "inline-block", width: 9, height: 9, borderRadius: 9, background: c, marginRight: 4 }} />{t}</span>)}
        {cur && <span>· <span style={{ color: "#fcd34d" }}>links to</span> · <span style={{ color: "#7dd3fc" }}>linked from</span> · <span style={{ color: "#86efac" }}>both</span></span>}
      </div>
    </div>
  );
}
