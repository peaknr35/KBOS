import { useEffect, useState } from "react";
import { Check, GraduationCap, Trash2, UserRound } from "lucide-react";
import { api } from "../lib/api";
import { toast } from "./ui";

type Skill = { id: string; name: string; status: string; version: number; body: string; from_runs: string[]; uses: number };
type Change = { id: string; section: string; action: string; text: string; evidence: string[] };
type Model = { model: Record<string, { text: string; evidence: string[] }[]>; proposed: Change[]; sections: Record<string, string> };

/** Today's learning review (M38): skills KBOS proposes after the same kind of work passed three independent times, and
 *  proposed changes to your owner model, each with its evidence. Nothing is used until you approve it. Hidden when empty. */
export function LearningReview() {
  const [skills, setSkills] = useState<Skill[]>([]);
  const [om, setOm] = useState<Model | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const load = () => {
    api<Skill[]>("/api/learning/skills?status=proposed").then(setSkills).catch(() => {});   // quiet on purpose: an extra panel; the screen it sits in reports a server that can't be reached
    api<Model>("/api/learning/owner-model").then(setOm).catch(() => {});   // quiet on purpose: an extra panel; the screen it sits in reports a server that can't be reached
  };
  useEffect(load, []);
  const skill = (s: Skill, approve: boolean) => api(`/api/learning/skills/${s.id}`, { body: { approve } })
    .then(() => { toast(approve ? `Skill approved: workers on this kind of work get it now` : "Skill retired", approve ? "ok" : "info"); load(); })
    .catch((e) => toast(e.message, "bad"));
  const change = (c: Change, approve: boolean) => api(`/api/learning/owner-model/${c.id}`, { body: { approve } })
    .then(() => load()).catch((e) => toast(e.message, "bad"));

  const proposed = om?.proposed || [];
  if (!skills.length && !proposed.length) return null;
  return (
    <div className="card">
      {skills.length > 0 && (
        <>
          <h3><GraduationCap size={15} /> Skills learned from your work · {skills.length} to review</h3>
          <p className="small muted">The same kind of work passed three independent times. Approve to have workers follow it; edit it with <code>kbos skill edit</code>.</p>
          <div className="list">{skills.map((s) => (
            <div key={s.id} className="list-item" style={{ alignItems: "flex-start" }}>
              <span className="badge badge-warn">proposed</span>
              <div style={{ flex: 1 }}>
                <div><b>{s.name}</b> <span className="small muted">· from {s.from_runs.length} runs</span></div>
                <button className="btn btn-ghost btn-sm" onClick={() => setOpen(open === s.id ? null : s.id)}>{open === s.id ? "Hide the SOP" : "Read the SOP"}</button>
                {open === s.id && <pre className="lab-pre">{s.body}</pre>}
              </div>
              <button className="btn btn-sm btn-primary" onClick={() => skill(s, true)}><Check size={13} /> Approve</button>
              <button className="btn btn-sm btn-ghost" title="Retire: never used" onClick={() => skill(s, false)}><Trash2 size={13} /></button>
            </div>
          ))}</div>
        </>
      )}
      {proposed.length > 0 && (
        <>
          <h3 style={{ marginTop: skills.length ? 14 : 0 }}><UserRound size={15} /> Your owner model · {proposed.length} proposed change(s)</h3>
          <p className="small muted">What KBOS would add to (or take back from) its picture of how you work. Each line cites its evidence; only what you approve is used.</p>
          <div className="list">{proposed.slice(0, 12).map((c) => (
            <div key={c.id} className="list-item" style={{ alignItems: "flex-start" }}>
              <span className={`badge ${c.action === "remove" ? "badge-bad" : "badge-warn"}`}>{c.action}</span>
              <div style={{ flex: 1 }}>
                <div>{c.text}</div>
                <div className="small muted">{om?.sections[c.section]} · evidence: {c.evidence.slice(0, 4).join(", ")}</div>
              </div>
              <button className="btn btn-sm btn-primary" onClick={() => change(c, true)}><Check size={13} /> Approve</button>
              <button className="btn btn-sm btn-ghost" title="Reject: never proposed again" onClick={() => change(c, false)}><Trash2 size={13} /></button>
            </div>
          ))}</div>
          {proposed.length > 12 && <div className="small muted">{proposed.length - 12} more: <code>kbos reflect</code></div>}
        </>
      )}
    </div>
  );
}
