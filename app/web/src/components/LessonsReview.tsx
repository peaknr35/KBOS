import { useEffect, useState } from "react";
import { Check, GraduationCap, Plus, Target, Trash2 } from "lucide-react";
import { api } from "../lib/api";
import { Markdown } from "./Markdown";
import { toast } from "./ui";

type Lesson = {
  id: string; kind: string; scope: string; text: string; status: string; source: string; uses: number; last_used?: string;
  supporting_episodes?: string[]; counterevidence?: string[]; test?: string | null; problems?: string[]; retire_suggested?: boolean;
};

/** Today's weekly review (Prime's rule: check what it's learning). Lessons KBOS proposed wait here until you approve them;
 *  active ones nobody used in 30 days come back for a look. Also your objectives and the latest daily log. */
export function LessonsReview() {
  const [review, setReview] = useState<Lesson[]>([]);
  const [goals, setGoals] = useState<Lesson[]>([]);
  const [text, setText] = useState("");
  const [scope, setScope] = useState("all");
  const [goal, setGoal] = useState("");
  const [log, setLog] = useState<{ name?: string; markdown?: string }>({});
  const [showLog, setShowLog] = useState(false);
  const load = () => {
    api<{ review: Lesson[] }>("/api/lessons").then((r) => setReview(r.review)).catch(() => {});   // quiet on purpose: an extra panel; the screen it sits in reports a server that can't be reached
    api<{ items: Lesson[] }>("/api/lessons?kind=objective&status=active").then((r) => setGoals(r.items)).catch(() => {});   // quiet on purpose: an extra panel; the screen it sits in reports a server that can't be reached
  };
  useEffect(() => { load(); api("/api/daily-log").then(setLog).catch(() => {}); }, []);   // quiet on purpose: an extra panel; the screen it sits in reports a server that can't be reached
  const set = (l: Lesson, status: string) => api(`/api/lessons/${l.id}`, { method: "PUT", body: { status } }).then(load).catch((e) => toast(e.message, "bad"));
  const add = async (kind: "lesson" | "objective") => {
    try {
      await api("/api/lessons", { body: kind === "lesson" ? { text, scope } : { text: goal, kind } });
      kind === "lesson" ? setText("") : setGoal("");
      toast(kind === "lesson" ? "Lesson saved: the agents it applies to start from it" : "Objective saved", "ok");
      load();
    } catch (e: any) { toast(e.message, "bad"); }
  };
  return (
    <div className="card">
      <h3><GraduationCap size={15} /> What your agents are learning</h3>
      {goals.length > 0 && (
        <div className="col" style={{ gap: 4, marginBottom: 10 }}>
          {goals.map((g) => (
            <div key={g.id} className="row small"><Target size={13} color="var(--accent)" /><span style={{ flex: 1 }}>{g.text}</span>
              <button className="btn btn-sm btn-ghost" title="Done" onClick={() => set(g, "done")}><Check size={13} /></button></div>
          ))}
        </div>
      )}
      {review.length > 0 ? (
        <div className="list">
          {review.map((l) => (
            <div key={l.id} className="list-item" style={{ alignItems: "flex-start" }}>
              <span className={`badge ${l.status === "proposed" || l.retire_suggested ? "badge-warn" : ""}`}>
                {l.status === "proposed" ? "proposed by KBOS" : l.retire_suggested ? "failed 3× in a row" : "unused 30 days"}</span>
              <div style={{ flex: 1 }}>
                <div>{l.text}</div>
                <div className="small muted">
                  for {l.scope} · used {l.uses}× · evidence: {l.supporting_episodes?.length || 0} episode(s)
                  {(l.counterevidence?.length || 0) > 0 && <> · against: {l.counterevidence!.length}</>}
                </div>
                {l.test && <div className="small muted">Test: {l.test}</div>}
                {(l.problems?.length || 0) > 0 && <div className="small" style={{ color: "var(--warn)" }}>Not ready: {l.problems!.join("; ")}</div>}
              </div>
              {l.status === "proposed" && <button className="btn btn-sm btn-primary" disabled={(l.problems?.length || 0) > 0}
                title={(l.problems?.length || 0) > 0 ? "Needs evidence and a test first" : "Approve: your agents start using it"}
                onClick={() => set(l, "active")}><Check size={13} /> Approve</button>}
              <button className="btn btn-sm btn-ghost" title="Retire it (kept in history)" onClick={() => set(l, "retired")}><Trash2 size={13} /></button>
            </div>
          ))}
        </div>
      ) : <div className="small muted">Nothing to review. KBOS proposes a lesson when the same problem keeps coming back; it's only used once you approve it.</div>}
      <div className="row" style={{ marginTop: 10, flexWrap: "nowrap" }}>
        <input className="input" style={{ height: 32 }} placeholder="Teach your agents a rule, e.g. Always cite the pricing page" value={text} onChange={(e) => setText(e.target.value)} />
        <select className="select" style={{ height: 32, width: 130 }} value={scope} onChange={(e) => setScope(e.target.value)}>
          {["all", "chat", "researcher", "analyst", "coder", "writer", "loop"].map((s) => <option key={s} value={s}>{s === "all" ? "every agent" : s === "chat" ? "Ask (chat)" : s}</option>)}
        </select>
        <button className="btn btn-sm" disabled={text.trim().length < 4} onClick={() => add("lesson")}><Plus size={13} /> Lesson</button>
      </div>
      <div className="row" style={{ marginTop: 6, flexWrap: "nowrap" }}>
        <input className="input" style={{ height: 32 }} placeholder="An objective the director plans toward" value={goal} onChange={(e) => setGoal(e.target.value)} />
        <button className="btn btn-sm" disabled={goal.trim().length < 4} onClick={() => add("objective")}><Target size={13} /> Objective</button>
      </div>
      {log.markdown && (
        <div style={{ marginTop: 10 }}>
          <button className="btn btn-sm btn-ghost" onClick={() => setShowLog(!showLog)}>{showLog ? "Hide" : "Show"} {log.name?.replace("daily-log-", "the daily log for ")}</button>
          {showLog && <Markdown text={log.markdown} />}
        </div>
      )}
    </div>
  );
}
