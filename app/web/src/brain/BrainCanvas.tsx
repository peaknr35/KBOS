import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { brainBus, useBrainUI } from "./bus";
import { countsFrom, useBrainStats } from "./feed";
import { REGION, UNITS, type RegionId } from "./regions";
import type { BrainScene } from "./scene";

/** The full-screen living brain behind every screen. three.js is loaded lazily so the UI paints first. */
export function BrainCanvas({ dimmed }: { dimmed?: boolean }) {
  const host = useRef<HTMLDivElement>(null);
  const labels = useRef<HTMLDivElement>(null);
  const scene = useRef<BrainScene | null>(null);
  const [status, setStatus] = useState<{ pct: number; msg: string } | null>({ pct: 8, msg: "INITIALIZING NEURAL SUBSTRATE" });
  const [failed, setFailed] = useState(false);
  const stats = useBrainStats((s) => s.stats);
  const { select, setFiring, setReady, openItem } = useBrainUI();
  const item = useBrainUI((s) => s.item);
  const selected = useBrainUI((s) => s.selected);
  const firing = useBrainUI((s) => s.firing);
  const nav = useNavigate();

  useEffect(() => {
    let disposed = false;
    let off: (() => void) | undefined;
    (async () => {
      try {
        setStatus({ pct: 30, msg: "LOADING CORTEX" });
        const { BrainScene } = await import("./scene");
        if (disposed || !host.current || !labels.current) return;
        setStatus({ pct: 65, msg: "GROWING NEURONS & PATHWAYS" });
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
        });
        scene.current = s;
        off = brainBus.on((a) => s.apply(a));
        setStatus({ pct: 100, msg: "NEURAL LINK ESTABLISHED" });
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

  useEffect(() => {
    scene.current?.focus(selected);
  }, [selected]);

  const wikiIndex = useRef<Record<string, number>>({});   // wiki page slug -> Knowledge item index (brain order)
  // wiki [[links]] drawn between Knowledge neurons: real edges from the wiki's link graph
  // (refetched per 100 new pages, not on every poll: a wiki build adds pages every few seconds and the graph is big)
  const wikiPages = Math.floor((stats?.wiki_pages ?? 0) / 100) * 100 + ((stats?.wiki_pages ?? 0) > 0 ? 1 : 0);
  useEffect(() => {
    if (!scene.current || !wikiPages) return;
    api<{ edges_idx: [number, number][]; order?: string[] }>("/api/wiki/graph").then((g) => {
      scene.current?.setLinks(g.edges_idx || []);
      wikiIndex.current = Object.fromEntries((g.order || []).map((slug, i) => [slug, i]));
      if (item && "wiki" in item) scene.current?.highlightItem("temporal", wikiIndex.current[item.wiki] ?? -1);
    }).catch(() => {});
  }, [wikiPages, status]); // eslint-disable-line

  // the item open in the reader lights its neuron (and, for a wiki page, its links), wherever it was opened from
  useEffect(() => {
    if (!item) scene.current?.highlight(null);
    else if ("region" in item) scene.current?.highlight(item.region, item.n);
    else if ("wiki" in item) scene.current?.highlightItem("temporal", wikiIndex.current[item.wiki] ?? -1);
  }, [item]);

  return (
    <>
      <div className={`brain-stage ${dimmed ? "dimmed" : ""}`} ref={host}>
        <div className="brain-labels" ref={labels} />
        {failed && <div className="brain-fallback" />}
      </div>
      {status && (
        <div className={`neuro-loading ${status.pct >= 100 ? "done" : ""}`}>
          <div className="neuro-loading-title">KBOS</div>
          <div className="neuro-loading-bar"><div style={{ width: `${status.pct}%` }} /></div>
          <div className="neuro-loading-msg">{status.msg}…</div>
        </div>
      )}
      {selected && !dimmed && (
        <div className="glass region-card fade" style={{ ["--c" as any]: REGION[selected].color }}>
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
