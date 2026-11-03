import { useEffect, useState } from "react";
import { NavLink, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { ChevronDown, ChevronRight, Settings as Cog, X } from "lucide-react";
import { SECTIONS, included } from "./lib/nav";
import { api, loadConfig } from "./lib/api";
import { useSettings } from "./store/settings";
import { Toasts } from "./components/ui";
import { BrainCanvas } from "./brain/BrainCanvas";
import { NeuralStats, RegionsPanel } from "./brain/panels";
import { startBrainFeed } from "./brain/feed";
import { useBrainUI } from "./brain/bus";
import { ItemReader } from "./brain/ItemReader";
import { Wiki } from "./screens/Wiki";
import { Jobs } from "./screens/Jobs";
import { JobsPill } from "./components/JobsPill";
import { isRunning, useJobs } from "./brain/feed";
import { Ask } from "./screens/Ask";
import { Research } from "./screens/Research";
import { Compare } from "./screens/Compare";
import { Workers } from "./screens/Workers";
import { Knowledge } from "./screens/Knowledge";
import { Memory } from "./screens/Memory";
import { Today } from "./screens/Today";
import { Agents } from "./screens/Agents";
import { Evals } from "./screens/Evals";
import { Settings } from "./screens/Settings";
import { Files } from "./screens/Files";
import { Board } from "./screens/Board";
import { Connections } from "./screens/Connections";
import { Council } from "./screens/Council";
import { Loop } from "./screens/Loop";
import { Pocket } from "./screens/Pocket";
import { Station } from "./screens/Station";
import { ContextLab } from "./screens/ContextLab";
import { BrainMap } from "./brain/BrainMap";
import { Assistant } from "./components/Assistant";


export function App() {
  const { config, apiToken, serverUrl } = useSettings();
  const [err, setErr] = useState<string | null>(null);
  const [waiting, setWaiting] = useState(0);
  const [boardWaiting, setBoardWaiting] = useState(0);
  const loc = useLocation();
  const nav = useNavigate();
  const select = useBrainUI((s) => s.select);
  const personal = config?.mode !== "public";
  const home = loc.pathname === "/";
  const addons = config?.addons;
  const has = (name: string) => !!addons && (addons.includes(name) || addons.includes("all"));   // Slim Core (M68)
  const inside = loc.pathname === "/brain" && has("brain");   // the full brain: regions, the brains inside it, senses
  const runningJobs = Object.values(useJobs((s) => s.jobs)).filter(isRunning).length;
  // Lab starts folded; your choice is remembered in this browser (a convenience, never needed)
  const [open, setOpen] = useState<Record<string, boolean>>(() => {
    try { return JSON.parse(localStorage.getItem("kbos.navOpen") || "{}"); } catch { return {}; }
  });
  const toggle = (k: string) => setOpen((o) => {
    const next = { ...o, [k]: !(o[k] ?? false) };
    try { localStorage.setItem("kbos.navOpen", JSON.stringify(next)); } catch { /* private mode */ }
    return next;
  });

  useEffect(() => {
    loadConfig()
      .then((cfg) => { setErr(null); startBrainFeed(cfg.mode !== "public"); })
      .catch((e) => setErr(e.status === 401 ? "This server needs your API token — add it in Settings." : `Can't reach the KBOS server: ${e.message}`));
  }, [apiToken, serverUrl]);
  // keyboard: "/" = ask (from anywhere), Esc = close the reader, then the open screen
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const typing = /^(INPUT|TEXTAREA|SELECT)$/.test((e.target as HTMLElement)?.tagName) || (e.target as HTMLElement)?.isContentEditable;
      if (e.key === "/" && !typing) {
        e.preventDefault();
        if (loc.pathname !== "/") nav("/");
        setTimeout(() => (document.querySelector(".ask-layer textarea, textarea") as HTMLTextAreaElement | null)?.focus(), 50);
      } else if (e.key === "Escape") {
        if (useBrainUI.getState().item) useBrainUI.getState().openItem(null);
        else if (loc.pathname !== "/" && !typing) nav("/");
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [loc.pathname]); // eslint-disable-line
  useEffect(() => {
    document.documentElement.dataset.theme = "dark";
    if (!inside) select(null);
  }, [inside]); // eslint-disable-line
  useEffect(() => {
    if (!personal || !config) return;
    const poll = () => {
      if (has("crew")) api<any[]>("/api/workers").then((t) => setWaiting(t.filter((x) => x.status === "awaiting_input").length)).catch(() => {});
      if (has("board")) api<{ waiting_on_you: number }>("/api/board?status=waiting").then((b) => setBoardWaiting(b.waiting_on_you)).catch(() => {});
    };
    poll();
    const t = setInterval(poll, 5000);
    return () => clearInterval(t);
  }, [personal, config]);

  return (
    <div className="neuro-shell">
      {has("brain") && <BrainCanvas mode={inside ? "full" : home && personal ? "presence" : "dimmed"} />}

      <nav className="glass rail">
        <button className="rail-brand" onClick={() => nav("/")} title="KBOS — your trusted memory">K</button>
        {SECTIONS.map((sec) => {
          const items = sec.items.filter((n) => (personal || !n.personal) && included(n, addons));
          if (!items.length) return null;
          const here = items.some((n) => (n.to === "/" ? loc.pathname === "/" : loc.pathname.startsWith(n.to)));
          const shown = !sec.folded || open[sec.key] || here;
          return (
            <div key={sec.key} className="rail-section" role="group" aria-label={sec.label}>
              {sec.folded ? (
                <button className="rail-heading" onClick={() => toggle(sec.key)} aria-expanded={shown} title={`${sec.label}: ${shown ? "fold away" : "show"}`}>
                  {shown ? <ChevronDown size={10} /> : <ChevronRight size={10} />}{sec.short}
                </button>
              ) : <span className="rail-heading" title={sec.label}>{sec.short}</span>}
              {shown && items.map((n) => (
                <NavLink key={n.to} to={n.to} end={n.to === "/"} className={({ isActive }) => `rail-link ${isActive ? "active" : ""}`} data-tip={n.label} aria-label={n.label}>
                  <n.icon size={19} />
                  {n.badge && waiting > 0 && <span className="rail-badge">{waiting}</span>}
                  {n.boardBadge && boardWaiting > 0 && <span className="rail-badge">{boardWaiting}</span>}
                  {n.jobs && runningJobs > 0 && <span className="rail-badge rail-badge-jobs">{runningJobs}</span>}
                </NavLink>
              ))}
            </div>
          );
        })}
        <span className="spacer" />
        <NavLink to="/settings" className={({ isActive }) => `rail-link ${isActive ? "active" : ""}`} data-tip="Settings"><Cog size={19} /></NavLink>
      </nav>

      {err && (
        <div className="glass error-float">
          {err}
          {serverUrl && (
            <div className="row" style={{ marginTop: 8 }}>
              <span className="small muted">Using server URL from Settings: {serverUrl}</span>
              <button className="btn btn-sm" onClick={() => useSettings.getState().set({ serverUrl: "" })}>Use this site instead</button>
            </div>
          )}
          {err.includes("token") && (
            <form className="row" style={{ marginTop: 8, flexWrap: "nowrap" }} onSubmit={(e) => {
              e.preventDefault();
              const v = (new FormData(e.currentTarget).get("t") as string || "").trim();
              if (v) useSettings.getState().set({ apiToken: v });
            }}>
              <input className="input" name="t" type="password" placeholder="KBOS_API_TOKEN from your .env" style={{ height: 32 }} autoFocus />
              <button className="btn btn-primary btn-sm">Connect</button>
            </form>
          )}
        </div>
      )}

      {home || inside ? (
        <>
          {home && personal && <Assistant />}
          {inside && personal && <NeuralStats />}
          {inside && personal && <RegionsPanel />}
          <Ask />
        </>
      ) : (
        <main className="glass drawer fade" key={loc.pathname}>
          <button className="btn btn-ghost btn-icon drawer-close" onClick={() => nav("/")} aria-label="Back to the brain" title="Back to the brain"><X size={18} /></button>
          <Routes>
            {has("crew") && <Route path="/research" element={<Research />} />}
            <Route path="/compare" element={<Compare />} />
            {has("board") && <Route path="/board" element={<Board />} />}
            <Route path="/connections" element={<Connections />} />
            {has("crew") && <Route path="/workers" element={<Workers />} />}
            {has("council") && <Route path="/council" element={<Council />} />}
            {has("loop") && <Route path="/loop" element={<Loop />} />}
            {has("loop") && <Route path="/station" element={<Station />} />}
            <Route path="/pocket" element={<Pocket />} />
            <Route path="/today" element={<Today />} />
            <Route path="/knowledge" element={<Knowledge />} />
            {has("wiki") && <Route path="/wiki" element={<Wiki />} />}
            <Route path="/jobs" element={<Jobs />} />
            <Route path="/files" element={<Files />} />
            <Route path="/memory" element={<Memory />} />
            {has("crew") && <Route path="/agents" element={<Agents />} />}
            <Route path="/evals" element={<Evals />} />
            {has("contextlab") && <Route path="/contextlab" element={<ContextLab />} />}
            {has("brain") && <Route path="/brainmap" element={<div className="page page-narrow"><BrainMap /></div>} />}
            <Route path="/settings" element={<Settings />} />
          </Routes>
        </main>
      )}
      {personal && <ItemReader />}
      {personal && <JobsPill />}
      <Toasts />
    </div>
  );
}
