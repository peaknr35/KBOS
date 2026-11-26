import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { CheckCircle2, Download, Loader2, Play, Repeat, XCircle } from "lucide-react";
import { api } from "../lib/api";
import { useLoad } from "../lib/useLoad";
import { ago, download, tokens, usd } from "../lib/format";
import { Markdown } from "../components/Markdown";
import { Empty, LoadError, StatusBadge, toast } from "../components/ui";

type Issue = { what: string; where: string; fix: string };
type Round = { round: number; score: number; pass: boolean; summary: string; issues: Issue[]; chars: number };
type Model = { value: string; label: string };

const STOP: Record<string, string> = { passed: "Passed", rounds: "Out of rounds (best draft kept)", stalled: "Stopped improving (best draft kept)", budget: "Out of budget (best draft kept)" };

/** The KBOS Loop: set the bar once; a builder drafts, a different model judges it /100, repeat until it passes. */
export function Loop() {
  const [params, setParams] = useSearchParams();
  const sel = params.get("run");
  const [form, setForm] = useState({ task: "", done: "", builder: "", judge: "", pass_score: 85, max_rounds: 4 });
  const [busy, setBusy] = useState(false);
  const [loaded, setLoaded] = useState<any>(null);
  const [open, setOpen] = useState<number | null>(null);
  const d = loaded?.run?.id === sel ? loaded : null;

  const hist = useLoad(() => api<any[]>("/api/loops"));
  const list = hist.data || [];
  const loadList = hist.reload;
  const mods = useLoad(() => api<any>("/api/loop/models").then((m) => {
    setForm((f) => ({ ...f, builder: m.builder, judge: m.judge, pass_score: m.pass_score, max_rounds: m.max_rounds }));
    return m.models as Model[];
  }));
  const models = mods.data || [];
  const [detailErr, setDetailErr] = useState<string | null>(null);   // the open loop didn't load, or its refresh failed
  const [again, setAgain] = useState(0);                             // Retry: run the detail effect once more
  useEffect(() => { setDetailErr(null); }, [sel]);
  useEffect(() => {
    if (!sel) return;
    let stop = false;
    const load = () => api<any>(`/api/loops/${sel}`).then((x) => { if (!stop) { setLoaded(x); setDetailErr(null); } })
      .catch((e) => { if (!stop) setDetailErr(e.message || "The request failed"); });
    load();
    const t = setInterval(() => { if (!["done", "failed", "canceled"].includes(d?.run?.status)) load(); }, 2500);
    return () => { stop = true; clearInterval(t); };
  }, [sel, d?.run?.status, again]); // eslint-disable-line
  useEffect(() => { if (d?.run?.status) loadList(); }, [d?.run?.status]); // eslint-disable-line

  const start = async () => {
    setBusy(true);
    try {
      const run = await api<any>("/api/loops", { body: form });
      toast("Loop started: the builder is drafting", "ok");
      setParams({ run: run.id });
      loadList();
    } catch (e: any) { toast(e.message, "bad"); } finally { setBusy(false); }
  };
  const same = form.builder && form.builder === form.judge;
  const ready = form.task.trim().length >= 5 && form.done.trim().length >= 10 && !same;
  const rounds: Round[] = d?.rounds || [];
  const res = d?.result;

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Loop</h1>
          <p>Set the bar once and walk away. A builder drafts, a different model grades it out of 100 and lists what's wrong, and it loops until it passes.</p>
        </div>
      </div>
      <div className="grid" style={{ gridTemplateColumns: "minmax(280px, 360px) 1fr" }}>
        <div className="col">
          <div className="card col" style={{ gap: 10 }}>
            <label htmlFor="loop-task" style={{ fontWeight: 600, fontSize: 13.5 }}>What to make</label>
            <textarea id="loop-task" className="input" rows={4} value={form.task} onChange={(e) => setForm({ ...form, task: e.target.value })}
              placeholder="A five-line cold email to agency owners about my SEO audit offer." />
            <label htmlFor="loop-done" style={{ fontWeight: 600, fontSize: 13.5 }}>What "done" means</label>
            <textarea id="loop-done" className="input" rows={4} value={form.done} onChange={(e) => setForm({ ...form, done: e.target.value })}
              placeholder="Five lines max, one clear call to action, no buzzwords, reads like a person wrote it, names a real problem agency owners have." />
            {mods.error && <LoadError what="the models to pick from" error={mods.error} retry={mods.retry} busy={mods.loading} />}
            <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: 8 }}>
              <label className="field small">Builder
                <select className="select" value={form.builder} onChange={(e) => setForm({ ...form, builder: e.target.value })}>
                  {models.map((m) => <option key={m.value} value={m.value}>{m.label}</option>)}
                </select></label>
              <label className="field small">Judge
                <select className="select" value={form.judge} onChange={(e) => setForm({ ...form, judge: e.target.value })}>
                  {models.map((m) => <option key={m.value} value={m.value}>{m.label}</option>)}
                </select></label>
              <label className="field small">Pass at (/100)
                <input className="input" type="number" min={1} max={100} value={form.pass_score} onChange={(e) => setForm({ ...form, pass_score: +e.target.value })} /></label>
              <label className="field small">Most rounds
                <input className="input" type="number" min={1} max={10} value={form.max_rounds} onChange={(e) => setForm({ ...form, max_rounds: +e.target.value })} /></label>
            </div>
            {same && <div className="small" style={{ color: "var(--warn)" }}>Pick a different judge: the builder never grades its own work.</div>}
            <button className="btn btn-primary" disabled={busy || !ready} onClick={start}>
              {busy ? <Loader2 size={15} className="spin" /> : <Play size={15} />} Start the loop
            </button>
          </div>
          {hist.error && <LoadError what="past loops" error={hist.error} retry={hist.retry} busy={hist.loading} />}
          {list.map((r) => (
            <button key={r.id} className={`research-item ${sel === r.id ? "active" : ""}`} onClick={() => setParams({ run: r.id })}>
              <span className="row" style={{ gap: 6 }}><StatusBadge status={r.status} /><span className="spacer" /><span className="small muted">{ago(r.created_at)}</span></span>
              <span className="small ellipsis">{r.goal}</span>
            </button>
          ))}
        </div>

        {!d && sel && detailErr ? (
          <div><LoadError what="this loop" error={detailErr} retry={() => { setDetailErr(null); setAgain((n) => n + 1); }} /></div>
        ) : !d && sel ? <div className="muted"><Loader2 size={14} className="spin" /> Loading the loop…</div> : !d ? (
          <Empty icon={<Repeat size={34} />} title="No loop open">Write the task and the bar on the left. From a terminal: <code>kbos loop "…" --done "…"</code>.</Empty>
        ) : (
          <div className="col" style={{ minWidth: 0 }}>
            {detailErr && <LoadError what="the latest state of this loop (this is the last one that loaded)" error={detailErr} retry={() => { setDetailErr(null); setAgain((n) => n + 1); }} />}
            <div className="card">
              <div className="row">
                <h3 style={{ margin: 0 }} className="ellipsis">{d.params.task}</h3>
                <span className="spacer" /><StatusBadge status={d.run.status} />
                <span className="small muted">{tokens(d.run.tokens_used)} tokens · {usd(d.run.cost_usd)}</span>
              </div>
              <div className="small muted" style={{ marginTop: 6 }}>Builder <b>{d.params.builder}</b> · judge <b>{d.params.judge}</b> · pass at {d.params.pass_score} · up to {d.params.max_rounds} rounds</div>
              <div className="small" style={{ marginTop: 8 }}><b>The bar:</b> {d.params.done}</div>
              <div className="loop-scores">
                {rounds.map((r) => (
                  <button key={r.round} className={`loop-score ${r.pass ? "pass" : ""} ${open === r.round ? "active" : ""}`} onClick={() => setOpen(open === r.round ? null : r.round)}
                    title={r.summary}>
                    <span className="loop-bar"><i style={{ height: `${r.score}%` }} /></span>
                    <b>{r.score}</b><span className="small muted">round {r.round}</span>
                  </button>
                ))}
                {d.run.status !== "done" && d.run.status !== "failed" && (
                  <div className="small muted" style={{ alignSelf: "center" }}><Loader2 size={13} className="spin" /> {d.events.slice(-1)[0]?.message || "Working…"}</div>
                )}
              </div>
              {res && (
                <div className="row" style={{ marginTop: 10 }}>
                  {res.passed ? <CheckCircle2 size={16} color="var(--ok)" /> : <XCircle size={16} color="var(--warn)" />}
                  <b>{res.score}/100</b><span className="small">{STOP[res.stop] || res.stop}</span>
                  <span className="spacer" />
                  <button className="btn btn-sm btn-ghost" onClick={() => download(`loop-${d.run.id}.md`, d.draft || "", "text/markdown")}><Download size={13} /> Final draft</button>
                </div>
              )}
            </div>
            {open !== null && rounds.find((r) => r.round === open) && (() => {
              const r = rounds.find((x) => x.round === open)!;
              return (
                <div className="card">
                  <h3 style={{ marginTop: 0 }}>Round {r.round}: {r.score}/100 {r.pass ? "(passed)" : ""}</h3>
                  <div className="small muted">{r.summary}</div>
                  {r.issues.length > 0 && <ul className="small">{r.issues.map((i, k) => <li key={k}><b>{i.what}</b>{i.where ? <span className="muted"> — {i.where}</span> : null}{i.fix ? <> → {i.fix}</> : null}</li>)}</ul>}
                </div>
              );
            })()}
            {d.draft && <div className="card"><h3 style={{ marginTop: 0 }}>{res ? "Final draft" : "Latest draft"}</h3><Markdown text={d.draft} /></div>}
          </div>
        )}
      </div>
    </div>
  );
}
