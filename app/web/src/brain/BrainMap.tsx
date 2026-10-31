import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { packEnclose, packSiblings } from "d3-hierarchy";
import { Brain, ChevronLeft } from "lucide-react";
import { onActivity } from "./feed";
import { useBrainNav } from "./bus";

const SIZE = 340;

/** The brain map (M40): the brains inside the brain you're in, as circles sized by their folders. Tap one to go in
 *  (on the 3D brain too: it's one place you are). Light-weight for phones; a circle flashes when its brain works. */
export function BrainMap({ compact = false }: { compact?: boolean }) {
  const node = useBrainNav((s) => s.node);
  const go = useBrainNav((s) => s.go);
  const nav = useNavigate();
  const [flash, setFlash] = useState<Record<string, number>>({});

  useEffect(() => onActivity((e) => {
    const scope = (e as { scope?: string | null }).scope;
    const kid = node?.children.find((c) => scope && (scope === c.id || scope.startsWith(c.id + "/")));
    if (kid) setFlash((f) => ({ ...f, [kid.id]: Date.now() }));
  }), [node]);
  useEffect(() => {                                // flashes fade by themselves; nothing moves without an event
    if (!Object.keys(flash).length) return;
    const t = setTimeout(() => setFlash((f) => Object.fromEntries(Object.entries(f).filter(([, at]) => Date.now() - at < 2500))), 2600);
    return () => clearTimeout(t);
  }, [flash]);

  const circles = useMemo(() => {
    if (!node?.children.length) return [];
    const max = Math.max(...node.children.map((c) => c.total), 1);
    const cs = node.children.map((c) => ({ ...c, r: 6 + 40 * Math.sqrt(c.total / max), x: 0, y: 0 }));
    packSiblings(cs);
    const enc = packEnclose(cs);
    const k = (SIZE / 2 - 6) / (enc?.r || 1);
    return cs.map((c) => ({ ...c, x: SIZE / 2 + (c.x - (enc?.x || 0)) * k, y: SIZE / 2 + (c.y - (enc?.y || 0)) * k, r: c.r * k }));
  }, [node]);

  if (!node) return <div className="card card-tight small muted">Loading the brain map…</div>;
  const recent = (at?: string | null) => !!at && Date.now() - new Date(at).getTime() < 10 * 60_000;
  return (
    <div className={`card ${compact ? "card-tight" : ""} brain-map`}>
      <div className="row" style={{ gap: 6 }}>
        <Brain size={15} />
        {node.parent && <button className="btn btn-ghost btn-sm" onClick={() => go(node.parent!)} aria-label="Up one brain"><ChevronLeft size={14} /></button>}
        <b className="ellipsis">{node.breadcrumbs.map((b) => b.label).join(" › ")}</b>
        <span className="spacer" />
        {!compact && <button className="btn btn-sm" onClick={() => nav("/")}>See it in 3D</button>}
      </div>
      <div className="small muted">{node.total.toLocaleString()} items · {node.children.length + node.more} brains inside{node.more ? ` (the ${node.children.length} biggest shown)` : ""}</div>
      {circles.length === 0 ? <div className="small muted" style={{ marginTop: 8 }}>No brains inside this one: its {node.items_here} file(s) are its neurons.</div> : (
        <svg viewBox={`0 0 ${SIZE} ${SIZE}`} className="brain-map-svg" role="list">
          {circles.map((c) => {
            const live = recent(c.active_at) || flash[c.id];
            return (
              <g key={c.id} role="listitem" className={`brain-map-node ${live ? "live" : ""}`} onClick={() => go(c.id)}>
                <title>{`${c.label}: ${c.total.toLocaleString()} items. Tap to go inside`}</title>
                <circle cx={c.x} cy={c.y} r={c.r} />
                {c.r > 15 && <text x={c.x} y={c.y} dy="0.35em" textAnchor="middle" fontSize={Math.min(12, c.r / 3.2)}>{c.label.slice(0, Math.max(3, Math.floor(c.r / 4)))}</text>}
              </g>
            );
          })}
        </svg>
      )}
    </div>
  );
}
