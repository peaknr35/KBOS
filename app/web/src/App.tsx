import { useEffect, useState } from "react";
import { NavLink, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { Activity, BookOpenText, Bot, Brain, BrainCircuit, Cable, CalendarCheck, Columns3, FlaskConical, FolderKanban, FolderLock, FlaskRound, Gavel, Library, MessageSquare, Microscope, Repeat, Settings as Cog, Smartphone, Users, Warehouse, X } from "lucide-react";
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

// Each nav item is tied to the brain region it lives in (hover shows it; the region lights up).
const NAV = [
  { to: "/", label: "Assistant", icon: MessageSquare, region: "broca" },
  { to: "/brain", label: "Look inside the brain", icon: BrainCircuit, region: "thalamus", personal: true },
  { to: "/research", label: "Research", icon: FlaskConical, region: "prefrontal" },
  { to: "/board", label: "Board", icon: FolderKanban, region: "prefrontal", personal: true, boardBadge: true },
  { to: "/workers", label: "Workers", icon: Users, region: "cerebellum", personal: true, badge: true },
  { to: "/council", label: "Council", icon: Gavel, region: "prefrontal", personal: true },
  { to: "/loop", label: "Loop", icon: Repeat, region: "cingulate", personal: true },
  { to: "/station", label: "Station", icon: Warehouse, region: "cerebellum", personal: true },
  { to: "/pocket", label: "Pocket", icon: Smartphone, region: "cerebellum", personal: true },
  { to: "/today", label: "Today", icon: CalendarCheck, region: "prefrontal", personal: true },
  { to: "/knowledge", label: "Knowledge", icon: Library, region: "temporal", personal: true },
  { to: "/wiki", label: "Wiki", icon: BookOpenText, region: "temporal", personal: true },
  { to: "/memory", label: "Memory", icon: Brain, region: "hippocampus", personal: true },
  { to: "/compare", label: "Compare", icon: Columns3, region: "brainstem" },
  { to: "/agents", label: "Agents", icon: Bot, region: "motor", personal: true },
  { to: "/evals", label: "Evals", icon: FlaskRound, region: "cingulate", personal: true },
  { to: "/contextlab", label: "Context Lab", icon: Microscope, region: "cingulate", personal: true },
  { to: "/jobs", label: "Jobs", icon: Activity, region: "occipital", personal: true, jobs: true },
  { to: "/files", label: "Files", icon: FolderLock, region: "hippocampus", personal: true },
  { to: "/connections", label: "Connections", icon: Cable, region: "thalamus", personal: true },
] as const;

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
      api<any[]>("/api/workers").then((t) => setWaiting(t.filter((x) => x.status === "awaiting_input").length)).catch(() => {});
      api<{ waiting_on_you: number }>("/api/board?status=waiting").then((b) => setBoardWaiting(b.waiting_on_you)).catch(() => {});
    };
    poll();
    const t = setInterval(poll, 5000);
    return () => clearInterval(t);
  }, [personal, config]);

  return (
    <div className="neuro-shell">
      <BrainCanvas mode={inside ? "full" : home && personal ? "presence" : "dimmed"} />

      <nav className="glass rail">
        <button className="rail-brand" onClick={() => nav("/")} title="KBOS — your second brain">K</button>
        {NAV.filter((n) => personal || !("personal" in n && n.personal)).map((n) => (
          <NavLink key={n.to} to={n.to} end={n.to === "/"} className={({ isActive }) => `rail-link ${isActive ? "active" : ""}`} data-tip={n.label}>
            <n.icon size={19} />
            {"badge" in n && waiting > 0 && <span className="rail-badge">{waiting}</span>}
            {"boardBadge" in n && boardWaiting > 0 && <span className="rail-badge">{boardWaiting}</span>}
            {"jobs" in n && runningJobs > 0 && <span className="rail-badge rail-badge-jobs">{runningJobs}</span>}
          </NavLink>
        ))}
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
          </Routes>
        </main>
      )}
      {personal && <ItemReader />}
      {personal && <JobsPill />}
      <Toasts />
    </div>
  );
}
