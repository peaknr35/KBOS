import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertTriangle, Brain, CalendarDays, CheckCircle2, Compass, HelpCircle, Lightbulb, ListTodo, Loader2, MoonStar, Plus, Rocket, ShieldCheck } from "lucide-react";
import { api } from "../lib/api";
import { ago } from "../lib/format";
import { useResearch } from "../store/research";
import { toast } from "../components/ui";

export function Today() {
  const [b, setB] = useState<any>(null);
  const [event, setEvent] = useState({ title: "", start: "" });
  const [handoff, setHandoff] = useState("");
  const nav = useNavigate();
  const { select, watch } = useResearch();
  const load = () => api("/api/memory/today").then(setB).catch((e) => toast(e.message, "bad"));
  useEffect(() => { load(); }, []);
  const openRun = (id: string) => { select({ kind: "run", id }); watch(id); nav("/research"); };

  if (!b) return <div className="page"><Loader2 className="spin" /></div>;
  return (
    <div className="page">
      <div className="page-narrow col" style={{ gap: 16 }}>
        <div className="focus-hero fade">
          <div className="row small muted"><Compass size={14} /> {b.date} · suggested focus</div>
          <h2>{b.suggested_focus}</h2>
          {b.handoff && <div className="small" style={{ marginTop: 6 }}><MoonStar size={13} style={{ verticalAlign: -2 }} /> Your handoff ({ago(b.handoff.at)}): {b.handoff.note}</div>}
        </div>

        {(b.board_waiting?.length > 0 || b.board_done_by_agents > 0) && (
          <div className="card">
            <h3><ListTodo size={15} /> Board · {b.board_waiting?.length || 0} waiting on you · {b.board_done_by_agents || 0} done by agents since yesterday</h3>
            <div className="list">{(b.board_waiting || []).slice(0, 8).map((c: any) => (
              <div key={c.id} className="list-item" style={{ cursor: "pointer" }} onClick={() => nav("/board")}>
                <span className="badge badge-warn">waiting</span><div>{c.title}</div>
              </div>
            ))}</div>
          </div>
        )}

        {(b.insights?.length > 0 || b.claims_to_review?.length > 0) && (
          <div className="grid grid-2">
            <div className="card">
              <h3><Lightbulb size={15} /> New insights</h3>
              {!b.insights?.length ? <div className="muted small">Nothing new from the last sleep.</div> : (
                <div className="list">{b.insights.map((i: any) => (
                  <div key={i.id} className="list-item" style={{ cursor: "pointer" }} onClick={() => nav("/memory")}>
                    <span className="badge badge-accent">{i.kind}</span><div style={{ flex: 1 }}><div>{i.title}</div><div className="small muted">{i.body}</div></div>
                    <button className="btn btn-sm btn-ghost" title="Put this on the board" onClick={(e) => {
                      e.stopPropagation();
                      api(`/api/board/from-insight/${i.id}`, { method: "POST" }).then(() => { toast("Added to the board Inbox"); nav("/board"); })
                        .catch((err) => toast(err.message, "bad"));
                    }}><Plus size={13} /> Card</button>
                  </div>
                ))}</div>
              )}
            </div>
            <div className="card">
              <h3><ShieldCheck size={15} /> Claims to review</h3>
              {!b.claims_to_review?.length ? <div className="muted small">Nothing waiting.</div> : (
                <div className="list">{b.claims_to_review.map((c: any) => (
                  <div key={c.id} className="list-item" style={{ cursor: "pointer" }} onClick={() => nav("/memory")}>
                    <span className="badge badge-warn">review</span><div><div>{c.statement}</div><div className="small muted">{c.reason}</div></div>
                  </div>
                ))}</div>
              )}
            </div>
          </div>
        )}

        <div className="grid grid-2">
          <div className="card">
            <h3><HelpCircle size={15} /> Waiting for you</h3>
            {b.pending_questions.length === 0 && b.needs_review.length === 0 ? <div className="muted small">Nothing — the workers aren't blocked on you.</div> : (
              <div className="list">
                {b.pending_questions.map((q: any) => (
                  <div key={q.task_id} className="list-item" style={{ cursor: "pointer" }} onClick={() => openRun(q.run_id)}>
                    <span className="badge badge-warn">{q.role}</span><div><div>{q.question}</div><div className="small muted">{q.goal.split("\n")[0]}</div></div>
                  </div>
                ))}
                {b.needs_review.length > 0 && (
                  <div className="list-item" style={{ cursor: "pointer" }} onClick={() => nav("/memory")}>
                    <Brain size={15} /> {b.needs_review.length} memory item(s) need your decision
                  </div>
                )}
              </div>
            )}
          </div>
          <div className="card">
            <h3><CalendarDays size={15} /> Today's calendar</h3>
            {b.calendar.length === 0 ? <div className="muted small">No events.</div> : (
              <div className="list">{b.calendar.map((e: any, i: number) => (
                <div key={i} className="list-item"><span className="mono">{(e.start || "").slice(11, 16) || "all day"}</span><div>{e.title}{e.location && <span className="muted small"> · {e.location}</span>}</div></div>
              ))}</div>
            )}
            <div className="row" style={{ marginTop: 10, flexWrap: "nowrap" }}>
              <input className="input" style={{ height: 32 }} placeholder="New event" value={event.title} onChange={(e) => setEvent({ ...event, title: e.target.value })} />
              <input className="input" style={{ height: 32, width: 190 }} type="datetime-local" value={event.start} onChange={(e) => setEvent({ ...event, start: e.target.value })} />
              <button className="btn btn-sm" disabled={!event.title || !event.start} onClick={() => api("/api/calendar", { body: event }).then(() => { setEvent({ title: "", start: "" }); load(); })}><Plus size={14} /></button>
            </div>
          </div>
        </div>

        <div className="card">
          <h3><ListTodo size={15} /> Open threads</h3>
          {b.open_threads.length === 0 ? <div className="muted small">No open commitments. Say "I need to … by Friday" in chat and KBOS keeps track.</div> : (
            <div className="list">{b.open_threads.map((t: any) => (
              <div key={t.id} className="list-item">
                <div style={{ flex: 1 }}>{t.content}<div className="small muted">{ago(t.created_at)}</div></div>
                <button className="btn btn-sm btn-ghost" onClick={() => api(`/api/memory/${t.id}/close`, { method: "POST" }).then(load)}><CheckCircle2 size={14} /> Done</button>
              </div>
            ))}</div>
          )}
        </div>

        <div className="card">
          <h3><MoonStar size={15} /> End of day handoff</h3>
          <div className="small muted" style={{ marginBottom: 8 }}>Write where you left off — tomorrow's focus starts here.</div>
          <div className="row" style={{ flexWrap: "nowrap" }}>
            <input className="input" placeholder="e.g. Left off at the checkout bug — start with the Stripe webhook logs" value={handoff}
              onChange={(e) => setHandoff(e.target.value)} />
            <button className="btn btn-sm btn-primary" disabled={!handoff.trim()} onClick={() => api("/api/memory", { body: { text: handoff, kind: "handoff" } })
              .then((d) => { toast(d.action === "accept" ? "Handed off — see you tomorrow" : `${d.action}: ${d.reason}`, d.action === "accept" ? "ok" : "info"); setHandoff(""); load(); })
              .catch((e) => toast(e.message, "bad"))}>Hand off</button>
          </div>
        </div>

        <div className="grid grid-2">
          <div className="card">
            <h3><Rocket size={15} /> Runs</h3>
            {[...b.blocked_runs, ...b.active_runs, ...b.finished_last_24h].length === 0 ? <div className="muted small">No recent research runs.</div> : (
              <div className="list">
                {b.blocked_runs.map((r: any) => <div key={r.id} className="list-item" style={{ cursor: "pointer" }} onClick={() => openRun(r.id)}><AlertTriangle size={15} color="var(--bad)" /> {r.goal.split("\n")[0]} <span className="badge badge-bad">{r.status}</span></div>)}
                {b.active_runs.map((r: any) => <div key={r.id} className="list-item" style={{ cursor: "pointer" }} onClick={() => openRun(r.id)}><span className="dot dot-run" style={{ marginTop: 7 }} /> {r.goal.split("\n")[0]} <span className="badge">{r.stage}</span></div>)}
                {b.finished_last_24h.map((r: any) => <div key={r.id} className="list-item" style={{ cursor: "pointer" }} onClick={() => openRun(r.id)}><CheckCircle2 size={15} color="var(--ok)" /> {r.goal.split("\n")[0]}</div>)}
              </div>
            )}
          </div>
          <div className="card">
            <h3><Brain size={15} /> Recently remembered</h3>
            {b.recent_memories.length === 0 ? <div className="muted small">Nothing new this week.</div> : (
              <div className="list">{b.recent_memories.map((m: any) => (
                <div key={m.id} className="list-item"><span className="badge badge-accent">{m.kind}</span><div>{m.content}</div></div>
              ))}</div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
