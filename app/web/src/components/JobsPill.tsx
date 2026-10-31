import { useNavigate } from "react-router-dom";
import { Loader2, Clock } from "lucide-react";
import { isRunning, useJobs } from "../brain/feed";
import { fmtSecs } from "../screens/Jobs";
import { useMovable } from "./useMovable";
import { GlideBar } from "./Glide";

/** Shown on every screen while any background job runs: what, how far, how long. Click → Jobs. */
export function JobsPill() {
  const running = Object.values(useJobs((s) => s.jobs)).filter(isRunning);
  const nav = useNavigate();
  const mv = useMovable("jobs-pill");
  if (!running.length) return null;
  const j = running.find((x) => x.status !== "waiting") || running[0];
  const pct = j.total ? Math.round((j.done / j.total) * 100) : null;
  return (
    <button className="glass jobs-pill fade movable" {...mv} onClick={() => nav("/jobs")} title={`${j.current || j.name} · drag to move`}>
      {j.status === "waiting" ? <Clock size={14} /> : <Loader2 size={14} className="spin" />}
      <b>{j.name}</b>
      {pct != null && <span className="jobs-pill-bar"><GlideBar value={pct / 100} /></span>}
      <span>{pct != null ? `${pct}%` : `${j.done.toLocaleString()} ${j.unit}`}{j.eta_s ? ` · ~${fmtSecs(j.eta_s)}` : ""}</span>
      {running.length > 1 && <em>+{running.length - 1} queued</em>}
    </button>
  );
}
