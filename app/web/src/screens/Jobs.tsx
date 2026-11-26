import { Activity, CheckCircle2, CircleSlash, Clock, Loader2, XCircle } from "lucide-react";
import { api } from "../lib/api";
import { useLoad } from "../lib/useLoad";
import { Empty, LoadError } from "../components/ui";
import { GlideBar } from "../components/Glide";
import { isRunning, useJobs, type JobState } from "../brain/feed";

export function fmtSecs(s: number | null | undefined) {
  if (s == null) return "—";
  return s >= 3600 ? `${Math.floor(s / 3600)}h ${Math.round((s % 3600) / 60)}m` : s >= 60 ? `${Math.floor(s / 60)}m ${s % 60}s` : `${s}s`;
}

const ICON = { done: CheckCircle2, failed: XCircle, stopped: CircleSlash, waiting: Clock } as const;
const LABEL: Record<string, string> = { started: "starting", progress: "running", waiting: "waiting for another job", done: "done", failed: "failed", stopped: "stopped" };

function JobCard({ j }: { j: JobState }) {
  const pct = j.total ? Math.min(100, (j.done / j.total) * 100) : null;
  const Icon = (ICON as any)[j.status] || Loader2;
  return (
    <div className={`card job-card ${j.status}`}>
      <div className="row" style={{ flexWrap: "nowrap", gap: 10 }}>
        <Icon size={16} className={isRunning(j) && j.status !== "waiting" ? "spin" : ""} />
        <b style={{ flex: 1, minWidth: 0, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{j.name}</b>
        <span className={`badge job-status ${j.status}`}>{LABEL[j.status] || j.status}</span>
      </div>
      <div className="job-bar big"><GlideBar value={pct != null ? pct / 100 : isRunning(j) ? 0.12 : 1} /></div>
      <div className="job-facts">
        <span><b>{pct != null ? `${Math.round(pct)}%` : `${j.done.toLocaleString()}`}</b> {pct != null ? `${j.done.toLocaleString()} / ${j.total.toLocaleString()} ${j.unit}` : j.unit}</span>
        <span>elapsed <b>{fmtSecs(j.elapsed_s)}</b></span>
        {isRunning(j) && j.eta_s != null && <span>~<b>{fmtSecs(j.eta_s)}</b> left</span>}
        {j.updated_at && <span>updated {new Date(j.updated_at).toLocaleTimeString()}</span>}
      </div>
      {j.current && <div className="job-current" title={j.current}>{isRunning(j) ? "Now: " : "Last: "}{j.current}</div>}
      {j.detail && <div className="job-detail">{j.detail}</div>}
    </div>
  );
}

/** Every background job (imports, sync, labelling, wiki builds): live progress, ETA, what it is touching, and a log. */
export function Jobs() {
  const jobs = Object.values(useJobs((s) => s.jobs)).sort((a, b) => (b.updated_at || "").localeCompare(a.updated_at || ""));
  const live = useJobs((s) => s.log);
  // both refresh every 5 s; a failed load says so (with Retry) instead of looking like "no jobs"
  const hist = useLoad(() => api<JobState[]>("/api/jobs?hours=168").then((l) => { useJobs.getState().set(l); return l; }), [], 5000);
  const slog = useLoad(() => api<{ id: number; at: string; job: string; status: string; text: string }[]>("/api/jobs/log?n=150"), [], 5000);
  const serverLog = slog.data || [];
  // the server's milestone log (so what happened before this page opened shows too) + anything newer from the live stream
  const newest = serverLog[0]?.at || "";
  const log = [...live.filter((l) => l.at > newest), ...serverLog];
  const running = jobs.filter(isRunning);
  const finished = jobs.filter((j) => !isRunning(j));

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Jobs</h1>
          <p>Everything KBOS does in the background — imports, the nightly sync, labelling, wiki builds — live. Jobs run one at a time;
            a job that has to wait says so. Run more from a terminal: <code>kbos sync</code>, <code>kbos ingest &lt;folder&gt;</code>, <code>kbos wiki build</code>.</p>
        </div>
      </div>

      <h3 className="section-label"><Activity size={14} /> Running now · {running.length}</h3>
      {running.length === 0 && hist.error
        ? <div className="card muted small" style={{ marginBottom: 16 }}>Unknown: the job list didn't load (see below).</div>
        : running.length === 0
        ? <div className="card muted small" style={{ marginBottom: 16 }}>Nothing running. The nightly sync starts at 2:00 AM (scheduled task “KBOS nightly sync”).</div>
        : <div className="grid grid-2" style={{ marginBottom: 16 }}>{running.map((j) => <JobCard key={j.job_id} j={j} />)}</div>}

      <div className="grid grid-2">
        <div>
          <h3 className="section-label">Finished · last 7 days</h3>
          {hist.error && <LoadError what="the job history" error={hist.error} retry={hist.retry} busy={hist.loading} />}
          {hist.data === null && !hist.error ? <div className="muted small"><Loader2 size={14} className="spin" /></div>
            : finished.length === 0 ? (hist.error ? null : <Empty title="No finished jobs yet">They appear here with how long they took.</Empty>)
            : <div className="col" style={{ gap: 10 }}>{finished.slice(0, 20).map((j) => <JobCard key={j.job_id} j={j} />)}</div>}
        </div>
        <div>
          <h3 className="section-label">Live log</h3>
          <div className="card job-log">
            {slog.error && <LoadError what="the job log" error={slog.error} retry={slog.retry} busy={slog.loading} />}
            {log.length === 0 && slog.error ? null : log.length === 0 ? <div className="muted small">Milestones appear here as they happen (job started, folder finished, page compiled, done).</div>
              : log.map((l, i) => (
                <div key={i} className={`job-log-line ${l.status}`}>
                  <span className="mono muted">{new Date(l.at).toLocaleTimeString()}</span> {l.text}
                </div>
              ))}
          </div>
        </div>
      </div>
    </div>
  );
}
