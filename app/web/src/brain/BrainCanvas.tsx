import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { brainBus, useBrainNav, useBrainUI } from "./bus";
import { countsFrom, isRunning, useBrainStats, useJobs } from "./feed";
import { useLayout, useMovable } from "../components/useMovable";
import { settleHome } from "../lib/motion";
import { REGION, UNITS, type RegionId } from "./regions";
import type { BrainScene } from "./scene";

/** The living brain. Home: a quiet presence in the corner that brightens only when it really works; click it to look
 *  inside. /brain: the full brain. Other screens: dimmed behind the drawer. three.js loads lazily so the UI paints first. */
export function BrainCanvas({ mode = "full" }: { mode?: "full" | "presence" | "dimmed" }) {
  const dimmed = mode !== "full";
  const host = useRef<HTMLDivElement>(null);
  const labels = useRef<HTMLDivElement>(null);
  const scene = useRef<BrainScene | null>(null);
  const [status, setStatus] = useState<{ pct: number; msg: string } | null>({ pct: 8, msg: "Waking up" });
  const [failed, setFailed] = useState(false);
  const stats = useBrainStats((s) => s.stats);
  const { select, setFiring, setReady, openItem } = useBrainUI();
  const item = useBrainUI((s) => s.item);
  const selected = useBrainUI((s) => s.selected);
  const firing = useBrainUI((s) => s.firing);
  const nav = useNavigate();
  const brain = useBrainNav((s) => s.id);
  const node = useBrainNav((s) => s.node);
  const rootTotal = useBrainNav((s) => s.rootTotal);
  const go = useBrainNav((s) => s.go);
  const crumbsMv = useMovable("brain-crumbs");
  const cardMv = useMovable("region-card");
  const moved = useLayout((s) => Object.keys(s.offsets).length > 0);
  const resetLayout = useLayout((s) => s.reset);
  const jobRunning = useJobs((s) => Object.values(s.jobs).some(isRunning));
  // brightens when regions really fire and stays lit a moment after, so a burst of work reads as one calm glow
  const firingNow = Object.values(firing).some((v) => (v || 0) > 0.2);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (firingNow) { setBusy(true); return; }
    const t = setTimeout(() => setBusy(false), 1500);
    return () => clearTimeout(t);
  }, [firingNow]);

  useEffect(() => {
    let disposed = false;
    let off: (() => void) | undefined;
    (async () => {
      try {
        setStatus({ pct: 30, msg: "Loading the brain" });
        const { BrainScene } = await import("./scene");
        if (disposed || !host.current || !labels.current) return;
        setStatus({ pct: 65, msg: "Growing connections" });
        const low = window.innerWidth < 760 || (navigator as any).hardwareConcurrency <= 4;
        const s = new BrainScene(host.current, labels.current, {
          lowPower: low,
          onFiring: setFiring,
          onNeuronClick: (region: RegionId, n: number, of: number) => {
            select(null);
            openItem({ region, n, of });
          },
          onRegionClick: (id: RegionId) => {
            select(id);
            s.focus(id);
          },
          onSeedClick: (id: string) => {        // dive into a child brain: it's built exactly like this one
            select(null);
            openItem(null);
            useBrainNav.getState().go(id);
          },
        });
        scene.current = s;
        off = brainBus.on((a) => s.apply(a));
        setStatus({ pct: 100, msg: "Ready" });
        setReady(true);
        setTimeout(() => !disposed && setStatus(null), 600);
      } catch (e) {
        console.error(e);
        setFailed(true);
        setStatus(null);
      }
    })();
    return () => {
      disposed = true;
      off?.();
      scene.current?.dispose();
      scene.current = null;
    };
  }, []); // eslint-disable-line

  useEffect(() => {
    if (stats && scene.current) scene.current.setCounts(countsFrom(stats));
  }, [stats, status]);

  // the brain on screen (M40): a new brain grows in at its folder's size, with its own child brains as dots
  useEffect(() => { scene.current?.grow(); if (brain !== "all") scene.current?.setLinks([]); }, [brain]);
  useEffect(() => {
    if (!scene.current || !node) return;
    const low = window.innerWidth < 760 || (navigator as any).hardwareConcurrency <= 4;
    scene.current.setSeeds(node.children, low);
    const share = node.id === "all" || !rootTotal ? 1 : Math.log10(node.total + 10) / Math.log10(rootTotal + 10);
    scene.current.setBrainScale(share);
    if (node.children.length > 1)                // the nerves between the brains inside this one (M41)
      api<{ a: string; b: string; weight: number }[]>(`/api/brains/nerves?id=${encodeURIComponent(node.id)}`)
        .then((e) => { if (useBrainNav.getState().id === node.id) scene.current?.setNerves(e); }).catch(() => {});   // quiet on purpose: decoration; the brain still draws without its nerves
  }, [node, rootTotal, status]);
  useEffect(() => {                               // Esc: up one brain (when nothing else is open)
    const up = (e: KeyboardEvent) => {
      const n = useBrainNav.getState().node;
      if (e.key !== "Escape" || dimmed || !n?.parent || useBrainUI.getState().item || useBrainUI.getState().selected) return;
      go(n.parent);
    };
    window.addEventListener("keydown", up);
    return () => window.removeEventListener("keydown", up);
  }, [dimmed]); // eslint-disable-line

  useEffect(() => {
    scene.current?.focus(selected);
  }, [selected]);

  const wikiIndex = useRef<Record<string, number>>({});   // wiki page slug -> Knowledge item index (brain order)
  // wiki [[links]] drawn between Knowledge neurons: real edges from the wiki's link graph
  // (refetched per 100 new pages, not on every poll: a wiki build adds pages every few seconds and the graph is big)
  const wikiPages = Math.floor((stats?.wiki_pages ?? 0) / 100) * 100 + ((stats?.wiki_pages ?? 0) > 0 ? 1 : 0);
  useEffect(() => {
    if (!scene.current || !wikiPages || brain !== "all") return;   // wiki link order is the whole brain's
    api<{ edges_idx: [number, number][]; order?: string[] }>("/api/wiki/graph").then((g) => {
      scene.current?.setLinks(g.edges_idx || []);
      wikiIndex.current = Object.fromEntries((g.order || []).map((slug, i) => [slug, i]));
      if (item && "wiki" in item) scene.current?.highlightItem("temporal", wikiIndex.current[item.wiki] ?? -1);
    }).catch(() => {});   // quiet on purpose: decoration; the brain still draws without the wiki links
  }, [wikiPages, status, brain]); // eslint-disable-line

  // the item open in the reader lights its neuron (and, for a wiki page, its links), wherever it was opened from
  useEffect(() => {
    if (!item) scene.current?.highlight(null);
    else if ("region" in item) scene.current?.highlight(item.region, item.n);
    else if ("wiki" in item) scene.current?.highlightItem("temporal", wikiIndex.current[item.wiki] ?? -1);
  }, [item]);

  return (
    <>
      <div className={`brain-stage ${mode === "dimmed" ? "dimmed" : mode === "presence" ? "presence" : ""} ${busy ? "busy" : ""}`} ref={host}>
        <div className="brain-labels" ref={labels} />
        {failed && <div className="brain-fallback" />}
      </div>
      {mode === "presence" && (
        <button className="brain-presence-open" onClick={() => nav("/brain")} aria-label="Look inside the brain"
                title="Look inside: regions, the brains inside it, what it sees and learns">
          <span>{busy ? "Thinking…" : "Look inside"}</span>
        </button>
      )}
      {!dimmed && node && (node.id !== "all" || node.children.length > 0) && (
        <div className={`brain-crumbs glass fade movable ${jobRunning ? "below-pill" : ""}`} {...crumbsMv}>
          {node.breadcrumbs.map((b, i) => (
            <span key={b.id}>
              {i > 0 && <span className="muted"> › </span>}
              {i < node.breadcrumbs.length - 1 ? <button className="crumb" onClick={() => go(b.id)}>{b.label}</button> : <b>{b.label}</b>}
            </span>
          ))}
          <span className="small muted crumb-meta">
            {node.total.toLocaleString()} item{node.total === 1 ? "" : "s"}
            {node.children.length > 0 ? ` · ${node.children.length + node.more} brain${node.children.length + node.more === 1 ? "" : "s"} inside: click a bright dot to go in` : " · no brains inside"}
            {node.parent ? " · Esc to go up" : ""}
          </span>
        </div>
      )}
      {status && mode === "full" && (
        <div className={`neuro-loading ${status.pct >= 100 ? "done" : ""}`}>
          <div className="neuro-loading-title">KBOS</div>
          <div className="neuro-loading-bar"><div style={{ width: `${status.pct}%` }} /></div>
          <div className="neuro-loading-msg">{status.msg}…</div>
        </div>
      )}
      {moved && !dimmed && (
        <button className="btn btn-sm btn-ghost reset-layout" title="Put every panel back where it started"
          onClick={() => {               // every moved panel glides home on a soft spring, then the layout is cleared
            const moved = [...document.querySelectorAll<HTMLElement>(".movable")].filter((el) => el.style.translate);
            Promise.all(moved.map((el) => settleHome(el))).then(resetLayout);
          }}>Reset layout</button>
      )}
      {selected && !dimmed && (
        <div className="glass region-card fade movable" {...cardMv} style={{ ...cardMv.style, ["--c" as any]: REGION[selected].color }}>
          <div className="panel-title"><span className="dot" style={{ background: REGION[selected].color }} />{REGION[selected].role.toUpperCase()}</div>
          <div className="region-card-name">{REGION[selected].name}</div>
          <p>{REGION[selected].does}</p>
          <div className="region-card-stats">
            <span><b>{stats ? countsFrom(stats)[selected].toLocaleString() : "—"}</b> {UNITS[selected]}</span>
            <span><b>{Math.round((firing[selected] || 0) * 100)}%</b> firing now</span>
          </div>
          <div className="row">
            <button className="btn btn-sm btn-primary" onClick={() => nav(REGION[selected].route)}>Open {REGION[selected].role}</button>
            <button className="btn btn-sm btn-ghost" onClick={() => select(null)}>Close</button>
          </div>
        </div>
      )}
    </>
  );
}
