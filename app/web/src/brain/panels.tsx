import { useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
import { useSettings } from "../store/settings";
import { ms, tokens, usd } from "../lib/format";
import { useBrainUI } from "./bus";
import { useJobs, countsFrom, useBrainStats, useLedger, type LedgerEntry } from "./feed";
import { REGION, REGIONS, TOKEN_IN_COLOR, TOKEN_OUT_COLOR, UNITS, stageOf } from "./regions";
import { SensesPanel } from "./SensesPanel";
import { GlideBar, GlideNum } from "../components/Glide";
import { useMovable } from "../components/useMovable";

function Bar({ label, value, color, title }: { label: string; value: number; color: string; title: string }) {
  return (
    <div className="nbar" title={title}>
      <span>{label}</span>
      <div className="nbar-track"><GlideBar value={value} className="nbar-fill" style={{ background: color }} /></div>
    </div>
  );
}

/** Top-left HUD. Every number is read from the server; nothing is simulated. */
export function NeuralStats() {
  const s = useBrainStats((x) => x.stats);
  const alive = useBrainStats((x) => x.alive);
  const firing = useBrainUI((x) => x.firing);
  const config = useSettings((x) => x.config);
  const [open, setOpen] = useState(window.innerWidth > 760);
  const stage = stageOf(s?.passages || 0, s?.memories || 0, s?.runs || 0, (s?.synapses || 0) + 2 * (s?.insights || 0) + 3 * (s?.lessons || 0));
  const mods = s?.modulators;
  const vals = Object.values(firing).map((v) => v || 0);
  const busy = vals.length ? Math.max(...vals) : 0;
  const mv = useMovable("neural-stats");
  const wasteShare = s && s.tokens_in_24h ? Math.min(1, s.context_waste_24h / s.tokens_in_24h) : 0;
  return (
    <div className="glass neural-stats movable" {...mv}>
      <button className="panel-title as-btn" onClick={() => setOpen(!open)}>
        {(config?.brand?.organization || config?.brand?.name || "KBOS").toUpperCase()} NEURAL ACTIVITY
        <span className={`live ${alive ? "" : "off"}`} title={alive ? "Server answered the last health check" : "Server not answering"}><i />{alive ? "LIVE" : "OFFLINE"}</span>
        <span className="spacer" />{open ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
      </button>
      {open && (
        <>
          {config?.brand?.pitch && <div className="brand-pitch">{config.brand.pitch}</div>}
          {!!config?.brand?.standouts?.length && (
            <ul className="brand-standouts">{config.brand.standouts.map((x) => <li key={x}>{x}</li>)}</ul>
          )}
          <div className="stat-group">STORED</div>
          <div className="stat" title="Lit neurons in the brain = these items"><span>Neurons</span><b>{s ? <GlideNum value={s.passages + s.memories} /> : "—"}</b></div>
          <div className="stat"><span>Knowledge</span><b>{s ? <GlideNum value={s.passages} /> : "—"} <em>passages / {s?.documents ?? 0} docs</em></b></div>
          <div className="stat"><span>Memory</span><b>{s ? <GlideNum value={s.memories} /> : "—"} <em>/ {s?.memory_links ?? 0} source links</em></b></div>
          <div className="stat" title="Learned while sleeping: synapses between memories, insights, approved claims (release)">
            <span>Learned</span><b>{s?.synapses ?? 0} <em>synapses · {s?.insights ?? 0} insights{s?.insights_new ? ` (${s.insights_new} new)` : ""} · {s?.claims_approved ?? 0} claims{s?.release ? ` v${s.release}` : ""}</em></b>
          </div>
          <div className={`stage-badge s-${stage.label}`} title="Grows with passages + memories×5 + runs×10">{stage.label}</div>

          <div className="stat-group">METABOLISM · 24H</div>
          <div className="stat" title="Model calls and tokens: context fed in vs tokens generated"><span>Model calls</span><b><GlideNum value={s?.model_calls_24h ?? 0} /></b></div>
          <div className="stat"><span>Tokens</span><b><em style={{ color: TOKEN_IN_COLOR }}><GlideNum value={s?.tokens_in_24h ?? 0} format={tokens} /> in</em> · <em style={{ color: TOKEN_OUT_COLOR }}><GlideNum value={s?.tokens_out_24h ?? 0} format={tokens} /> out</em></b></div>
          <div className="stat"><span>Cost</span><b>{usd(s?.cost_24h ?? 0)}</b></div>
          {(s?.cached_24h || 0) > 0 && (
            <div className="stat" title="Prompt tokens your providers reused from their cache instead of reading again (M50)">
              <span>From cache</span><b>{tokens(s!.cached_24h!)} <em>{s?.saved_24h ? `saved ${usd(s.saved_24h)}` : ""}</em></b></div>
          )}
          <div className="stat" title="Evidence tokens sent to a model but never cited in its answer"><span>Wasted context</span><b className={wasteShare > 0.5 ? "warn-val" : ""}>{tokens(s?.context_waste_24h ?? 0)} <em>{s?.tokens_in_24h ? `${Math.round(wasteShare * 100)}% of input` : ""}</em></b></div>

          <div className="stat-group">NOW</div>
          <JobsNow />
          <div className="stat"><span>Workers</span><b className={s?.tasks_running ? "live-val" : ""}>{s?.tasks_running ?? 0} working <em>/ {s?.runs_waiting ?? 0} need you</em></b></div>
          <div className="stat"><span>Mode</span><b>{config ? `${config.mode} · ${config.privacy} · ${config.default_provider}` : "—"}</b></div>
          {mods && (
            <>
              <div className="stat-group" title="Computed from what is actually happening — never animated for show">HOW IT'S RUNNING</div>
              <Bar label="WINS" value={mods.da.level} color="#facc15" title={`Recent wins vs setbacks: ${mods.da.why}`} />
              <Bar label="FOCUS" value={mods.ach.level} color="#60a5fa" title={`How focused the work is: ${mods.ach.why}`} />
              <Bar label="LOAD" value={mods.ne.level} color="#f87171" title={`How much is going on: ${mods.ne.why}`} />
              <Bar label="CALM" value={mods.sht.level} color="#34d399" title={`How settled things are: ${mods.sht.why}`} />
            </>
          )}
          <Bar label="BUSY" value={busy} color="#22d3ee" title="Highest region firing right now (0 when idle — no fake activity)" />
          <Bar label="CITED" value={1 - wasteShare} color="#34d399" title="Share of input tokens that were not wasted evidence (24h)" />
          <Bar label="EVAL" value={s?.eval_pass_rate ?? 0} color="#f87171" title={s?.eval_pass_rate == null ? "No eval run yet" : "Latest eval pass rate"} />
        </>
      )}
    </div>
  );
}

function LedgerRow({ e }: { e: LedgerEntry }) {
  const total = Math.max(1, e.tokensIn + e.tokensOut);
  const parts = Object.entries(e.parts).filter(([, v]) => v > 0);
  const partsTotal = Math.max(1, parts.reduce((a, [, v]) => a + v, 0));
  const color = REGION[e.region].color;
  return (
    <div className="ledger-row">
      <div className="row" style={{ gap: 6 }}>
        <span className="dot" style={{ background: color }} />
        <b>{e.who}</b><small className="ellipsis">{e.model}</small><span className="spacer" />
        <small>{ms(e.latencyMs)} · {usd(e.cost)}</small>
      </div>
      <div className="ledger-bar" title={`${e.tokensIn} tokens in (context) · ${e.tokensOut} tokens out (generated)`}>
        <i style={{ width: `${(e.tokensIn / total) * 100}%`, background: TOKEN_IN_COLOR }} />
        <i style={{ width: `${(e.tokensOut / total) * 100}%`, background: TOKEN_OUT_COLOR }} />
      </div>
      <div className="ledger-meta">
        <span>{e.tokensIn.toLocaleString()} in · {e.tokensOut.toLocaleString()} out
          {(e.cached || 0) > 0 && <em title="Prompt tokens the provider reused from its cache"> · {e.cached!.toLocaleString()} cached{e.saved ? ` (saved ${usd(e.saved)})` : ""}</em>}</span>
        {e.evidenceSent != null && (
          <span className={e.wasted && e.wasted > (e.tokensIn || 1) * 0.3 ? "warn-val" : ""}>
            cited {e.evidenceCited}/{e.evidenceSent} sources{e.wasted ? ` · ${e.wasted.toLocaleString()} tok wasted` : ""}
          </span>
        )}
      </div>
      {parts.length > 0 && (
        <div className="ledger-parts" title="Where the prompt's tokens went (estimated)">
          {parts.map(([k, v]) => <span key={k} style={{ flex: v / partsTotal }}><em>{k}</em> {tokens(v)}</span>)}
        </div>
      )}
    </div>
  );
}

/** Right: regions with real counts + live firing · thought stream · context ledger. */
export function RegionsPanel() {
  const firing = useBrainUI((x) => x.firing);
  const { selected, select } = useBrainUI();
  const feed = useBrainUI((x) => x.feed);
  const ledger = useLedger((x) => x.entries);
  const stats = useBrainStats((x) => x.stats);
  const counts = stats ? countsFrom(stats) : null;
  const [tab, setTab] = useState<"regions" | "stream" | "context" | "senses">("regions");
  const mv = useMovable("regions-panel");
  return (
    <div className="glass regions-panel movable" {...mv}>
      <div className="row" style={{ gap: 4, marginBottom: 8, flexWrap: "nowrap" }}>
        <button className={`panel-tab ${tab === "regions" ? "on" : ""}`} onClick={() => setTab("regions")}>REGIONS</button>
        <button className={`panel-tab ${tab === "stream" ? "on" : ""}`} onClick={() => setTab("stream")}>THOUGHTS</button>
        <button className={`panel-tab ${tab === "context" ? "on" : ""}`} onClick={() => setTab("context")}>CONTEXT</button>
        <button className={`panel-tab ${tab === "senses" ? "on" : ""}`} onClick={() => setTab("senses")}>SENSES</button>
      </div>
      {tab === "senses" && <SensesPanel />}
      {tab === "regions" && (
        <div className="region-list">
          {REGIONS.map((r) => {
            const L = firing[r.id] || 0;
            const c = counts?.[r.id] ?? 0;
            return (
              <button key={r.id} className={`region-row ${selected === r.id ? "sel" : ""}`} onClick={() => select(selected === r.id ? null : r.id)} title={r.does}>
                <span className="dot" style={{ background: r.color, opacity: c ? 1 : 0.35, boxShadow: L > 0.25 ? `0 0 10px ${r.color}` : "none" }} />
                <span className="region-names"><b>{r.role}</b><small>{c.toLocaleString()} {UNITS[r.id]}</small></span>
                <span className="region-meter"><GlideBar value={L} style={{ background: r.color }} /></span>
                <span className="region-pct">{(L * 100).toFixed(0)}%</span>
              </button>
            );
          })}
          <div className="panel-note">Lit neurons = real items · dim points = anatomy · % = firing now</div>
        </div>
      )}
      {tab === "stream" && (
        <div className="thought-stream">
          {feed.length === 0 && <div className="muted small">Quiet — nothing is happening, so nothing moves. Ask something or start a run.</div>}
          {feed.map((f) => (
            <div key={f.id} className={`thought ${f.tone || ""}`}>
              <span className="dot" style={{ background: REGION[f.region].color }} />
              <div><small>{REGION[f.region].role} · {new Date(f.at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })}</small>{f.text}</div>
            </div>
          ))}
        </div>
      )}
      {tab === "context" && (
        <div className="thought-stream">
          <div className="panel-note" style={{ marginTop: 0 }}>
            Every model call: <b style={{ color: TOKEN_IN_COLOR }}>context in</b> vs <b style={{ color: TOKEN_OUT_COLOR }}>generated out</b>, what the prompt was made of, and evidence sent but never cited (wasted).
          </div>
          {ledger.length === 0 && <div className="muted small">No model calls yet in this session.</div>}
          {ledger.map((e) => <LedgerRow key={e.id} e={e} />)}
        </div>
      )}
    </div>
  );
}


function fmtSecs(s: number | null | undefined) {
  if (s == null) return "";
  return s >= 3600 ? `${Math.floor(s / 3600)}h ${Math.round((s % 3600) / 60)}m` : s >= 60 ? `${Math.round(s / 60)}m` : `${s}s`;
}

/** Background jobs (imports, sync, labelling, wiki builds): what runs, how far, current item, ETA. Recent finished ones below. */
function JobsNow() {
  const jobs = Object.values(useJobs((s) => s.jobs));
  const running = jobs.filter((j) => ["started", "progress", "waiting"].includes(j.status));
  const recent = jobs.filter((j) => !running.includes(j)).sort((a, b) => (b.updated_at || "").localeCompare(a.updated_at || "")).slice(0, 3);
  return (
    <div className="jobs-now">
      <div className="stat"><span>Jobs</span><b className={running.length ? "live-val" : ""}>{running.length} running {recent.length > 0 && <em>/ {recent.length} recent</em>}</b></div>
      {running.map((j) => (
        <div key={j.job_id} className={`job ${j.status}`} title={j.current}>
          <div className="job-top"><b>{j.name}</b><span>{j.status === "waiting" ? "waiting" : j.total ? `${Math.round((j.done / j.total) * 100)}%` : `${j.done} ${j.unit}`}</span></div>
          <div className="job-bar"><GlideBar value={j.total ? j.done / j.total : 0.08} /></div>
          <div className="job-sub">
            {j.total ? `${j.done.toLocaleString()} / ${j.total.toLocaleString()} ${j.unit}` : ""}{j.eta_s ? ` · ~${fmtSecs(j.eta_s)} left` : ""}
          </div>
          {j.current && <div className="job-cur">{j.current}</div>}
        </div>
      ))}
      {recent.map((j) => (
        <div key={j.job_id} className={`job-line ${j.status}`} title={j.detail || j.current}>
          <span>{j.status === "done" ? "✓" : j.status === "failed" ? "✕" : "■"}</span> {j.name} <em>{j.status} · {fmtSecs(j.elapsed_s)}</em>
        </div>
      ))}
    </div>
  );
}
