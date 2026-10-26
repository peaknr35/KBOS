import { useEffect, useState } from "react";
import { Bot, Plus, Save, Scale, Trash2 } from "lucide-react";
import { api } from "../lib/api";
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

const BLANK: Persona = { name: "", role: "researcher", description: "", provider: "default", model: "default", retrieval_profile: "answer", allowed_tools: ["kb_search", "web_search", "fetch_url"], max_steps: 6, instructions: "", builtin: false };

export function Agents() {
  const [list, setList] = useState<Persona[]>([]);
  const [tools, setTools] = useState<{ name: string; description: string; requires_approval: boolean; available: boolean }[]>([]);
  const [edit, setEdit] = useState<Persona | null>(null);
  const { config } = useSettings();
  const [judge, setJudge] = useState<any>(null);
  const load = () => api<Persona[]>("/api/personas").then(setList);
  useEffect(() => { load(); api("/api/tools").then(setTools); api("/api/judge").then(setJudge).catch(() => {}); }, []);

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
              <label className="field">Role<select className="select" value={edit.role} disabled={edit.builtin} onChange={(e) => setEdit({ ...edit, role: e.target.value })}>{["researcher", "writer", "verifier", "director"].map((r) => <option key={r}>{r}</option>)}</select></label>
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
    </div>
  );
}
