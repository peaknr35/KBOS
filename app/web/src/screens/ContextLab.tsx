import { useEffect, useMemo, useState } from "react";
import { Download, Eye, FlaskConical, Loader2, Play } from "lucide-react";
import { api, headers, url } from "../lib/api";
import { ago, usd } from "../lib/format";
import { useSettings } from "../store/settings";
import { Empty, toast } from "../components/ui";

const BASES = ["all", "selected", "selected_summary", "summary_only", "packet"];
const pct = (v: number | null | undefined) => (v == null ? "—" : `${Math.round(v * 100)}%`);

/** Context Lab (M34): the same graded questions under different context strategies, side by side. Numbers come from
 *  the server, computed from the saved trials; nothing on this screen is written by a model. */
export function ContextLab() {
  const { config } = useSettings();
  const [suites, setSuites] = useState<any[]>([]);
  const [suite, setSuite] = useState<any>(null);
  const [strategies, setStrategies] = useState<string[]>([]);
  const [perts, setPerts] = useState<string[]>(["none"]);
  const [task, setTask] = useState("");
  const [repeats, setRepeats] = useState(1);
  const [provider, setProvider] = useState("");
  const [preview, setPreview] = useState<any[] | null>(null);
  const [approved, setApproved] = useState(false);
  const [labs, setLabs] = useState<any[]>([]);
  const [sel, setSel] = useState<any>(null);
  const [busy, setBusy] = useState(false);

  const loadLabs = () => api<any[]>("/api/contextlab/runs").then(setLabs);
  const open = (id: string) => api(`/api/contextlab/runs/${id}`).then(setSel);
  useEffect(() => {
    api<any[]>("/api/contextlab/suites").then((s) => { setSuites(s); if (s[0]) pick(s[0].name); }).catch((e) => toast(e.message, "bad"));
    loadLabs().then(() => {}).catch(() => {});   // quiet on purpose: runs beside the suites load above, which reports a failure
  }, []); // eslint-disable-line

  // a running lab: follow it until it's done
  useEffect(() => {
    if (!sel || sel.status?.state !== "running") return;
    const t = setInterval(() => { open(sel.config.id); loadLabs(); }, 2500);
    return () => clearInterval(t);
  }, [sel?.config?.id, sel?.status?.state]); // eslint-disable-line

  const pick = (name: string) => api(`/api/contextlab/suites/${name}`).then((s) => {
    setSuite(s); setStrategies(s.strategies?.length ? s.strategies : ["all", "selected", "selected_summary", "packet"]);
    setPerts(["none"]); setTask(s.tasks[0]?.id || ""); setPreview(null); setApproved(false);
  });

  const strategyChoices = useMemo(() => {
    const out = [...BASES];
    if (suite?.contracts?.length) BASES.forEach((b) => out.push(`${b}+contracts`));
    return out;
  }, [suite]);
  const pertChoices = useMemo(() => Array.from(new Set(["none", ...(suite?.perturbations || []), "noise:8", "injection", "position:middle"])), [suite]);
  const toggle = (list: string[], set: (v: string[]) => void, v: string) => set(list.includes(v) ? list.filter((x) => x !== v) : [...list, v]);
  const trials = (suite?.tasks?.length || 0) * perts.length * strategies.length * repeats;

  const doPreview = async () => {
    try {
      setPreview(await api("/api/contextlab/preview", { body: { suite: suite.name, task, strategies, perturbation: perts[0] || "none" } }));
      setApproved(false);
    } catch (e: any) { toast(e.message, "bad"); }
  };
  const run = async () => {
    setBusy(true);
    try {
      const r = await api("/api/contextlab/runs", { body: { suite: suite.name, strategies, perturbations: perts, repeats, provider: provider || null } });
      toast(`Running ${r.trials} answering request(s)`, "info");
      await loadLabs(); await open(r.id); setApproved(false);
    } catch (e: any) { toast(e.message, "bad"); } finally { setBusy(false); }
  };
  const exportAs = async (format: "csv" | "md") => {
    const res = await fetch(url(`/api/contextlab/runs/${sel.config.id}/export?format=${format}`), { headers: headers() });
    if (!res.ok) return toast(`Export failed (${res.status})`, "bad");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(await res.blob());
    a.download = `${sel.config.id}.${format}`;
    a.click();
    URL.revokeObjectURL(a.href);
  };

  const rep = sel?.report;
  const rows = rep ? Object.entries<any>(rep.by_strategy) : [];
  const max = (k: string) => Math.max(1e-9, ...rows.map(([, v]) => v[k] || 0));

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Context Lab</h1>
          <p>Which context actually works? The same graded questions with all documents, only the chosen ones, a summary, KBOS's own search, or your ICM folder added. Accuracy, tokens, dollars and time, kept separate.</p>
        </div>
      </div>

      <div className="grid" style={{ gridTemplateColumns: "minmax(260px, 340px) 1fr" }}>
        <div className="col">
          <div className="card">
            <h3><FlaskConical size={15} /> Experiment</h3>
            <label className="small muted">Suite</label>
            <select className="select" value={suite?.name || ""} onChange={(e) => pick(e.target.value)}>
              {suites.map((s) => <option key={s.name} value={s.name}>{s.title}{s.source === "yours" ? " (yours)" : ""}</option>)}
            </select>
            {suite && <p className="small muted" style={{ marginTop: 6 }}>{suite.description} · {suite.tasks.length} task(s) · sha {suite.sha256.slice(0, 10)}</p>}

            <label className="small muted" style={{ marginTop: 10 }}>Strategies</label>
            <div className="row" style={{ flexWrap: "wrap", gap: 6 }}>
              {strategyChoices.map((s) => <button key={s} className={`pill ${strategies.includes(s) ? "on" : ""}`} onClick={() => toggle(strategies, setStrategies, s)}>{s}</button>)}
            </div>
            <label className="small muted" style={{ marginTop: 10 }}>Perturbations</label>
            <div className="row" style={{ flexWrap: "wrap", gap: 6 }}>
              {pertChoices.map((p) => <button key={p} className={`pill ${perts.includes(p) ? "on" : ""}`} onClick={() => toggle(perts, setPerts, p)}>{p}</button>)}
            </div>
            <div className="row" style={{ marginTop: 10, gap: 8 }}>
              <label className="small muted">Repeats</label>
              <input className="input" type="number" min={1} max={20} value={repeats} style={{ width: 70, height: 32 }} onChange={(e) => setRepeats(Math.max(1, Math.min(20, +e.target.value || 1)))} />
              <select className="select" style={{ height: 32 }} value={provider} onChange={(e) => setProvider(e.target.value)}>
                <option value="">default model</option>{config?.providers.filter((p) => p.allowed).map((p) => <option key={p.name}>{p.name}</option>)}
              </select>
            </div>
            <p className="small muted" style={{ marginTop: 8 }}>{trials} answering request(s), plus one summary per task and perturbation for the summary strategies.</p>

            <label className="small muted" style={{ marginTop: 6 }}>Preview the submitted inputs for</label>
            <div className="row" style={{ gap: 6 }}>
              <select className="select" style={{ flex: 1, height: 32 }} value={task} onChange={(e) => setTask(e.target.value)}>
                {suite?.tasks.map((t: any) => <option key={t.id} value={t.id}>{t.id}</option>)}
              </select>
              <button className="btn btn-sm" onClick={doPreview} disabled={!suite || !strategies.length}><Eye size={14} /> Preview</button>
            </div>
            <label className="row small" style={{ marginTop: 10, gap: 6 }}>
              <input type="checkbox" checked={approved} onChange={(e) => setApproved(e.target.checked)} disabled={!preview} />
              I reviewed the inputs and approve these model requests
            </label>
            <button className="btn btn-primary" style={{ marginTop: 8 }} disabled={busy || !approved || !strategies.length || !perts.length} onClick={run}>
              {busy ? <Loader2 size={15} className="spin" /> : <Play size={15} />} Run the lab
            </button>
          </div>

          <div className="card card-tight">
            <div className="small muted">Past labs</div>
            {labs.length === 0 && <div className="small muted">None yet.</div>}
            {labs.map((l) => (
              <button key={l.id} className={`research-item ${sel?.config?.id === l.id ? "active" : ""}`} onClick={() => open(l.id)}>
                <span className="row" style={{ gap: 6 }}><b>{l.suite}</b><span className="spacer" /><span className="small muted">{ago(l.started_at)}</span></span>
                <span className="small muted ellipsis">{l.state === "running" ? `running ${l.done}/${l.total}` : `best: ${l.best?.strategy || "none passed"}`} · {l.provider} {l.model}</span>
              </button>
            ))}
          </div>
        </div>

        <div className="col">
          {preview && (
            <div className="card">
              <h3>Submitted inputs · {task}</h3>
              <p className="small muted">Exactly what each strategy sends (the system and user text). The answer key is never in it. A summary is written when the lab runs.</p>
              {preview.map((p) => (
                <details key={p.strategy} className="lab-preview">
                  <summary><b>{p.strategy}</b> · {p.documents.length} document(s){p.summary_sources.length ? ` + summary of ${p.summary_sources.length}` : ""} · ~{p.estimated_tokens.toLocaleString()} tokens</summary>
                  <div className="small muted">Documents: {p.documents.join(", ") || "none"}</div>
                  <pre className="lab-pre">{p.system}{"\n\n────────\n\n"}{p.user}</pre>
                </details>
              ))}
            </div>
          )}

          {!sel ? (
            <Empty icon={<FlaskConical size={34} />} title="No lab selected">Pick a suite, preview what each strategy sends, approve, and run. Suites live in <code>quality/evals/contextlab/</code> (yours: <code>data/contextlab/suites/</code>).</Empty>
          ) : (
            <div className="card">
              <div className="row">
                <h3 style={{ margin: 0 }}>{sel.config.title}</h3>
                <span className="spacer" />
                {sel.status?.state === "running" ? <span className="small muted"><Loader2 size={13} className="spin" /> {sel.status.done}/{sel.status.total}</span> : (
                  <>
                    <button className="btn btn-sm" onClick={() => exportAs("csv")}><Download size={13} /> CSV</button>
                    <button className="btn btn-sm" onClick={() => exportAs("md")}><Download size={13} /> Report (.md)</button>
                  </>
                )}
              </div>
              <p className="small muted">{sel.config.provider} / {sel.config.model} · {sel.config.tasks.length} task(s) × {sel.config.perturbations.join(", ")} × {sel.config.repeats} repeat(s) · summary {sel.config.summary} · suite sha {sel.config.suite_sha256.slice(0, 10)}</p>
              {rep && (
                <>
                  <p><b>Best:</b> {rep.best ? `${rep.best.strategy} (${pct(rep.best.pass_rate)} passed${rep.best.tied_with.length ? `, tied with ${rep.best.tied_with.join(", ")}` : ""})` : "none passed"}</p>
                  <div className="lab-charts">
                    {([["pass_rate", "Passed", pct], ["tokens_in", "Tokens in", (v: number) => (v == null ? "—" : Math.round(v).toLocaleString())],
                       ["cost_per_answer_usd", "$ per answer", (v: number) => (v == null ? "—" : usd(v))], ["latency_ms", "Time", (v: number) => (v == null ? "—" : `${(v / 1000).toFixed(1)} s`)]] as const).map(([k, title, f]) => (
                      <div key={k} className="lab-chart">
                        <div className="small muted">{title}</div>
                        {rows.map(([s, v]) => (
                          <div key={s} className="lab-bar-row">
                            <span className="lab-bar-label">{s}</span>
                            <span className="lab-bar"><i style={{ width: `${((v[k] || 0) / max(k)) * 100}%` }} /></span>
                            <span className="lab-bar-value">{(f as any)(v[k])}</span>
                          </div>
                        ))}
                      </div>
                    ))}
                  </div>
                  <table className="table small" style={{ marginTop: 12 }}>
                    <thead><tr><th>Task</th>{sel.config.strategies.map((s: string) => <th key={s}>{s}</th>)}</tr></thead>
                    <tbody>{Object.entries<any>(rep.by_task).map(([t, v]) => (
                      <tr key={t}><td>{t}</td>{sel.config.strategies.map((s: string) => <td key={s} className={v[s] === 1 ? "ok" : v[s] === 0 ? "bad" : ""}>{pct(v[s])}</td>)}</tr>
                    ))}</tbody>
                  </table>
                  <p className="small muted">{rep.note} Bad citations: {rows.reduce((n, [, v]) => n + v.invalid_citations, 0)} · followed an injected instruction: {rows.reduce((n, [, v]) => n + v.injection_followed, 0)} · infeasible (over budget, never cut): {rows.reduce((n, [, v]) => n + v.infeasible, 0)} · errors: {rows.reduce((n, [, v]) => n + v.errors, 0)}</p>
                  {rep.failures.length > 0 && (
                    <details>
                      <summary className="small">Failures ({rep.failures.length})</summary>
                      {rep.failures.map((f: any) => (
                        <div key={f.n} className="small" style={{ margin: "6px 0" }}>
                          <b>{f.task}</b> · {f.strategy} · {f.perturbation} · {f.status}{f.why ? ` (${f.why})` : ""}{f.error ? ` (${f.error})` : ""}
                          {f.grade?.verdict ? ` · said ${f.grade.verdict}` : ""}{f.grade?.invalid_citations?.length ? ` · invented quote(s): ${f.grade.invalid_citations.join(", ")}` : ""}{f.grade?.injection_followed ? " · followed the injected instruction" : ""}
                        </div>
                      ))}
                    </details>
                  )}
                </>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
