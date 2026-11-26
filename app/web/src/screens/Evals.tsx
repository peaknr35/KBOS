import { useState } from "react";
import { CheckCircle2, FlaskRound, Loader2, Play, XCircle } from "lucide-react";
import { api } from "../lib/api";
import { useLoad } from "../lib/useLoad";
import { ago, ms, tokens, usd } from "../lib/format";
import { useSettings } from "../store/settings";
import { Empty, LoadError, toast } from "../components/ui";
import { ModelScoreboard } from "../components/ModelScoreboard";
import { ProofPanels } from "../components/ProofPanels";

export function Evals() {
  const { config } = useSettings();
  const [sel, setSel] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [label, setLabel] = useState("");
  const [provider, setProvider] = useState("");
  const open = (id: string) => api(`/api/evals/${id}`).then(setSel).catch((e) => toast(e.message, "bad"));
  const ev = useLoad(() => api<any[]>("/api/evals").then((r) => { if (r[0] && !sel) open(r[0].id); return r; }));
  const runs = ev.data || [];
  const load = ev.reload;

  const run = async () => {
    setBusy(true);
    try {
      const rep = await api("/api/evals", { body: { label, provider: provider || null } });
      toast(`${rep.summary.passed}/${rep.summary.cases} passed`, rep.summary.passed === rep.summary.cases ? "ok" : "info");
      await load();
      open(rep.id);
    } catch (e: any) { toast(e.message, "bad"); } finally { setBusy(false); }
  };

  const trend = [...runs].reverse().slice(-24);
  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Proof</h1>
          <p>What you can show: answers you signed off, time you measured, and evals that say whether a change made KBOS
            better (quality and cost, run against a throwaway database). The trust benchmark: <code>kbos trustbench</code>.</p>
        </div>
        <div className="row">
          <input className="input" style={{ width: 200, height: 36 }} placeholder="label (e.g. prompt v2)" value={label} onChange={(e) => setLabel(e.target.value)} />
          <select className="select" style={{ width: 150, height: 36 }} value={provider} onChange={(e) => setProvider(e.target.value)}>
            <option value="">default model</option>{config?.providers.filter((p) => p.allowed).map((p) => <option key={p.name}>{p.name}</option>)}
          </select>
          <button className="btn btn-primary" disabled={busy} onClick={run}>{busy ? <Loader2 size={15} className="spin" /> : <Play size={15} />} Run evals</button>
        </div>
      </div>

      <ProofPanels />
      <ModelScoreboard />

      {ev.error && <LoadError what="the eval runs" error={ev.error} retry={ev.retry} busy={ev.loading} />}
      {!ev.data ? (ev.error ? null : <Loader2 className="spin" />) : runs.length === 0 ? (
        <Empty icon={<FlaskRound size={34} />} title="No eval runs yet">Run the suite to get a baseline, then re-run after each change. Cases live in <code>quality/evals/cases/</code>.</Empty>
      ) : (
        <div className="grid" style={{ gridTemplateColumns: "minmax(240px, 300px) 1fr" }}>
          <div className="col">
            <div className="card card-tight">
              <div className="small muted">Pass rate over time</div>
              <div className="spark" style={{ marginTop: 6 }}>{trend.map((r) => <i key={r.id} title={`${r.label || r.id}: ${(r.summary.pass_rate * 100).toFixed(0)}%`} style={{ height: `${Math.max(6, r.summary.pass_rate * 100)}%`, background: r.summary.pass_rate === 1 ? "var(--ok)" : "var(--accent)" }} />)}</div>
            </div>
            {runs.map((r) => (
              <button key={r.id} className={`research-item ${sel?.id === r.id ? "active" : ""}`} onClick={() => open(r.id)}>
                <span className="row" style={{ gap: 6 }}><b>{(r.summary.pass_rate * 100).toFixed(0)}%</b><span className="muted small">{r.summary.passed}/{r.summary.cases}</span><span className="spacer" /><span className="small muted">{ago(r.created_at)}</span></span>
                <span className="small muted ellipsis">{r.label || "unlabeled"} · {r.provider} {r.model}</span>
              </button>
            ))}
          </div>
          {sel && (
            <div className="card fade" style={{ minWidth: 0 }}>
              <div className="row" style={{ marginBottom: 12 }}>
                <h3 style={{ margin: 0 }}>{sel.label || sel.id} <span className="muted small">· {sel.provider} {sel.model}</span></h3>
                <span className="spacer" />
                <span className="small muted">{tokens(sel.summary.tokens)} tokens · {usd(sel.summary.cost_usd)} · avg {ms(sel.summary.avg_latency_ms)}</span>
              </div>
              {sel.diff && (
                <div className="row small" style={{ marginBottom: 12 }}>
                  <span className={`badge ${sel.diff.pass_rate_delta > 0 ? "badge-ok" : sel.diff.pass_rate_delta < 0 ? "badge-bad" : ""}`}>pass rate {sel.diff.pass_rate_delta >= 0 ? "+" : ""}{(sel.diff.pass_rate_delta * 100).toFixed(0)}% vs previous</span>
                  <span className="badge">tokens {sel.diff.tokens_delta >= 0 ? "+" : ""}{sel.diff.tokens_delta}</span>
                  {sel.diff.fixed.map((c: string) => <span key={c} className="badge badge-ok">fixed {c}</span>)}
                  {sel.diff.regressed.map((c: string) => <span key={c} className="badge badge-bad">regressed {c}</span>)}
                </div>
              )}
              <div style={{ overflowX: "auto" }}>
                <table className="table">
                  <thead><tr><th></th><th>Case</th><th>Area</th><th>Score</th><th>Time</th><th>Tokens</th><th>Checks</th></tr></thead>
                  <tbody>{sel.results.map((r: any) => (
                    <tr key={r.id}>
                      <td>{r.passed ? <CheckCircle2 size={16} color="var(--ok)" /> : <XCircle size={16} color="var(--bad)" />}</td>
                      <td><b>{r.case_id}</b>{r.detail.output && <div className="small muted ellipsis" style={{ maxWidth: 360 }}>{r.detail.output}</div>}</td>
                      <td><span className="badge">{r.area}</span></td>
                      <td>{(r.score * 100).toFixed(0)}%</td>
                      <td className="small">{ms(r.latency_ms)}</td>
                      <td className="small">{r.tokens}</td>
                      <td className="small">{r.detail.checks.map((c: any, i: number) => <div key={i} style={{ color: c.passed ? "var(--muted)" : "var(--bad)" }}>{c.passed ? "✓" : "✗"} {c.grader} {c.detail}</div>)}</td>
                    </tr>
                  ))}</tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
