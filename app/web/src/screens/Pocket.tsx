import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { CalendarCheck, Inbox as InboxIcon, Loader2, Play, Repeat, Smartphone, Users } from "lucide-react";
import { api } from "../lib/api";
import { useLoad } from "../lib/useLoad";
import type { RunEvent, Task } from "../lib/types";
import { onActivity, useLive } from "../brain/feed";
import { BrainMap } from "../brain/BrainMap";
import { ago } from "../lib/format";
import { useResearch } from "../store/research";
import { Markdown } from "../components/Markdown";
import { LoadError, toast, pressable } from "../components/ui";
import { InboxPanel, Roster, type InboxItem } from "./Workers";
import { MemoryToCheck } from "../components/TrustReview";
import { ThisPhone } from "../components/ThisPhone";

type Team = { key: string; name: string; vars: Record<string, { help: string; required: boolean }> };
// worker chatter that changes nothing on this screen; everything else refreshes it
const NOISE = new Set(["step", "tool", "source", "usage", "context", "stage"]);
const SHOWN = new Set(["question", "done", "error", "artifact", "memory", "ingest", "insight"]);
const ICON: Record<string, string> = { question: "❓", done: "✓", error: "✗", artifact: "📄", memory: "🧠", ingest: "📥", insight: "💡" };

/** Pocket Mission Control: the phone home (the installed app opens here). What waits on you, who's working, start a
 *  team or a loop, today's spend and the latest daily log — big targets, one column. */
export function Pocket() {
  const [spend, setSpend] = useState<any>(null);
  const [log, setLog] = useState<{ name?: string; markdown?: string }>({});
  const [team, setTeam] = useState("");
  const [vars, setVars] = useState<Record<string, string>>({});
  const [loopTask, setLoopTask] = useState({ task: "", done: "" });
  const [only, setOnly] = useState("");
  const [busy, setBusy] = useState(false);
  const [showLog, setShowLog] = useState(false);
  const [note, setNote] = useState("");
  const nav = useNavigate();
  const { select, watch } = useResearch();

  const live = useLive((s) => s.connected);
  const [recent, setRecent] = useState<RunEvent[]>([]);
  // what waits on you and who is working: a failure shows (with Retry), never "Nothing is waiting on you"
  const main = useLoad(() => Promise.all([api<InboxItem[]>("/api/inbox"), api<Task[]>("/api/workers")]).then(([inbox, tasks]) => ({ inbox, tasks })));
  const inbox = main.data?.inbox || [];
  const tasks = main.data?.tasks || [];
  const tm = useLoad(() => api<Team[]>("/api/teams"));
  const teams = tm.data || [];
  const loadSpend = () => api("/api/spend").then(setSpend).catch(() => {});   // quiet on purpose: only the spend badge in the header
  const load = () => { main.reload(); loadSpend(); };
  // Live: anything that happens on any device (a run finishing, a question for you, a capture, a memory) refreshes
  // this screen at once, and the meaningful ones show under "Just now". Polling stays as a slow safety net.
  useEffect(() => {
    let timer: ReturnType<typeof setTimeout> | null = null;
    const soon = () => { if (!timer) timer = setTimeout(() => { timer = null; load(); }, 400); };
    const off = onActivity((e) => {
      if (!NOISE.has(e.type)) soon();
      if (SHOWN.has(e.type) && e.message) setRecent((r) => [e, ...r.filter((x) => x.id !== e.id)].slice(0, 8));
      if (e.type === "wiki" || e.type === "sleep") api("/api/daily-log").then(setLog).catch(() => {});   // quiet on purpose: the daily log card is optional
    });
    const back = () => { if (document.visibilityState === "visible") load(); };
    document.addEventListener("visibilitychange", back);
    return () => { off(); document.removeEventListener("visibilitychange", back); if (timer) clearTimeout(timer); };
  }, []);
  useEffect(() => {
    loadSpend();
    api("/api/daily-log").then(setLog).catch(() => {});   // quiet on purpose: the daily log card is optional
    const shared = new URLSearchParams(window.location.search).get("captured");   // back from Share → KBOS
    if (shared) {
      toast(shared === "nothing" ? "Nothing to capture in what you shared" : shared === "memory" ? "Saved to memory" : "Saved to your notes",
        shared === "nothing" ? "bad" : "ok");
      window.history.replaceState(null, "", "/pocket");
    }
    const t = setInterval(load, 15000);          // the live feed refreshes at once; this only catches a missed event
    return () => clearInterval(t);
  }, []);
  const openRun = (runId: string, kind?: string) => {
    if (kind === "council") return nav(`/council?run=${runId}`);
    if (kind === "loop") return nav(`/loop?run=${runId}`);
    select({ kind: "run", id: runId }); watch(runId); nav("/research");
  };
  const picked = teams.find((t) => t.key === team);
  const runTeam = async () => {
    setBusy(true);
    try {
      const r = await api<any>(`/api/teams/${team}/run`, { body: { vars } });
      toast(`${picked?.name} started`, "ok");
      openRun(r.id);
    } catch (e: any) { toast(e.message, "bad"); } finally { setBusy(false); }
  };
  const runLoop = async () => {
    setBusy(true);
    try {
      const r = await api<any>("/api/loops", { body: loopTask });
      toast("Loop started", "ok");
      nav(`/loop?run=${r.id}`);
    } catch (e: any) { toast(e.message, "bad"); } finally { setBusy(false); }
  };
  const capture = async () => {
    try {
      const isLink = /^https?:\/\/\S+$/i.test(note.trim());
      const r = await api<any>("/api/pocket/capture", { body: isLink ? { url: note.trim() } : { text: note } });
      toast(r.saved_as === "memory" ? `Memory: ${r.action}` : "Saved to your notes", "ok");
      setNote("");
    } catch (e: any) { toast(e.message, "bad"); }
  };
  const working = tasks.filter((t) => t.status === "running").length;

  return (
    <div className="page pocket">
      <div className="row pocket-head">
        <Smartphone size={18} /><h1 style={{ margin: 0 }}>Pocket</h1><span className="spacer" />
        {spend && <span className="badge" title="model spend, last 24 h">${(spend.cost_usd ?? 0).toFixed(2)}{spend.daily_usd ? ` / $${spend.daily_usd}` : ""}</span>}
        <span className={`badge ${working ? "badge-accent" : ""}`}>{working} working</span>
        <span className={`live-dot ${live ? "on" : ""}`} title={live ? "Live: updates the moment anything changes" : "Reconnecting…"}>{live ? "Live" : "…"}</span>
      </div>
      {recent.length > 0 && (
        <div className="card card-tight pocket-card">
          <div className="small muted">Just now</div>
          {recent.map((e) => (
            <div key={e.id} className="row small pocket-event" {...pressable(() => { if (e.run_id && e.run_id !== "_system") openRun(e.run_id); })}>
              <span>{ICON[e.type] || "•"}</span><span className="ellipsis" style={{ flex: 1 }}>{e.message}</span><span className="muted">{ago(e.created_at)}</span>
            </div>
          ))}
        </div>
      )}
      {main.error && <LoadError what="what waits on you and who is working" error={main.error} retry={main.retry} busy={main.loading} />}
      {!main.data && !main.error && <div className="card card-tight small muted"><Loader2 size={14} className="spin" /></div>}
      {main.data && !main.error && inbox.length === 0 && <div className="card card-tight small muted">Nothing is waiting on you.</div>}
      <InboxPanel items={inbox} reload={load} openRun={openRun} />
      <MemoryToCheck />
      <ThisPhone compact />
      {tasks.length > 0 && <Roster tasks={tasks} only={only} setOnly={(a) => { setOnly(a); nav("/workers"); }} />}

      <BrainMap compact />

      <div className="card col pocket-card">
        <b><InboxIcon size={15} /> Capture</b>
        <textarea className="input" rows={2} placeholder='A note, a link, or "Remember that…"' value={note} onChange={(e) => setNote(e.target.value)} />
        <button className="btn btn-primary" disabled={!note.trim()} onClick={capture}>Save to KBOS</button>
        <span className="small muted">Or share from any app: on Android, Share → KBOS (once it's on your home screen); on iPhone, the
          "Save to KBOS" Shortcut (Connections → This phone).</span>
      </div>

      <div className="card col pocket-card">
        <b><Users size={15} /> Start a team</b>
        {tm.error && <LoadError what="your teams" error={tm.error} retry={tm.retry} busy={tm.loading} />}
        <select className="select" value={team} onChange={(e) => { setTeam(e.target.value); setVars({}); }}>
          <option value="">Pick a team…</option>
          {teams.map((t) => <option key={t.key} value={t.key}>{t.name}</option>)}
        </select>
        {picked && Object.entries(picked.vars).map(([k, v]) => (
          <input key={k} className="input" placeholder={`${k}${v.required ? "" : " (optional)"}: ${v.help}`} value={vars[k] || ""}
            onChange={(e) => setVars({ ...vars, [k]: e.target.value })} />
        ))}
        <button className="btn btn-primary" disabled={!picked || busy || Object.entries(picked.vars).some(([k, v]) => v.required && !(vars[k] || "").trim())}
          onClick={runTeam}>{busy ? <Loader2 size={15} className="spin" /> : <Play size={15} />} Run it</button>
      </div>

      <div className="card col pocket-card">
        <b><Repeat size={15} /> Start a loop</b>
        <textarea className="input" rows={2} placeholder="What to make" value={loopTask.task} onChange={(e) => setLoopTask({ ...loopTask, task: e.target.value })} />
        <textarea className="input" rows={2} placeholder='What "done" means' value={loopTask.done} onChange={(e) => setLoopTask({ ...loopTask, done: e.target.value })} />
        <button className="btn btn-primary" disabled={busy || loopTask.task.trim().length < 5 || loopTask.done.trim().length < 10} onClick={runLoop}>
          <Play size={15} /> Loop until it passes</button>
      </div>

      {log.markdown && (
        <div className="card pocket-card">
          <button className="row btn-ghost" style={{ width: "100%", background: "none", border: 0, padding: 0, color: "inherit", cursor: "pointer" }}
            onClick={() => setShowLog(!showLog)}>
            <CalendarCheck size={15} /><b>{log.name?.replace("daily-log-", "Daily log ")}</b><span className="spacer" /><span className="small muted">{showLog ? "hide" : "show"}</span>
          </button>
          {showLog && <Markdown text={log.markdown} />}
        </div>
      )}
    </div>
  );
}
