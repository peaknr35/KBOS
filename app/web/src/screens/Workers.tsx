import { useEffect, useState } from "react";
import { CheckCircle2, Clock, Code2, HelpCircle, Loader2, PenLine, RotateCcw, Scale, Search, ShieldCheck, Users, Workflow, XCircle } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { ago } from "../lib/format";
import type { Task } from "../lib/types";
import { useResearch } from "../store/research";
import { Empty, toast } from "../components/ui";

const ROLE_ICON = { director: Workflow, researcher: Search, coder: Code2, analyst: Scale, writer: PenLine, verifier: ShieldCheck } as const;
const LANES: { key: string; title: string; icon: any; match: (t: Task) => boolean }[] = [
  { key: "running", title: "Working", icon: Loader2, match: (t) => t.status === "running" },
  { key: "waiting", title: "Needs you", icon: HelpCircle, match: (t) => t.status === "awaiting_input" },
  { key: "queued", title: "Queued / blocked", icon: Clock, match: (t) => t.status === "queued" },
  { key: "done", title: "Done (last hour)", icon: CheckCircle2, match: (t) => t.status === "done" },
  { key: "failed", title: "Failed", icon: XCircle, match: (t) => t.status === "failed" || t.status === "canceled" },
];

export function Workers() {
  const [tasks, setTasks] = useState<Task[] | null>(null);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const nav = useNavigate();
  const { select, watch } = useResearch();

  const load = () => api<Task[]>("/api/workers").then(setTasks).catch((e) => toast(e.message, "bad"));
  useEffect(() => {
    load();
    const t = setInterval(load, 2500);
    return () => clearInterval(t);
  }, []);

  const answer = async (t: Task, text: string) => {
    await api(`/api/runs/${t.run_id}/answers`, { body: { answer: text, task_id: t.id } }).catch((e) => toast(e.message, "bad"));
    load();
  };
  const open = (t: Task) => {
    select({ kind: "run", id: t.run_id });
    watch(t.run_id);
    nav("/research");
  };

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Workers</h1>
          <p>Every background worker: what it's doing right now, whether it's blocked or done, and questions waiting for you.</p>
        </div>
      </div>
      {tasks === null ? (
        <div className="muted"><Loader2 size={14} className="spin" /> Loading…</div>
      ) : tasks.length === 0 ? (
        <Empty icon={<Users size={34} />} title="No workers active">Start a background run on the Research screen, or <code>kbos dispatch spec.md</code>. Make sure <code>kbos worker</code> is running.</Empty>
      ) : (
        <div className="board">
          {LANES.map((lane) => {
            const items = tasks.filter(lane.match);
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
                          <div className="small muted ellipsis">{t.role === "researcher" ? t.persona : t.role} · {t.goal?.split("\n")[0].replace(/^#\s*/, "")}</div>
                        </div>
                      </div>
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
                      {t.error && <div className="small" style={{ color: "var(--bad)" }}>{t.error}</div>}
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
