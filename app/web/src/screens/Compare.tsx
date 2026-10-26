import { useEffect } from "react";
import { Columns3, Loader2, Play, Plus, Snowflake, Trash2, Trophy } from "lucide-react";
import { useCompare, type Column } from "../store/compare";
import { useSettings } from "../store/settings";
import { useKeys } from "../store/keys";
import { Markdown } from "../components/Markdown";
import { SourceCards } from "../components/Sources";
import { Empty } from "../components/ui";
import { ms, usd } from "../lib/format";

export function Compare() {
  const c = useCompare();
  const { config } = useSettings();
  const keys = useKeys((s) => s.keys);
  const providers = config?.providers.filter((p) => p.allowed) || [];

  useEffect(() => {
    if (!c.targets.length && providers.length) {
      const ready = providers.filter((p) => p.configured || keys[p.name] || !p.needs_key);
      c.setTargets(ready.slice(0, 2).map((p) => ({ provider: p.name, model: p.model })));
    }
  }, [providers.length]); // eslint-disable-line

  const done = c.columns.filter((x) => x.status === "done");
  const best = (f: (x: Column) => number | undefined | null) => {
    const vals = done.map(f).filter((v): v is number => v != null && v > 0);
    return vals.length > 1 ? Math.min(...vals) : null;
  };
  const fastest = best((x) => x.latencyMs);
  const cheapest = best((x) => x.cost);
  const firstTok = best((x) => x.firstTokenMs);

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Compare models</h1>
          <p>Same prompt, several models, side by side — answer quality, speed, and cost.</p>
        </div>
      </div>

      <div className="card" style={{ marginBottom: 18 }}>
        <textarea className="textarea" placeholder="A question or task to compare…" value={c.prompt} onChange={(e) => c.setPrompt(e.target.value)} />
        <div className="row" style={{ marginTop: 10 }}>
          {c.targets.map((t, i) => {
            const info = providers.find((p) => p.name === t.provider);
            return (
              <span key={i} className="pill">
                <select value={t.provider} onChange={(e) => {
                  const p = providers.find((x) => x.name === e.target.value)!;
                  c.setTargets(c.targets.map((x, j) => (j === i ? { provider: p.name, model: p.model } : x)));
                }}>
                  {providers.map((p) => <option key={p.name} value={p.name}>{p.name}{p.configured || keys[p.name] || !p.needs_key ? "" : " (no key)"}</option>)}
                </select>
                {info && info.models.length > 1 && (
                  <select value={t.model} onChange={(e) => c.setTargets(c.targets.map((x, j) => (j === i ? { ...x, model: e.target.value } : x)))}>
                    {info.models.map((m) => <option key={m}>{m}</option>)}
                  </select>
                )}
                <button className="btn btn-ghost btn-icon btn-sm" style={{ width: 20, height: 20 }} onClick={() => c.setTargets(c.targets.filter((_, j) => j !== i))} aria-label="Remove"><Trash2 size={12} /></button>
              </span>
            );
          })}
          {c.targets.length < 4 && providers.length > 0 && (
            <button className="pill" onClick={() => c.setTargets([...c.targets, { provider: providers[0].name, model: providers[0].model }])}><Plus size={13} /> Add model</button>
          )}
          <label className="check small" title="All models answer from the same evidence packet, so differences are the models', not the searches'">
            <input type="checkbox" checked={!c.independent} onChange={(e) => c.setIndependent(!e.target.checked)} /> <Snowflake size={13} /> Frozen evidence
          </label>
          <span className="spacer" />
          <button className="btn btn-primary btn-sm" disabled={c.busy || !c.prompt.trim() || !c.targets.length} onClick={() => c.run()}>
            {c.busy ? <Loader2 size={14} className="spin" /> : <Play size={14} />} Run comparison
          </button>
        </div>
        {c.independent && <div className="note-box" style={{ marginTop: 10 }}>Independent mode: each model answers without shared evidence. This compares whole systems and can cost more.</div>}
      </div>

      {c.columns.length === 0 ? (
        <Empty icon={<Columns3 size={34} />} title="Pick two or more models">Results stream in side by side with time-to-first-token, total time, tokens and cost.</Empty>
      ) : (
        <>
          <div className="compare-grid">
            {c.columns.map((col) => (
              <div key={col.key} className="card compare-col fade">
                <div className="row">
                  <b>{col.provider}</b><span className="muted small ellipsis">{col.model}</span>
                  <span className="spacer" />
                  {col.status === "streaming" || col.status === "waiting" ? <Loader2 size={14} className="spin" /> : null}
                  {col.status === "done" && fastest && col.latencyMs === fastest && <span className="badge badge-ok"><Trophy size={11} /> fastest</span>}
                </div>
                <div className="metrics">
                  <div className={`metric ${firstTok && col.firstTokenMs === firstTok ? "win" : ""}`}>first token<b>{ms(col.firstTokenMs)}</b></div>
                  <div className={`metric ${fastest && col.latencyMs === fastest ? "win" : ""}`}>total<b>{ms(col.latencyMs)}</b></div>
                  <div className="metric">tokens<b>{col.tokensOut != null ? (col.tokensIn || 0) + col.tokensOut : "—"}</b></div>
                  <div className={`metric ${cheapest && col.cost === cheapest ? "win" : ""}`}>cost<b>{col.status === "done" ? usd(col.cost) : "—"}</b></div>
                </div>
                {col.error ? <div className="error-box">{col.error}</div> : <Markdown text={col.text || (col.status === "waiting" ? "…" : "")} streaming={col.status === "streaming"} />}
                {col.citations && col.citations.length > 0 && <div className="small muted">{col.citations.length} citation(s) to shared evidence</div>}
              </div>
            ))}
          </div>
          {c.sources.length > 0 && (
            <div style={{ marginTop: 18 }}>
              <div className="small muted" style={{ marginBottom: 8 }}>{c.frozen ? "Frozen evidence packet shared by all models" : "Evidence"}</div>
              <SourceCards items={c.sources} />
            </div>
          )}
        </>
      )}
    </div>
  );
}
