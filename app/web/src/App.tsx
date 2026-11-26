import { useEffect, useState } from "react";
import { NavLink, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { ChevronDown, ChevronRight, Settings as Cog, X } from "lucide-react";
import { SECTIONS } from "./lib/nav";
import { api, loadConfig } from "./lib/api";
import { useSettings } from "./store/settings";
import { NotFound, Toasts } from "./components/ui";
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
  const inside = loc.pathname === "/brain";          // the full brain: regions, the brains inside it, senses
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
  // a client's KBOS ([assistant] in its settings) shows the client's name, letter and colour instead of KBOS's
  const brand = config?.brand;
  const brandName = brand?.organization || brand?.name || "";
  useEffect(() => {
    document.title = brandName || "KBOS";
    const root = document.documentElement.style;
    const hex = brand?.accent || "";
    if (hex) {
      const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
      root.setProperty("--accent", hex);
      root.setProperty("--accent-soft", `rgba(${r}, ${g}, ${b}, 0.12)`);
    } else {
      root.removeProperty("--accent");
      root.removeProperty("--accent-soft");
    }
  }, [brandName, brand?.accent]);
  useEffect(() => {
    if (!personal || !config) return;
    const poll = () => {
      api<any[]>("/api/workers").then((t) => setWaiting(t.filter((x) => x.status === "awaiting_input").length)).catch(() => {});   // quiet on purpose: a 5 s badge poll; a server that can't be reached already shows in the banner
      api<{ waiting_on_you: number }>("/api/board?status=waiting").then((b) => setBoardWaiting(b.waiting_on_you)).catch(() => {});   // quiet on purpose: a 5 s badge poll; a server that can't be reached already shows in the banner
    };
    poll();
    const t = setInterval(poll, 5000);
    return () => clearInterval(t);
  }, [personal, config]);

  return (
    <div className="neuro-shell">
      <BrainCanvas mode={inside ? "full" : home && personal ? "presence" : "dimmed"} />

      <nav className="glass rail">
        <button className="rail-brand" onClick={() => nav("/")} title={brandName ? `${brandName} — powered by KBOS` : "KBOS — your trusted memory"}>{(brandName || "K").charAt(0).toUpperCase()}</button>
        {SECTIONS.map((sec) => {
          const items = sec.items.filter((n) => personal || !n.personal);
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
            <Route path="/research" element={<Research />} />
            <Route path="/compare" element={<Compare />} />
            <Route path="/board" element={<Board />} />
            <Route path="/connections" element={<Connections />} />
            <Route path="/workers" element={<Workers />} />
            <Route path="/council" element={<Council />} />
            <Route path="/loop" element={<Loop />} />
            <Route path="/station" element={<Station />} />
            <Route path="/pocket" element={<Pocket />} />
            <Route path="/today" element={<Today />} />
            <Route path="/knowledge" element={<Knowledge />} />
            <Route path="/wiki" element={<Wiki />} />
            <Route path="/jobs" element={<Jobs />} />
            <Route path="/files" element={<Files />} />
            <Route path="/memory" element={<Memory />} />
            <Route path="/agents" element={<Agents />} />
            <Route path="/evals" element={<Evals />} />
            <Route path="/contextlab" element={<ContextLab />} />
            <Route path="/brainmap" element={<div className="page page-narrow"><BrainMap /></div>} />
            <Route path="/settings" element={<Settings />} />
            <Route path="*" element={<NotFound />} />
          </Routes>
        </main>
      )}
      {personal && <ItemReader />}
      {personal && <JobsPill />}
      <Toasts />
    </div>
  );
}
