import { useEffect, useMemo, useState } from "react";
import { Ban, Check, Eye, FlaskConical, Loader2, MessageSquareReply, Presentation, Rocket, Wand2, Zap } from "lucide-react";
import { useResearch, type LiveSession, type RunView } from "../store/research";
import { useSettings } from "../store/settings";
import { api, useSignedUrl } from "../lib/api";
import { useLoad } from "../lib/useLoad";
import { ago, ms, tokens, usd } from "../lib/format";
import type { Persona } from "../lib/types";
import { StageBar, Timeline } from "../components/Timeline";
import { SourceCards } from "../components/Sources";
import { Markdown } from "../components/Markdown";
import { ExportMenu } from "../components/ExportMenu";
import { RunFiles } from "../components/RunFiles";
import { ModelPicker } from "../components/ModelPicker";
import { Empty, LoadError, Modal, StatusBadge, toast } from "../components/ui";

const NO_RUNS: any[] = [];

export function Research() {
  const st = useResearch();
  const { config } = useSettings();
  const personal = config?.mode !== "public";
  const [goal, setGoal] = useState("");
  const [persona, setPersona] = useState("researcher");
  const [mode, setMode] = useState<"background" | "live">(personal ? "background" : "live");
  const [personas, setPersonas] = useState<Persona[]>([]);
  const [busy, setBusy] = useState(false);

  const selectedStatus = st.selected?.kind === "run" ? st.runs[st.selected.id]?.run?.status : undefined;
  useEffect(() => {
    api<Persona[]>("/api/personas").then((p) => setPersonas(p.filter((x) => x.role === "researcher"))).catch(() => {});   // quiet on purpose: the persona picker is optional; without it a run uses the default researcher
  }, []);
  const hist = useLoad<any[]>(() => (personal ? api("/api/runs") : Promise.resolve(NO_RUNS)), [personal, st.selected, selectedStatus]);
  const runs = hist.data ?? NO_RUNS;

  // Re-subscribe to any unfinished durable run after navigation or reload.
  useEffect(() => {
    Object.values(st.runs).forEach((v) => v.run && !["done", "failed", "canceled"].includes(v.run.status) && st.watch(v.run.id));
  }, []); // eslint-disable-line

  const start = async () => {
    if (goal.trim().length < 3) return;
    setBusy(true);
    try {
      if (mode === "background" && personal) await st.startRun(goal.trim(), persona);
      else st.startLive(goal.trim(), persona);
      setGoal("");
    } catch (e: any) {
      toast(e.message, "bad");
    } finally {
      setBusy(false);
    }
  };

  const brainstorm = async () => {
    if (goal.trim().length < 3) return;
    setBusy(true);
    try {
      const { spec } = await api<{ spec: string }>("/api/brainstorm", { body: { idea: goal.trim() } });
      setGoal(spec);
      toast("Spec drafted — edit it, then start (it will run as written).", "ok");
    } catch (e: any) {
      toast(e.message, "bad");
    } finally {
      setBusy(false);
    }
  };

  const isSpec = goal.trim().startsWith("# ") && /## Research questions/i.test(goal);
  const items = useMemo(() => {
    const live = st.liveOrder.map((id) => st.live[id]).filter(Boolean).map((l) => ({ kind: "live" as const, id: l.id, title: l.question, status: l.status, at: new Date(l.startedAt).toISOString() }));
    const durable = runs.map((r) => ({ kind: "run" as const, id: r.id, title: r.goal, status: r.status, at: r.created_at }));
    return [...live, ...durable].sort((a, b) => b.at.localeCompare(a.at));
  }, [st.live, st.liveOrder, runs]);

  return (
    <div className="research">
      <aside className="research-list">
        <div className="small muted" style={{ padding: "0 6px 6px" }}>Research history</div>
        {hist.error && <LoadError what="your past runs" error={hist.error} retry={hist.retry} busy={hist.loading} />}
        {items.length === 0 && !hist.error && <div className="small muted" style={{ padding: 6 }}>Nothing yet.</div>}
        {items.map((it) => (
          <button
            key={it.kind + it.id}
            className={`research-item ${st.selected?.id === it.id ? "active" : ""}`}
            onClick={() => {
              st.select({ kind: it.kind, id: it.id });
              if (it.kind === "run") st.watch(it.id);
            }}
          >
            <span className="t">{it.title}</span>
            <span className="row small muted" style={{ gap: 6 }}>
              <StatusBadge status={it.status} /> {it.kind === "live" ? <Zap size={11} /> : <Rocket size={11} />} {ago(it.at)}
            </span>
          </button>
        ))}
      </aside>

      <div className="research-body">
        <div className="page-narrow">
          <div className="card" style={{ marginBottom: 22 }}>
            <textarea
              className="textarea"
              style={{ minHeight: isSpec ? 200 : 80, border: 0, background: "transparent", padding: 0, boxShadow: "none" }}
              placeholder='Give me a goal — e.g. "Research the current state of quantum computing and write a summary report" or "Create a demo presentation for my project"'
              value={goal}
              onChange={(e) => setGoal(e.target.value)}
            />
            <div className="row" style={{ marginTop: 10 }}>
              <ModelPicker />
              {personas.length > 1 && (
                <span className="pill"><FlaskConical size={13} />
                  <select value={persona} onChange={(e) => setPersona(e.target.value)}>
                    {personas.map((p) => <option key={p.name} value={p.name}>{p.name}</option>)}
                  </select>
                </span>
              )}
              {personal && (
                <div className="tabs" title="Background runs survive closing the browser; live runs stream in this tab">
                  <button className={`tab ${mode === "background" ? "active" : ""}`} onClick={() => setMode("background")}><Rocket size={12} /> Background</button>
                  <button className={`tab ${mode === "live" ? "active" : ""}`} onClick={() => setMode("live")}><Zap size={12} /> Live</button>
                </div>
              )}
              <span className="spacer" />
              <button className="btn btn-sm" onClick={brainstorm} disabled={busy || goal.trim().length < 3} title="Turn a rough idea into a short spec you can edit"><Wand2 size={14} /> Brainstorm spec</button>
              <button className="btn btn-primary btn-sm" onClick={start} disabled={busy || goal.trim().length < 3}>
                {busy ? <Loader2 size={14} className="spin" /> : <Rocket size={14} />} {isSpec ? "Dispatch spec" : "Start research"}
              </button>
            </div>
          </div>

          {!st.selected && (
            <Empty icon={<FlaskConical size={34} />} title="Deep research">
              A director writes a short spec, researchers gather evidence from your notes and the web, a writer drafts the
              report and a verifier checks every citation — you watch each step live.
            </Empty>
          )}
          {st.selected?.kind === "live" && st.live[st.selected.id] && <LiveView s={st.live[st.selected.id]} />}
          {st.selected?.kind === "run" && <RunViewPanel id={st.selected.id} view={st.runs[st.selected.id]} />}
        </div>
      </div>
    </div>
  );
}

function ReportBlock({ title, markdown, sources, htmlSrc, htmlDoc }: { title: string; markdown: string; sources: any[]; htmlSrc?: string; htmlDoc?: string | null }) {
  const [hl, setHl] = useState<string | null>(null);
  const [preview, setPreview] = useState(false);
  return (
    <div className="col" style={{ gap: 14 }}>
      <div className="row">
        <h2 style={{ margin: 0, fontSize: 20, letterSpacing: "-0.02em", flex: 1 }}>{title}</h2>
        {(htmlSrc || htmlDoc) && <button className="btn btn-sm" onClick={() => setPreview(true)}><Presentation size={14} /> Open presentation</button>}
        <ExportMenu title={title} markdown={markdown} sources={sources} />
      </div>
      <div className="report"><Markdown text={markdown} onCite={(id) => { setHl(id); document.getElementById(`src-${id}`)?.scrollIntoView({ behavior: "smooth", block: "nearest" }); }} /></div>
      <SourceCards items={sources} highlight={hl} onSelect={setHl} />
      {preview && (
        <Modal title={<><Presentation size={15} style={{ verticalAlign: -2 }} /> {title}</>} onClose={() => setPreview(false)} wide>
          {htmlSrc ? <iframe src={htmlSrc} sandbox="allow-scripts" title="presentation" /> : <iframe srcDoc={htmlDoc || ""} sandbox="allow-scripts" title="presentation" />}
        </Modal>
      )}
    </div>
  );
}

function LiveView({ s }: { s: LiveSession }) {
  return (
    <div className="col fade" style={{ gap: 18 }}>
      <div className="row">
        <h2 style={{ margin: 0, fontSize: 18, flex: 1 }}>{s.question}</h2>
        <StatusBadge status={s.status} />
      </div>
      <StageBar stage={s.stage} done={s.status === "done"} />
      {s.error && <div className="error-box">{s.error}</div>}
      {s.report ? (
        <ReportBlock title={s.report.title} markdown={s.report.markdown} sources={s.sources} htmlDoc={s.report.html} />
      ) : (
        s.sources.length > 0 && <SourceCards items={s.sources} />
      )}
      <details className="thinking" open={s.status === "running"}>
        <summary><Eye size={14} /> What the agents did ({s.events.length} steps){s.elapsedMs ? ` · ${ms(s.elapsedMs)} · ${tokens(s.tokens)} tokens · ${usd(s.cost)}` : ""}</summary>
        <div style={{ padding: "4px 12px 12px" }}><Timeline events={s.events} compact /></div>
      </details>
    </div>
  );
}

/** "Keep as a lesson": your feedback rewrites this report AND becomes a standing rule, so the next runs start from it. */
function KeepLesson({ runId, onDone }: { runId: string; onDone: () => void }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const keep = async (revise: boolean) => {
    setBusy(true);
    try {
      const r = await api<any>(`/api/runs/${runId}/keep`, { body: { feedback: text, revise } });
      toast(`Kept as a lesson for ${r.scope}${r.revising ? " — rewriting this report with it" : ""}`, "ok");
      setText("");
      onDone();
    } catch (e: any) { toast(e.message, "bad"); } finally { setBusy(false); }
  };
  return (
    <div className="card card-tight">
      <div className="small" style={{ marginBottom: 6 }}><b>Teach the agents</b> <span className="muted">— what should every run like this do differently?</span></div>
      <div className="row" style={{ flexWrap: "nowrap" }}>
        <input className="input" style={{ height: 32 }} placeholder="e.g. Lead with the numbers, then the story" value={text} onChange={(e) => setText(e.target.value)} />
        <button className="btn btn-sm btn-primary" disabled={busy || text.trim().length < 4} onClick={() => keep(true)}>Revise + keep</button>
        <button className="btn btn-sm" disabled={busy || text.trim().length < 4} onClick={() => keep(false)}>Just keep</button>
      </div>
    </div>
  );
}

function RunViewPanel({ id, view }: { id: string; view?: RunView }) {
  const { refreshRun } = useResearch();
  const run = view?.run;
  const [answer, setAnswer] = useState("");
  const pendingApproval = run?.approvals?.find((a) => !a.decision);
  const waitingTask = run?.tasks?.find((t) => t.status === "awaiting_input");
  const reportArt = run?.artifacts?.filter((a) => a.kind === "report").slice(-1)[0];
  const htmlArt = run?.artifacts?.filter((a) => a.kind === "html").slice(-1)[0];
  const htmlSrc = useSignedUrl(htmlArt ? `/api/artifacts/${htmlArt.id}` : undefined);   // never the token in a URL

  useEffect(() => {
    if (pendingApproval?.kind === "spec") setAnswer(run?.spec || "");
    else setAnswer("");
  }, [pendingApproval?.id, waitingTask?.id]); // eslint-disable-line

  if (!run) return <div className="muted"><Loader2 size={14} className="spin" /> Loading run…</div>;

  const reply = async (text: string) => {
    try {
      await api(`/api/runs/${id}/answers`, { body: { answer: text, task_id: pendingApproval ? null : waitingTask?.id } });
      toast("Sent — the workers will pick it up.", "ok");
      refreshRun(id);
    } catch (e: any) {
      toast(e.message, "bad");
    }
  };

  return (
    <div className="col fade" style={{ gap: 18 }}>
      <div className="row">
        <h2 style={{ margin: 0, fontSize: 18, flex: 1 }}>{run.goal.split("\n")[0].replace(/^#\s*/, "")}</h2>
        <StatusBadge status={run.status} />
        {!["done", "failed", "canceled"].includes(run.status) && (
          <button className="btn btn-sm btn-ghost btn-danger" onClick={() => api(`/api/runs/${id}/cancel`, { method: "POST" }).then(() => refreshRun(id))}><Ban size={14} /> Cancel</button>
        )}
      </div>
      <div className="row small muted">
        <span>{run.persona}</span>·<span>{run.provider || "default"} {run.model}</span>·<span>{tokens(run.tokens_used)} / {tokens(run.budget_tokens)} tokens</span>·<span>{usd(run.cost_usd)}</span>
        {run.repairs > 0 && <span className="badge badge-warn">{run.repairs} repair</span>}
      </div>
      <StageBar stage={run.stage} done={run.status === "done"} />
      {run.error && <div className="error-box">{run.error}</div>}

      {(pendingApproval || waitingTask) && (
        <div className="ask-card fade">
          <div className="row" style={{ marginBottom: 8 }}><MessageSquareReply size={16} color="var(--warn)" />
            <b>{pendingApproval?.kind === "spec" ? "Review the spec before workers start" : pendingApproval?.kind === "accept_report" ? "The verifier still has concerns" : "A worker needs your answer"}</b>
          </div>
          {pendingApproval?.kind === "accept_report" && (
            <ul className="small">{(pendingApproval.request?.issues || []).map((i: any, k: number) => <li key={k}><b>{i.type}</b>: {i.detail}</li>)}</ul>
          )}
          {waitingTask?.question && <p style={{ marginTop: 0 }}>{waitingTask.question}</p>}
          {pendingApproval?.kind !== "accept_report" && (
            <textarea className="textarea" style={{ minHeight: pendingApproval?.kind === "spec" ? 180 : 70, fontFamily: pendingApproval?.kind === "spec" ? "var(--mono)" : undefined, fontSize: 13 }}
              value={answer} onChange={(e) => setAnswer(e.target.value)} placeholder="Your answer…" />
          )}
          <div className="row" style={{ marginTop: 10 }}>
            {pendingApproval?.kind === "spec" ? (
              <>
                <button className="btn btn-primary btn-sm" onClick={() => reply(answer.trim() === (run.spec || "").trim() ? "approve" : answer)}><Check size={14} /> Approve{answer.trim() !== (run.spec || "").trim() ? " edited spec" : ""}</button>
                <input className="input" style={{ flex: 1, minWidth: 180, height: 32 }} placeholder="…or tell the director what to change, then press Enter"
                  onKeyDown={(e) => { if (e.key === "Enter" && (e.target as HTMLInputElement).value.trim()) reply((e.target as HTMLInputElement).value.trim()); }} />
              </>
            ) : pendingApproval?.kind === "accept_report" ? (
              <>
                <button className="btn btn-primary btn-sm" onClick={() => reply("yes")}>Accept report</button>
                <button className="btn btn-sm" onClick={() => reply("no")}>Reject</button>
              </>
            ) : waitingTask?.question?.startsWith("Approve") ? (
              <>
                <button className="btn btn-primary btn-sm" onClick={() => reply("approve")}><Check size={14} /> Approve</button>
                <button className="btn btn-sm" onClick={() => reply("deny")}>Deny</button>
              </>
            ) : (
              <button className="btn btn-primary btn-sm" disabled={!answer.trim()} onClick={() => reply(answer)}>Send answer</button>
            )}
          </div>
        </div>
      )}

      {run.report ? (
        <ReportBlock title={run.report.title} markdown={run.report.markdown} sources={(run.report as any).sources || []}
          htmlSrc={htmlSrc} />
      ) : (
        (view?.sources.length || 0) > 0 && <SourceCards items={view!.sources} />
      )}
      {reportArt && !run.report && <div className="muted small">Report draft saved — waiting for verification.</div>}
      <RunFiles runId={id} status={run.status} />
      {["done", "blocked"].includes(run.status) && <KeepLesson runId={id} onDone={() => refreshRun(id)} />}

      <div className="card card-tight">
        <h3><Eye size={14} /> Live turn loop <span className="muted small" style={{ fontWeight: 400 }}>— every step the workers take</span></h3>
        {view?.events.length ? <Timeline events={view.events} compact /> : <div className="muted small">Waiting for a worker… (is <code>kbos worker</code> running?)</div>}
      </div>
    </div>
  );
}
