import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Download, Gavel, Loader2, Play, Printer, ShieldAlert, DoorOpen, DoorClosed } from "lucide-react";
import { api } from "../lib/api";
import { useLoad } from "../lib/useLoad";
import { ago, download, tokens, usd } from "../lib/format";
import { Markdown } from "../components/Markdown";
import { Empty, LoadError, StatusBadge, toast } from "../components/ui";

type Seat = { key: string; name: string; pillar: string; question: string; kind: "role" | "lens"; guard?: boolean; dissent?: boolean };
type Card = {
  seat: string; name: string; kind: string; stance: string; option_scores: Record<string, number>; pillar_score: number;
  confidence: number; ruin_risk: string; door: string; call: string; why: { point?: string; cite?: string; quote?: string; note?: string }[];
  risk: string; change_mind: string; this_week: string; question: string; broken?: boolean;
};

const NO_SEATS: Seat[] = [];
const ASK_ROSTER: { board: string; default: string[] } = { board: "ask", default: [] };
const BAND: Record<string, string> = { GO: "var(--ok)", "GO WITH CONDITIONS": "var(--accent)", RESHAPE: "var(--warn)", "DON'T DO IT": "var(--bad)", WAIT: "var(--warn)" };

export function Council() {
  const [params, setParams] = useSearchParams();
  const board = useLoad(() => api<{ seats: Seat[]; roster: { board: string; default: string[] } }>("/api/council/seats"));
  const seats = board.data?.seats ?? NO_SEATS;
  const roster = board.data?.roster ?? ASK_ROSTER;
  const hist = useLoad(() => api<any[]>("/api/council"));
  const list = hist.data || [];
  const loadList = hist.reload;
  const [detailErr, setDetailErr] = useState<string | null>(null);   // the open council didn't load, or its refresh failed
  const [again, setAgain] = useState(0);                             // Retry: run the detail effect once more
  const [loaded, setDetail] = useState<any>(null);
  const [question, setQuestion] = useState("");
  const [quick, setQuick] = useState(true);
  const [pick, setPick] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [round, setRound] = useState<string>("");
  const [reply, setReply] = useState("");
  const sel = params.get("run");
  const detail = loaded?.run?.id === sel ? loaded : null; // never show the previous council while the next one loads

  useEffect(() => { setDetail(null); setRound(""); setReply(""); setDetailErr(null); }, [sel]);
  useEffect(() => {
    if (!sel) return;
    let stop = false;
    const load = () => api<any>(`/api/council/${sel}`).then((d) => { if (!stop) { setDetail(d); setDetailErr(null); } })
      .catch((e) => { if (!stop) setDetailErr(e.message || "The request failed"); });
    load();
    const t = setInterval(() => { if (!["done", "failed", "canceled"].includes(detail?.run?.status)) load(); }, 2500);
    return () => { stop = true; clearInterval(t); };
  }, [sel, detail?.run?.status, again]); // eslint-disable-line

  useEffect(() => { if (detail?.run?.status) loadList(); }, [detail?.run?.status]); // eslint-disable-line

  const convene = async () => {
    setBusy(true);
    try {
      const run = await api<any>("/api/council", { body: { question, quick, seats: pick } });
      toast("Council convened: the Chair is writing the brief", "ok");
      setQuestion("");
      setParams({ run: run.id });
      loadList();
    } catch (e: any) { toast(e.message, "bad"); } finally { setBusy(false); }
  };
  const answer = async (text: string) => {
    try {
      await api(`/api/runs/${sel}/answers`, { body: { answer: text } });
      setReply("");
    } catch (e: any) { toast(e.message, "bad"); }
  };

  const c = detail?.council;
  const v = c?.verdict;
  const rounds: Record<string, Record<string, Card>> = c?.rounds || {};
  const shown = round && rounds[round] ? round : Object.keys(rounds).sort().pop() || "";
  const seatName = useMemo(() => Object.fromEntries(seats.map((s) => [s.key, s.name])), [seats]);
  const saveMd = () => download(`council-${sel}.md`, detail?.markdown || "", "text/markdown");

  return (
    <div className="page council-page">
      <div className="page-head">
        <div>
          <h1>Council</h1>
          <p>Bring a hard decision. Seats that each own one business question argue it over three rounds, then the Chair scores the verdict.</p>
        </div>
      </div>
      <div className="grid" style={{ gridTemplateColumns: "minmax(280px, 340px) 1fr" }}>
        <div className="col no-print">
          <div className="card col" style={{ gap: 10 }}>
            <label htmlFor="council-question" style={{ fontWeight: 600, fontSize: 13.5 }}>Your decision</label>
            <textarea id="council-question" aria-describedby="council-question-hint" className="input" rows={7} value={question} onChange={(e) => setQuestion(e.target.value)}
              placeholder="The decision and your options. Your numbers (revenue, cash, team), limits (deadline, hours, budget), what success looks like by when, and which way you lean." />
            <div className="row small">
              <label className="row" style={{ gap: 6 }}><input type="checkbox" checked={quick} onChange={(e) => setQuick(e.target.checked)} /> Quick: 4 seats, 2 rounds (full: 5–7 seats, 3 rounds)</label>
            </div>
            <div className="small muted">Seats {pick.length ? `(${pick.length} picked)` : roster.board === "ask" ? "(the Chair recommends, you confirm)" : roster.board === "auto" ? "(the Chair picks)" : "(your default board)"}</div>
            {board.error && <LoadError what="the council seats" error={board.error} retry={board.retry} busy={board.loading} />}
            <div className="row" style={{ gap: 6 }}>
              {seats.map((s) => (
                <button key={s.key} title={s.question} aria-pressed={pick.includes(s.key)}
                  aria-label={`${s.name}${s.kind === "lens" ? " (simulated expert)" : ""}: ${s.question}`} className={`chip ${pick.includes(s.key) ? "chip-on" : ""}`}
                  onClick={() => setPick(pick.includes(s.key) ? pick.filter((k) => k !== s.key) : [...pick, s.key])}>
                  {s.name}{s.kind === "lens" ? " ✦" : ""}
                </button>
              ))}
            </div>
            {question.trim().length < 10 && <div id="council-question-hint" className="small muted">Write at least 10 characters to convene.</div>}
            <button className="btn btn-primary" disabled={busy || question.trim().length < 10} onClick={convene}>
              {busy ? <Loader2 size={15} className="spin" /> : <Play size={15} />} Convene the council
            </button>
          </div>
          {hist.error && <LoadError what="past councils" error={hist.error} retry={hist.retry} busy={hist.loading} />}
          {list.map((r) => (
            <button key={r.id} className={`research-item ${sel === r.id ? "active" : ""}`} onClick={() => setParams({ run: r.id })}>
              <span className="row" style={{ gap: 6 }}><StatusBadge status={r.status} /><span className="spacer" /><span className="small muted">{ago(r.created_at)}</span></span>
              <span className="small ellipsis">{r.goal}</span>
            </button>
          ))}
        </div>

        {!detail && sel && detailErr ? (
          <div><LoadError what="this council" error={detailErr} retry={() => { setDetailErr(null); setAgain((n) => n + 1); }} /></div>
        ) : !detail && sel ? (
          <div className="muted"><Loader2 size={14} className="spin" /> Loading the council…</div>
        ) : !detail ? (
          <Empty icon={<Gavel size={34} />} title="No council open">Write a decision on the left, or open a past council. From a terminal: <code>kbos council "…" --quick</code>.</Empty>
        ) : (
          <div className="col" style={{ minWidth: 0 }}>
            {detailErr && <LoadError what="the latest state of this council (this is the last one that loaded)" error={detailErr} retry={() => { setDetailErr(null); setAgain((n) => n + 1); }} />}
            <div className="card">
              <div className="row">
                <h3 style={{ margin: 0 }} className="ellipsis">{detail.run.goal}</h3>
                <span className="spacer" />
                <StatusBadge status={detail.run.status} />
                <span className="small muted">{tokens(detail.run.tokens_used)} tokens · {usd(detail.run.cost_usd)}</span>
              </div>
              {detail.question && (
                <div className="col" style={{ gap: 8, marginTop: 12 }}>
                  <pre className="small" style={{ whiteSpace: "pre-wrap", color: "var(--warn)", margin: 0 }}>{detail.question}</pre>
                  <div className="row" style={{ flexWrap: "nowrap" }}>
                    <button className="btn btn-primary btn-sm" onClick={() => answer("yes")}>Seat the recommended board</button>
                    <input className="input" style={{ height: 32 }} placeholder="or: seats: offer, money, people — then a blank line and any facts" value={reply}
                      onChange={(e) => setReply(e.target.value)} onKeyDown={(e) => e.key === "Enter" && reply && answer(reply)} />
                    <button className="btn btn-sm" disabled={!reply} onClick={() => answer(reply)}>Send</button>
                  </div>
                </div>
              )}
              {!v && detail.run.status !== "awaiting_input" && (
                <div className="small muted" style={{ marginTop: 10 }}>
                  <Loader2 size={13} className="spin" /> {detail.events.filter((e: any) => e.type === "stage" || e.type === "status").slice(-1)[0]?.message || "Working…"}
                </div>
              )}
            </div>

            {v && (
              <div className="card verdict-card" style={{ borderColor: BAND[v.label] }}>
                <div className="row">
                  <span className="verdict-label" style={{ color: BAND[v.label] }}>{v.label}</span>
                  <b>{v.recommended}</b>
                  <span className="spacer" />
                  <span className="badge">{v.score}/10</span>
                  <span className="badge">spread {v.spread}</span>
                  <span className="badge">confidence {v.confidence}/10</span>
                  <button className="btn btn-sm btn-ghost no-print" onClick={saveMd}><Download size={13} /> .md</button>
                  <button className="btn btn-sm btn-ghost no-print" onClick={() => window.print()}><Printer size={13} /> PDF</button>
                </div>
                {v.overrides.map((o: string) => <div key={o} className="small" style={{ color: "var(--warn)", marginTop: 6 }}>{o}</div>)}
                <div className="col" style={{ gap: 4, marginTop: 10 }}>
                  {v.options.map((o: string) => (
                    <div key={o} className="score-row">
                      <span className="ellipsis" style={{ width: 230 }}>{o}</span>
                      <span className="score-bar"><i style={{ width: `${(v.option_scores[o] || 0) * 10}%`, background: o === v.recommended ? BAND[v.label] : "var(--border)" }} /></span>
                      <span className="small muted mono">{v.math[o]}</span>
                    </div>
                  ))}
                </div>
                {v.decision_id && <div className="small muted" style={{ marginTop: 8 }}>Decision {v.decision_id} recorded: confirm it with <code>kbos decide confirm {v.decision_id}</code>; KBOS asks how it turned out in 30 days.</div>}
              </div>
            )}

            {Object.keys(rounds).length > 0 && (
              <div className="card">
                <div className="row" style={{ marginBottom: 10 }}>
                  {Object.keys(rounds).sort().map((r) => (
                    <button key={r} className={`chip ${shown === r ? "chip-on" : ""}`} onClick={() => setRound(r)}>Round {r}</button>
                  ))}
                  <span className="spacer" />
                  {v?.cruxes?.length > 0 && <span className="small muted">{v.cruxes.length} crux(es)</span>}
                </div>
                <div className="seat-grid">
                  {Object.values(rounds[shown] || {}).map((cd) => (
                    <div key={cd.seat} className={`seat-card ${cd.broken ? "failed" : ""}`}>
                      <div className="row" style={{ gap: 6 }}>
                        <b>{cd.name || seatName[cd.seat]}</b>{cd.kind === "lens" && <span className="badge" title="a simulation built from public work">simulation</span>}
                        <span className="spacer" />
                        {v?.weights?.[cd.seat] && <span className="badge">w{v.weights[cd.seat]}</span>}
                      </div>
                      <div className="row small" style={{ gap: 6 }}>
                        <span className="badge badge-accent">{cd.stance}</span>
                        <span className={`badge ${cd.ruin_risk === "likely" ? "badge-bad" : cd.ruin_risk === "possible" ? "badge-warn" : ""}`}><ShieldAlert size={11} /> ruin {cd.ruin_risk}</span>
                        <span className="badge">{cd.door === "one-way" ? <DoorClosed size={11} /> : <DoorOpen size={11} />} {cd.door}</span>
                        <span className="badge">pillar {cd.pillar_score}/10</span>
                      </div>
                      <div style={{ fontSize: 13.5 }}>{cd.call}</div>
                      <ul className="small" style={{ margin: 0, paddingLeft: 18 }}>
                        {cd.why.map((w, i) => <li key={i}>{w.point}{w.cite && w.cite !== "reasoning" ? ` [${w.cite}]` : ""}{w.quote ? <em> “{w.quote}”</em> : null}{w.note ? <span className="muted"> ({w.note})</span> : null}</li>)}
                      </ul>
                      {cd.risk && <div className="small"><b>Risk:</b> {cd.risk}</div>}
                      {cd.change_mind && <div className="small muted"><b>Would change my mind:</b> {cd.change_mind}</div>}
                      <div className="row small mono muted" style={{ gap: 8 }}>
                        {Object.entries(cd.option_scores).map(([o, s], i) => <span key={o} title={o}>{String.fromCharCode(65 + i)} {s}</span>)}
                      </div>
                    </div>
                  ))}
                </div>
                {v?.cruxes?.length > 0 && (
                  <div className="col small" style={{ gap: 4, marginTop: 12 }}>
                    <b>Cruxes</b>{v.cruxes.map((x: any, i: number) => <div key={i}>· {x.crux}</div>)}
                  </div>
                )}
              </div>
            )}

            {detail.markdown && <div className="card"><Markdown text={detail.markdown} /></div>}
          </div>
        )}
      </div>
    </div>
  );
}
