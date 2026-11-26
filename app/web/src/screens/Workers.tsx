import { useEffect, useState } from "react";
import { CheckCircle2, Clock, Code2, FileText, Gavel, Repeat, HelpCircle, Inbox as InboxIcon, Loader2, PenLine, RotateCcw, Route, Scale, Search, ShieldCheck, Shuffle, Sparkles, Users, Workflow, XCircle } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { ago } from "../lib/format";
import type { Task } from "../lib/types";
import { useResearch } from "../store/research";
import { Empty, toast } from "../components/ui";

const ROLE_ICON = { director: Workflow, researcher: Search, coder: Code2, analyst: Scale, writer: PenLine, verifier: ShieldCheck, council: Gavel, loop: Repeat } as const;
const LANES: { key: string; title: string; icon: any; match: (t: Task) => boolean }[] = [
  { key: "running", title: "Working", icon: Loader2, match: (t) => t.status === "running" },
  { key: "waiting", title: "Needs you", icon: HelpCircle, match: (t) => t.status === "awaiting_input" },
  { key: "queued", title: "Queued / blocked", icon: Clock, match: (t) => t.status === "queued" },
  { key: "done", title: "Done (last hour)", icon: CheckCircle2, match: (t) => t.status === "done" },
  { key: "failed", title: "Failed", icon: XCircle, match: (t) => t.status === "failed" || t.status === "canceled" },
];

export type InboxItem = { kind: string; run_id: string | null; task_id: string | null; card_id?: string; title: string; goal: string; run_kind: string; text: string; at: string };
const ROSTER_ROLES = ["director", "researcher", "coder", "analyst", "writer", "verifier"];
const agentOf = (t: Task) => t.role + (t.specialist ? ` @${t.specialist}` : "");
const STATE_ORDER = ["reviewing", "blocked", "working", "queued", "ready"] as const;

/** One chip per agent: its state now, counted from its tasks. Click to show only its cards. */
export function Roster({ tasks, only, setOnly }: { tasks: Task[]; only: string; setOnly: (a: string) => void }) {
  const agents = new Map<string, Record<string, number>>();
  ROSTER_ROLES.forEach((r) => agents.set(r, {}));
  for (const t of tasks) {
    const a = agentOf(t);
    const c = agents.get(a) || {};
    const st = t.status === "running" ? "working" : t.status === "awaiting_input" ? "reviewing" : t.status === "failed" ? "blocked"
      : t.status === "queued" ? "queued" : "";
    if (st) c[st] = (c[st] || 0) + 1;
    agents.set(a, c);
  }
  return (
    <div className="roster">
      {[...agents.entries()].map(([a, c]) => {
        const state = STATE_ORDER.find((k) => c[k]) || "ready";
        const Icon = ROLE_ICON[a.split(" ")[0] as keyof typeof ROLE_ICON] || Workflow;
        return (
          <button key={a} className={`roster-chip state-${state} ${only === a ? "active" : ""}`} onClick={() => setOnly(only === a ? "" : a)}
            title={Object.entries(c).map(([k, n]) => `${n} ${k}`).join(", ") || "nothing assigned"}>
            <Icon size={13} /> <span className="ellipsis">{a}</span><span className="roster-state">{state}{c[state] ? ` ${c[state]}` : ""}</span>
          </button>
        );
      })}
    </div>
  );
}

/** Everything waiting on you, across runs, councils and the board, with the answer buttons in place. */
export function InboxPanel({ items, reload, openRun }: { items: InboxItem[]; reload: () => void; openRun: (runId: string, kind?: string) => void }) {
  const [text, setText] = useState<Record<string, string>>({});
  const nav = useNavigate();
  const send = async (i: InboxItem, answer: string) => {
    try {
      await api(`/api/runs/${i.run_id}/answers`, { body: { answer, task_id: i.task_id } });
      toast("Sent", "ok");
      reload();
    } catch (e: any) { toast(e.message, "bad"); }
  };
  if (!items.length) return null;
  return (
    <div className="card card-tight inbox-panel">
      <div className="row" style={{ marginBottom: 8 }}><InboxIcon size={15} color="var(--warn)" /><b>Inbox</b><span className="badge badge-warn">{items.length}</span>
        <span className="small muted">everything waiting on you</span></div>
      {items.map((i) => {
        const k = `${i.kind}-${i.run_id}-${i.task_id}-${i.card_id}`;
        return (
          <div key={k} className="inbox-item">
            <div className="row small" style={{ gap: 6 }}>
              <span className="badge">{i.kind.replace("_", " ")}</span><b className="ellipsis" style={{ flex: 1 }}>{i.title}</b>
              <span className="muted">{ago(i.at)}</span>
            </div>
            <div className="small" style={{ color: "var(--text-2)" }}>{i.text}</div>
            <div className="row" style={{ gap: 6 }}>
              {i.kind === "approve_tool" && <><button className="btn btn-primary btn-sm" onClick={() => send(i, "approve")}>Approve</button><button className="btn btn-sm" onClick={() => send(i, "deny")}>Deny</button></>}
              {i.kind === "approve_spec" && <><button className="btn btn-primary btn-sm" onClick={() => send(i, "approve")}>Approve plan</button><button className="btn btn-sm" onClick={() => openRun(i.run_id!, i.run_kind)}>Review / edit</button></>}
              {i.kind === "accept_report" && <><button className="btn btn-primary btn-sm" onClick={() => send(i, "yes")}>Accept</button><button className="btn btn-sm" onClick={() => send(i, "no")}>Reject</button><button className="btn btn-sm btn-ghost" onClick={() => openRun(i.run_id!, i.run_kind)}>Open</button></>}
              {(i.kind === "question" || i.kind === "council_board") && (
                <>
                  {i.kind === "council_board" && <button className="btn btn-primary btn-sm" onClick={() => send(i, "yes")}>Seat the board</button>}
                  <input className="input" style={{ height: 30, flex: 1 }} placeholder="Answer…" value={text[k] || ""} onChange={(e) => setText({ ...text, [k]: e.target.value })}
                    onKeyDown={(e) => e.key === "Enter" && text[k] && send(i, text[k])} />
                  <button className="btn btn-sm" disabled={!text[k]} onClick={() => send(i, text[k])}>Send</button>
                </>
              )}
              {i.kind === "board" && <button className="btn btn-sm" onClick={() => nav("/board")}>Open the board</button>}
            </div>
          </div>
        );
      })}
    </div>
  );
}

const moved = (t: Task) => /moving to|Fallback:/.test(`${t.error || ""} ${t.last_event?.message || ""}`);

export function Workers() {
  const [tasks, setTasks] = useState<Task[] | null>(null);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [inbox, setInbox] = useState<InboxItem[]>([]);
  const [only, setOnly] = useState("");
  const nav = useNavigate();
  const { select, watch } = useResearch();

  const load = () => {
    api<Task[]>("/api/workers").then(setTasks).catch((e) => toast(e.message, "bad"));
    api<InboxItem[]>("/api/inbox").then(setInbox).catch(() => {});   // quiet on purpose: runs beside the workers load above, which reports a failure
  };
  useEffect(() => {
    load();
    const t = setInterval(load, 2500);
    return () => clearInterval(t);
  }, []);

  const answer = async (t: Task, text: string) => {
    await api(`/api/runs/${t.run_id}/answers`, { body: { answer: text, task_id: t.id } }).catch((e) => toast(e.message, "bad"));
    load();
  };
  const openRun = (runId: string, kind?: string) => {
    if (kind === "council") return nav(`/council?run=${runId}`);
    if (kind === "loop") return nav(`/loop?run=${runId}`);
    select({ kind: "run", id: runId });
    watch(runId);
    nav("/research");
  };
  const open = (t: Task) => openRun(t.run_id, t.kind);
  const failed = (tasks || []).filter((t) => t.status === "failed").length;
  const retryAll = async () => {
    const r = await api<{ requeued: number }>("/api/tasks/retry-failed", { method: "POST" }).catch((e) => { toast(e.message, "bad"); return null; });
    if (r) toast(`Requeued ${r.requeued} task(s): each one moves to a working provider if its own is down`, "ok");
    load();
  };

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Workers</h1>
          <p>Every background worker: what it's doing right now, whether it's blocked or done, and questions waiting for you.</p>
        </div>
        {failed > 0 && <button className="btn" onClick={retryAll}><RotateCcw size={14} /> Retry all failed ({failed})</button>}
      </div>
      <InboxPanel items={inbox} reload={load} openRun={openRun} />
      {tasks !== null && tasks.length > 0 && <Roster tasks={tasks} only={only} setOnly={setOnly} />}
      {tasks === null ? (
        <div className="muted"><Loader2 size={14} className="spin" /> Loading…</div>
      ) : tasks.length === 0 ? (
        <Empty icon={<Users size={34} />} title="No workers active">Start a background run on the Research screen, or <code>kbos dispatch spec.md</code>. Make sure <code>kbos worker</code> is running.</Empty>
      ) : (
        <div className="board">
          {LANES.map((lane) => {
            const items = tasks.filter((t) => lane.match(t) && (!only || agentOf(t) === only));
            if (!items.length && (lane.key === "failed" || lane.key === "waiting")) return null;
            return (
              <div key={lane.key} className="lane">
                <div className="lane-head"><lane.icon size={15} className={lane.key === "running" ? "spin" : ""} /> {lane.title} <span className="badge">{items.length}</span></div>
                {items.map((t) => {
                  const Icon = ROLE_ICON[t.role] || Workflow;
                  return (
                    <div key={t.id} className={`worker ${lane.key === "waiting" ? "waiting" : ""} ${lane.key === "failed" ? "failed" : ""}`}>
                      <div className="row" style={{ flexWrap: "nowrap" }}>
                        <span className={`role-ico role-${t.role}`}><Icon size={15} /></span>
                        <div style={{ minWidth: 0, flex: 1 }}>
                          <div style={{ fontWeight: 600, fontSize: 13.5 }} className="ellipsis">{t.title}</div>
                          <div className="small muted ellipsis">{t.role === "researcher" && !t.persona?.startsWith("@") ? t.persona : t.role} ·{t.goal?.split("\n")[0].replace(/^#\s*/, "")}</div>
                        </div>
                      </div>
                      {t.routed && <div className="small muted router-line" title="why this task went to this agent and model"><Route size={11} /> {t.routed}</div>}
                      {t.outputs && t.outputs.length > 0 && <div className="small muted"><FileText size={11} /> delivers {t.outputs.join(", ")}</div>}
                      {(t.specialist || moved(t)) && (
                        <div className="row" style={{ gap: 6 }}>
                          {t.specialist && <span className="badge badge-accent" title="specialist lens"><Sparkles size={11} /> @{t.specialist}</span>}
                          {moved(t) && <span className="badge badge-warn" title="its provider was down, so it moved to another"><Shuffle size={11} /> fallback</span>}
                        </div>
                      )}
                      {t.last_event && <div className="small" style={{ color: "var(--text-2)" }}>{t.last_event.message}</div>}
                      {t.status === "awaiting_input" && (
                        <div className="col" style={{ gap: 6 }}>
                          <div className="small" style={{ color: "var(--warn)" }}>{t.question}</div>
                          {t.question?.startsWith("Approve") ? (
                            <div className="row"><button className="btn btn-primary btn-sm" onClick={() => answer(t, "approve")}>Approve</button><button className="btn btn-sm" onClick={() => answer(t, "deny")}>Deny</button></div>
                          ) : (
                            <div className="row" style={{ flexWrap: "nowrap" }}>
                              <input className="input" style={{ height: 32 }} placeholder="Answer…" value={answers[t.id] || ""} onChange={(e) => setAnswers({ ...answers, [t.id]: e.target.value })}
                                onKeyDown={(e) => e.key === "Enter" && answers[t.id] && answer(t, answers[t.id])} />
                              <button className="btn btn-sm btn-primary" disabled={!answers[t.id]} onClick={() => answer(t, answers[t.id])}>Send</button>
                            </div>
                          )}
                        </div>
                      )}
                      {t.error && <div className="small" style={{ color: /moving to/.test(t.error) ? "var(--warn)" : "var(--bad)" }}>{t.error}</div>}
                      <div className="row small muted">
                        <span>{ago(t.heartbeat_at || t.updated_at)}</span>
                        {t.attempt > 0 && <span className="badge badge-warn">attempt {t.attempt + 1}</span>}
                        <span className="spacer" />
                        {t.status === "failed" && <button className="btn btn-sm btn-ghost" onClick={() => api(`/api/tasks/${t.id}/retry`, { method: "POST" }).then(load)}><RotateCcw size={13} /> Retry</button>}
                        <button className="btn btn-sm btn-ghost" onClick={() => open(t)}>Open run</button>
                      </div>
                    </div>
                  );
                })}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
