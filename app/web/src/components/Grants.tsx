import { useEffect, useState } from "react";
import { Clock, KeyRound } from "lucide-react";
import { api } from "../lib/api";
import { toast } from "./ui";

/** Access that ends (M65): more access for one written job, ending by itself. Shown under "This computer". */
type Grant = { id: string; scope: string; level: string; job: string; minutes_left?: number; run_id?: string | null };

export function Grants() {
  const [data, setData] = useState<{ grants: Grant[]; standing: string; in_force: string } | null>(null);
  const [job, setJob] = useState("");
  const [level, setLevel] = useState("commands");
  const [minutes, setMinutes] = useState(60);
  const load = () => api<any>("/api/grants").then(setData).catch(() => {});   // quiet on purpose: an extra panel; the screen it sits in reports a server that can't be reached
  useEffect(() => { load(); }, []);
  const give = () => api("/api/grants", { body: { scope: "computer", level, job, minutes } })
    .then(() => { toast("Granted for that job", "ok"); setJob(""); load(); }).catch((e) => toast(e.message, "bad"));
  const end = (id: string) => api(`/api/grants/${id}/end`, { method: "POST" })
    .then(() => { toast("Access ended", "ok"); load(); }).catch((e) => toast(e.message, "bad"));
  if (!data) return null;
  return (
    <div className="cn-panel" data-testid="grants">
      <div className="kb-thread-head" style={{ padding: 0, border: 0 }}><KeyRound size={13} /> Access that ends</div>
      <div className="small muted">Standing: <b>{data.standing}</b> · in force now: <b>{data.in_force}</b>. Give more access for one written job;
        it ends at the time limit, when its run finishes, or when you end it. Anything off the allow-list still asks you.</div>
      {data.grants.map((g) => (
        <div key={g.id} className="row small" style={{ gap: 6 }}>
          <Clock size={12} /> <b>{g.level}</b> · {g.minutes_left} min left{g.run_id ? " · for one run" : ""}
          <span className="ellipsis" style={{ flex: 1 }} title={g.job}>{g.job}</span>
          <button className="btn btn-sm" onClick={() => end(g.id)}>End now</button>
        </div>
      ))}
      <div className="row" style={{ gap: 6, flexWrap: "wrap" }}>
        <input className="input" style={{ flex: 1, minWidth: 180 }} placeholder="One written job, e.g. list files in Downloads older than 90 days"
          aria-label="The job" value={job} onChange={(e) => setJob(e.target.value)} />
        <select className="select" style={{ width: 120 }} value={level} onChange={(e) => setLevel(e.target.value)}>
          <option value="commands">commands</option><option value="full">full</option>
        </select>
        <select className="select" style={{ width: 100 }} value={minutes} onChange={(e) => setMinutes(Number(e.target.value))}>
          <option value={15}>15 min</option><option value={60}>1 hour</option><option value={240}>4 hours</option><option value={1440}>1 day</option>
        </select>
        <button className="btn btn-sm btn-primary" disabled={job.trim().split(/\s+/).length < 3} onClick={give}>Grant for this job</button>
      </div>
    </div>
  );
}
