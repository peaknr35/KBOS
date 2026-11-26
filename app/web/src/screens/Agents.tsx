import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Bot, CalendarClock, Play, Plus, Save, Scale, Sparkles, Star, Trash2, Users } from "lucide-react";
import { api } from "../lib/api";
import { useResearch } from "../store/research";
import type { Persona } from "../lib/types";
import { useSettings } from "../store/settings";
import { toast } from "../components/ui";

const FEATURE_TEXT: Record<string, string> = {
  memory_gate: "What's worth remembering, as what, and whether it contradicts an old memory",
  evidence_filter: "Drops irrelevant and prompt-injection passages before the LLM pays for them",
  citation_check: "Verifier: does each cited passage actually support its claim?",
  intent_routing: "Does a request need the web, or a full research run? Is the deliverable a presentation?",
};

/** The Jev judge subagent — a decision model, not a writer. Shown separately because it isn't an LLM persona. */
function JudgeCard({ j }: { j: any }) {
  return (
    <div className="card judge-card" style={{ marginBottom: 16 }}>
      <div className="row">
        <span className="role-ico" style={{ background: "rgba(45,212,191,.15)", color: "#2dd4bf" }}><Scale size={15} /></span>
        <b>Judge · Jev</b><span className="badge">basal ganglia</span><span className="badge">{j.model}</span>
        <span className={`badge ${j.available ? "badge-ok" : "badge-warn"}`}>{j.available ? "active" : "off"}</span>
        <span className="spacer" /><span className="small muted">{j.calls} decisions made</span>
      </div>
      <p className="small" style={{ color: "var(--text-2)", margin: "10px 0" }}>
        TypeSafe's decision model. LLM agents think in text; the Judge answers narrow yes/no and choice questions with calibrated
        probabilities in milliseconds, and code acts on the thresholds. A failed call is never a "no" — KBOS falls back to its heuristics.
        {!j.available && <> <b style={{ color: "var(--warn)" }}>Off: {j.reason}.</b></>}
      </p>
      <div className="grid grid-2" style={{ gap: 8 }}>
        {Object.entries(j.features).map(([f, on]) => (
          <div key={f} className="note-box" style={{ opacity: on ? 1 : 0.55 }}>
            <b className="mono">{f}</b> {on ? "" : "(disabled)"}<div className="small">{FEATURE_TEXT[f]}</div>
          </div>
        ))}
      </div>
      <div className="small muted" style={{ marginTop: 10 }}>
        Questions & thresholds live in one file: <code>{j.questions_file}</code> · yes ≥ {j.thresholds.yes} · no ≤ {j.thresholds.no} ·
        remember ≥ {j.thresholds.remember} (review ≥ {j.thresholds.review}) · passage relevance ≥ {j.thresholds.passage_relevance_min} ·
        injection &gt; {j.thresholds.passage_injection_max} dropped · Toggle features in <code>[judge]</code> of factory/config/settings.toml.
      </div>
    </div>
  );
}

type Specialist = { slug: string; name: string; description: string; emoji: string; division: string; role: string; starred: boolean; source: string };

/** The specialist catalog (runtime/specialists.py): lenses any worker can take on. The director picks from the starred
 * ones plus the best matches for a goal; a crew line names one as `[role @slug]`. */
function SpecialistCatalog() {
  const [items, setItems] = useState<Specialist[]>([]);
  const [q, setQ] = useState("");
  const [onlyStarred, setOnlyStarred] = useState(true);
  const load = () => api<Specialist[]>("/api/specialists").then(setItems).catch((e) => toast(e.message, "bad"));
  useEffect(() => { load(); }, []);
  const toggle = (s: Specialist) => api(`/api/specialists/${s.slug}/star`, { method: "PUT", body: { starred: !s.starred } }).then(load);
  const shown = items.filter((s) => (!onlyStarred || s.starred || q) && (!q || `${s.name} ${s.description} ${s.division}`.toLowerCase().includes(q.toLowerCase())));
  const starred = items.filter((s) => s.starred).length;
  return (
    <div className="card" style={{ marginTop: 16 }}>
      <div className="row">
        <span className="role-ico"><Sparkles size={15} /></span>
        <b>Specialists</b><span className="badge">{items.length}</span><span className="badge badge-accent">{starred} starred</span>
        <span className="spacer" />
        <input className="input" style={{ width: 220, height: 32 }} placeholder="Search specialists…" value={q} onChange={(e) => setQ(e.target.value)} />
        <label className="check small"><input type="checkbox" checked={onlyStarred} onChange={(e) => setOnlyStarred(e.target.checked)} /> starred only</label>
      </div>
      <p className="small muted" style={{ margin: "8px 0 12px" }}>
        Expert lenses any worker can take on. The director picks from your starred ones plus the best matches for each goal.
        Add a whole library with <code>kbos agents import &lt;folder&gt;</code> (kept private in <code>data/specialists/</code>);
        name one yourself with <code>kbos dispatch --specialist &lt;slug&gt;</code> or a crew line <code>[coder @code-reviewer]</code>.
      </p>
      <div className="grid grid-2" style={{ gap: 8 }}>
        {shown.slice(0, 120).map((s) => (
          <div key={s.slug} className="note-box">
            <div className="row" style={{ gap: 6, flexWrap: "nowrap" }}>
              <span>{s.emoji}</span><b className="ellipsis">{s.name}</b>
              <span className="badge">{s.role}</span><span className="small muted ellipsis">{s.division}</span>
              <span className="spacer" />
              <button className="btn btn-sm btn-ghost" title={s.starred ? "Unstar" : "Star: the director sees it for every goal"} onClick={() => toggle(s)}>
                <Star size={14} fill={s.starred ? "currentColor" : "none"} />
              </button>
            </div>
            <div className="small muted">@{s.slug} · {s.description}</div>
          </div>
        ))}
      </div>
      {shown.length > 120 && <div className="small muted" style={{ marginTop: 8 }}>{shown.length - 120} more — search to narrow.</div>}
    </div>
  );
}

type Team = {
  key: string; name: string; description: string; source: string; budget_tokens?: number;
  vars: Record<string, { help: string; required: boolean }>;
  seats: { label: string; role: string; specialist: string; model: string; outputs: string[] }[];
  schedule?: { when: string; vars: Record<string, string>; last_run?: string; last_run_id?: string } | null;
};

/** Saved teams (runtime/teams.py): a crew of seats, each with a specialist, a model and the files it delivers. Launch one
 *  now or on a schedule. Shipped ones are in factory/config/teams/; yours in data/teams/. */
function TeamsSection() {
  const [teams, setTeams] = useState<Team[]>([]);
  const [open, setOpen] = useState<string>("");
  const [vars, setVars] = useState<Record<string, string>>({});
  const [when, setWhen] = useState("");
  const [busy, setBusy] = useState(false);
  const nav = useNavigate();
  const { select, watch } = useResearch();
  const [params] = useSearchParams();
  const load = () => api<Team[]>("/api/teams").then((t) => {
    setTeams(t);
    const want = t.find((x) => x.key === params.get("team"));     // ?team=<key> (from the Station view) opens that team
    if (want) { setOpen(want.key); setVars(want.schedule?.vars || {}); setWhen(want.schedule?.when || ""); }
  }).catch((e) => toast(e.message, "bad"));
  useEffect(() => { load(); }, []);
  const team = teams.find((t) => t.key === open);
  const pick = (t: Team) => {
    setOpen(open === t.key ? "" : t.key);
    setVars(t.schedule?.vars || {});
    setWhen(t.schedule?.when || "");
  };
  const run = async () => {
    if (!team) return;
    setBusy(true);
    try {
      const r = await api<any>(`/api/teams/${team.key}/run`, { body: { vars } });
      toast(`${team.name} started: ${team.seats.length} seats working`, "ok");
      select({ kind: "run", id: r.id });
      watch(r.id);
      nav("/research");
    } catch (e: any) { toast(e.message, "bad"); } finally { setBusy(false); }
  };
  const schedule = async (off = false) => {
    if (!team) return;
    try {
      await api(`/api/teams/${team.key}/schedule`, { method: "PUT", body: { when: off ? null : when, vars } });
      toast(off ? "Schedule removed" : `${team.name}: every ${when}`, "ok");
      load();
    } catch (e: any) { toast(e.message, "bad"); }
  };
  const missing = team ? Object.entries(team.vars).filter(([k, v]) => v.required && !(vars[k] || "").trim()).map(([k]) => k) : [];
  return (
    <div className="card" style={{ marginTop: 16 }}>
      <div className="row">
        <span className="role-ico"><Users size={15} /></span>
        <b>Teams</b><span className="badge">{teams.length}</span>
      </div>
      <p className="small muted" style={{ margin: "8px 0 12px" }}>
        A team is a saved crew: each seat has its own job, an optional specialist, a model (cheap to draft, strong to review) and the files
        it must deliver. Make your own with <code>kbos team new &lt;key&gt; --from seo-team</code> (kept in <code>data/teams/</code>).
      </p>
      <div className="grid grid-2" style={{ gap: 8 }}>
        {teams.map((t) => (
          <button key={t.key} className="note-box" style={{ textAlign: "left", cursor: "pointer", borderColor: open === t.key ? "var(--accent)" : undefined }} onClick={() => pick(t)}>
            <div className="row" style={{ gap: 6 }}>
              <b>{t.name}</b><span className="badge">{t.seats.length} seats</span>{t.source === "yours" && <span className="badge badge-accent">yours</span>}
              <span className="spacer" />
              {t.schedule && <span className="badge" title={`last ${t.schedule.last_run || "never"}`}><CalendarClock size={11} /> {t.schedule.when}</span>}
            </div>
            <div className="small muted">{t.description}</div>
          </button>
        ))}
      </div>
      {team && (
        <div className="col fade" style={{ gap: 10, marginTop: 12 }}>
          <div className="team-seats">
            {team.seats.map((s) => (
              <div key={s.label} className="seat-row small">
                <span className={`role-ico role-${s.role}`}><Bot size={13} /></span>
                <b>{s.label}</b><span className="muted">{s.role}{s.specialist ? ` @${s.specialist}` : ""}</span>
                <span className="badge">{s.model || "default"}</span>
                <span className="spacer" />
                <span className="muted mono ellipsis">{s.outputs.join(", ")}</span>
              </div>
            ))}
          </div>
          {Object.entries(team.vars).map(([k, v]) => (
            <label key={k} className="field">{k}{v.required ? "" : " (optional)"}
              <input className="input" value={vars[k] || ""} placeholder={v.help} onChange={(e) => setVars({ ...vars, [k]: e.target.value })} />
            </label>
          ))}
          <div className="row">
            <button className="btn btn-primary btn-sm" disabled={busy || missing.length > 0} onClick={run}><Play size={14} /> Run now</button>
            {missing.length > 0 && <span className="small muted">Fill in: {missing.join(", ")}</span>}
            <span className="spacer" />
            <input className="input" style={{ width: 150, height: 32 }} placeholder='e.g. "mon 08:00"' value={when} onChange={(e) => setWhen(e.target.value)} />
            <button className="btn btn-sm" disabled={!when.trim() || missing.length > 0} onClick={() => schedule()}><CalendarClock size={14} /> Schedule</button>
            {team.schedule && <button className="btn btn-sm btn-ghost" onClick={() => schedule(true)}>Remove schedule</button>}
          </div>
          <div className="small muted">Schedules: <code>daily 07:30</code>, <code>weekdays 09:00</code>, <code>mon 08:00</code>, <code>1st 09:00</code>. They run while KBOS is up, skip when the daily budget cap is reached, and never fire twice.</div>
        </div>
      )}
    </div>
  );
}

const BLANK: Persona = { name: "", role: "researcher", description: "", provider: "default", model: "default", retrieval_profile: "answer", allowed_tools: ["kb_search", "web_search", "fetch_url"], max_steps: 6, instructions: "", builtin: false };

export function Agents() {
  const [list, setList] = useState<Persona[]>([]);
  const [tools, setTools] = useState<{ name: string; description: string; requires_approval: boolean; available: boolean }[]>([]);
  const [edit, setEdit] = useState<Persona | null>(null);
  const { config } = useSettings();
  const [judge, setJudge] = useState<any>(null);
  const load = () => api<Persona[]>("/api/personas").then(setList);
  useEffect(() => { load(); api("/api/tools").then(setTools); api("/api/judge").then(setJudge).catch(() => {}); }, []);   // quiet on purpose: the judge card is optional

  const save = async () => {
    if (!edit) return;
    try {
      const { builtin: _b, ...body } = edit;
      await api("/api/personas", { body });
      toast(`Saved ${edit.name}`, "ok");
      setEdit(null);
      load();
    } catch (e: any) { toast(e.message, "bad"); }
  };

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Agents</h1>
          <p>Personas are configuration — instructions, model, tools and memory profile. Pick a custom researcher per run.</p>
        </div>
        <button className="btn btn-primary btn-sm" onClick={() => setEdit({ ...BLANK })}><Plus size={14} /> New agent</button>
      </div>
      {judge && <JudgeCard j={judge} />}
      <div className="grid grid-2">
        <div className="col">
          {list.map((p) => (
            <button key={p.name} className="card card-tight" style={{ textAlign: "left", cursor: "pointer", borderColor: edit?.name === p.name ? "var(--accent)" : undefined }} onClick={() => setEdit({ ...p })}>
              <div className="row"><span className={`role-ico role-${p.role}`}><Bot size={15} /></span><b>{p.name}</b><span className="badge">{p.role}</span>{p.builtin && <span className="badge">built-in</span>}<span className="spacer" /><span className="small muted">{p.provider === "default" ? "default model" : p.provider}</span></div>
              <div className="small muted" style={{ marginTop: 6 }}>{p.description || "—"}</div>
              <div className="row small" style={{ marginTop: 6, gap: 4 }}>{p.allowed_tools.map((t) => <span key={t} className="badge">{t}</span>)}</div>
            </button>
          ))}
        </div>
        {edit && (
          <div className="card col fade" style={{ alignSelf: "start", position: "sticky", top: 0 }}>
            <h3>{edit.builtin ? `Edit built-in: ${edit.name}` : edit.name ? `Edit ${edit.name}` : "New agent"}</h3>
            <div className="grid" style={{ gridTemplateColumns: "1fr 1fr" }}>
              <label className="field">Name<input className="input" value={edit.name} disabled={edit.builtin} onChange={(e) => setEdit({ ...edit, name: e.target.value })} placeholder="market-analyst" /></label>
              <label className="field">Role<select className="select" value={edit.role} disabled={edit.builtin} onChange={(e) => setEdit({ ...edit, role: e.target.value })}>{["researcher", "coder", "analyst", "writer", "verifier", "director"].map((r) => <option key={r}>{r}</option>)}</select></label>
              <label className="field">Provider<select className="select" value={edit.provider} onChange={(e) => setEdit({ ...edit, provider: e.target.value })}><option value="default">default</option>{config?.providers.map((p) => <option key={p.name}>{p.name}</option>)}</select></label>
              <label className="field">Memory profile<select className="select" value={edit.retrieval_profile} onChange={(e) => setEdit({ ...edit, retrieval_profile: e.target.value as any })}><option value="answer">answer — broad context</option><option value="act">act — task + preferences only</option></select></label>
              <label className="field">Max steps<input className="input" type="number" min={1} max={20} value={edit.max_steps} onChange={(e) => setEdit({ ...edit, max_steps: +e.target.value })} /></label>
              <label className="field">Description<input className="input" value={edit.description} onChange={(e) => setEdit({ ...edit, description: e.target.value })} /></label>
            </div>
            <div className="field"><span style={{ fontSize: 13, color: "var(--text-2)", fontWeight: 500 }}>Tools</span>
              <div className="row">{tools.map((t) => (
                <label key={t.name} className="check small" title={t.description + (t.requires_approval ? " (asks for your approval)" : "")}>
                  <input type="checkbox" checked={edit.allowed_tools.includes(t.name)} disabled={!t.available}
                    onChange={(e) => setEdit({ ...edit, allowed_tools: e.target.checked ? [...edit.allowed_tools, t.name] : edit.allowed_tools.filter((x) => x !== t.name) })} />
                  {t.name}{t.requires_approval ? " ✋" : ""}
                </label>
              ))}</div>
            </div>
            <label className="field">Instructions (persona)<textarea className="textarea" style={{ minHeight: 160 }} value={edit.instructions} onChange={(e) => setEdit({ ...edit, instructions: e.target.value })} placeholder="You are a market analyst. Prefer primary data (filings, official statistics)…" /></label>
            <div className="row">
              {!edit.builtin && list.some((p) => p.name === edit.name) && (
                <button className="btn btn-ghost btn-danger btn-sm" onClick={() => api(`/api/personas/${edit.name}`, { method: "DELETE" }).then(() => { setEdit(null); load(); })}><Trash2 size={14} /> Delete</button>
              )}
              <span className="spacer" />
              <button className="btn btn-sm" onClick={() => setEdit(null)}>Cancel</button>
              <button className="btn btn-primary btn-sm" disabled={!edit.name} onClick={save}><Save size={14} /> Save</button>
            </div>
          </div>
        )}
      </div>
      <TeamsSection />
      <SpecialistCatalog />
    </div>
  );
}
