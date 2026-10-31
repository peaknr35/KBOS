import { useEffect, useState } from "react";
import { Brain, Check, GitBranch, Loader2, Moon, Pencil, Pin, PinOff, Plus, ShieldCheck, Trash2, X } from "lucide-react";
import { Claims, Insights, Releases, TRUST_BADGE } from "./MemoryLayers";
import { useBrainStats } from "../brain/feed";
import { api } from "../lib/api";
import { ago } from "../lib/format";
import type { Memory as Mem } from "../lib/types";
import { Empty, Modal, toast } from "../components/ui";

const KINDS = ["preference", "fact", "decision", "commitment", "thread", "note", "handoff"];
const TABS = [
  { key: "active", label: "Active" },
  { key: "review", label: "Needs review" },
  { key: "claims", label: "Claims" },
  { key: "releases", label: "Releases" },
  { key: "insights", label: "Insights" },
  { key: "superseded", label: "History" },
];
const LAYERS = new Set(["claims", "releases", "insights"]);

export function Memory() {
  const [tab, setTab] = useState("active");
  const [items, setItems] = useState<Mem[]>([]);
  const [review, setReview] = useState<Mem[]>([]);
  const [text, setText] = useState("");
  const [kind, setKind] = useState("preference");
  const [editing, setEditing] = useState<{ id: string; text: string } | null>(null);
  const [detail, setDetail] = useState<Mem | null>(null);
  const [q, setQ] = useState("");
  const [recall, setRecall] = useState<{ text: string; tokens: number } | null>(null);

  const [sleeping, setSleeping] = useState(false);
  const stats = useBrainStats((s) => s.stats);
  const load = async () => {
    const [p, c] = await Promise.all([api<Mem[]>("/api/memory?status=proposed"), api<Mem[]>("/api/memory?status=conflict")]);
    setReview([...c, ...p]);
    if (!LAYERS.has(tab)) setItems(tab === "review" ? [...c, ...p] : await api<Mem[]>(`/api/memory?status=${tab}`));
  };
  const sleepNow = async () => {
    setSleeping(true);
    try {
      const r = await api<any>("/api/brain/sleep", { method: "POST" });
      toast(`Slept: replayed ${r.replayed} · +${r.new_synapses} synapses · +${r.new_insights} insights · ${r.auto_tagged} tagged`, "ok");
      load();
    } catch (e: any) { toast(e.message, "bad"); } finally { setSleeping(false); }
  };
  useEffect(() => { load().catch((e) => toast(e.message, "bad")); }, [tab]); // eslint-disable-line

  const act = (p: Promise<any>, msg?: string) => p.then(() => { if (msg) toast(msg, "ok"); load(); }).catch((e) => toast(e.message, "bad"));

  const add = async () => {
    const d = await api("/api/memory", { body: { text, kind } });
    toast(d.action === "accept" ? "Remembered" : `${d.action}: ${d.reason}`, d.action === "accept" ? "ok" : "info");
    setText("");
    load();
  };

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Memory</h1>
          <p>What KBOS keeps about you — only what its policy judges worth keeping, always with a source. Correct or forget anything.</p>
          {stats && (
            <p className="small muted" style={{ marginTop: 4 }}>
              {stats.synapses ?? 0} synapses · {stats.insights_new ?? 0} new insights · {stats.claims_approved ?? 0} approved claims
              {stats.claims_review ? ` · ${stats.claims_review} to review` : ""}{stats.release ? ` · release v${stats.release}` : ""}
              {stats.last_sleep ? ` · last sleep ${ago(stats.last_sleep.at)}` : " · hasn't slept yet"}
            </p>
          )}
        </div>
        <button className="btn btn-sm" disabled={sleeping} onClick={sleepNow} title="Replay memories: wire synapses, auto-tag, write insights, rebuild claims. Never edits a memory.">
          {sleeping ? <Loader2 size={14} className="spin" /> : <Moon size={14} />} Sleep now
        </button>
      </div>

      <div className="grid grid-2" style={{ marginBottom: 16 }}>
        <div className="card">
          <h3><Plus size={15} /> Remember something</h3>
          <div className="col">
            <textarea className="textarea" style={{ minHeight: 70 }} placeholder="e.g. Prefer short reports with primary sources" value={text} onChange={(e) => setText(e.target.value)} />
            <div className="row">
              <select className="select" style={{ width: 160 }} value={kind} onChange={(e) => setKind(e.target.value)}>{KINDS.map((k) => <option key={k}>{k}</option>)}</select>
              <span className="spacer" />
              <button className="btn btn-primary btn-sm" disabled={!text.trim()} onClick={add}><Brain size={14} /> Remember</button>
            </div>
          </div>
        </div>
        <div className="card">
          <h3><Brain size={15} /> What would the model see?</h3>
          <div className="row" style={{ flexWrap: "nowrap" }}>
            <input className="input" placeholder="a request, e.g. write my weekly update" value={q} onChange={(e) => setQ(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && q && api(`/api/memory/recall?q=${encodeURIComponent(q)}`).then(setRecall)} />
            <button className="btn" disabled={!q} onClick={() => api(`/api/memory/recall?q=${encodeURIComponent(q)}`).then(setRecall)}>Recall</button>
          </div>
          {recall && <pre className="source-pop" style={{ marginTop: 10 }}>{recall.text || "(nothing relevant)"}{"\n\n"}≈ {recall.tokens} tokens</pre>}
        </div>
      </div>

      <div className="row" style={{ marginBottom: 12 }}>
        <div className="tabs">
          {TABS.map((t) => (
            <button key={t.key} className={`tab ${tab === t.key ? "active" : ""}`} onClick={() => setTab(t.key)}>
              {t.label}{t.key === "review" && review.length > 0 ? ` (${review.length})` : ""}
              {t.key === "claims" && stats?.claims_review ? ` (${stats.claims_review})` : ""}{t.key === "insights" && stats?.insights_new ? ` (${stats.insights_new})` : ""}
            </button>
          ))}
        </div>
      </div>

      {tab === "claims" && <Claims onChange={load} />}
      {tab === "releases" && <Releases />}
      {tab === "insights" && <Insights onChange={load} />}
      {!LAYERS.has(tab) && <div className="card">
        {items.length === 0 ? (
          <Empty icon={<Brain size={30} />} title={tab === "review" ? "Nothing to review" : "No memories here yet"}>
            Tell KBOS things in chat ("I prefer…", "I decided…", "remember that…") or add one above.
          </Empty>
        ) : (
          <div className="list">
            {items.map((m) => (
              <div key={m.id} className="list-item">
                <span className={`badge ${m.status === "conflict" ? "badge-bad" : m.status === "proposed" ? "badge-warn" : "badge-accent"}`}>{m.kind}</span>
                <div style={{ flex: 1, minWidth: 0 }}>
                  {editing?.id === m.id ? (
                    <div className="row" style={{ flexWrap: "nowrap" }}>
                      <input className="input" autoFocus value={editing.text} onChange={(e) => setEditing({ id: m.id, text: e.target.value })} />
                      <button className="btn btn-sm btn-primary" onClick={() => act(api(`/api/memory/${m.id}/correct`, { body: { text: editing.text } }), "Corrected — old version kept in History").then(() => setEditing(null))} aria-label="Save the correction"><Check size={14} /></button>
                      <button className="btn btn-sm btn-ghost" onClick={() => setEditing(null)} aria-label="Cancel"><X size={14} /></button>
                    </div>
                  ) : (
                    <div>{m.content}</div>
                  )}
                  <div className="small muted">
                    {m.trust && <span className={`badge ${TRUST_BADGE[m.trust] || ""}`} style={{ fontSize: 11, marginRight: 4 }} title="Who wrote it: high = you, medium = KBOS/lessons, low = an AI worker or a document">{m.trust} trust</span>}
                    {m.status !== "active" && <b>{m.status} · </b>}{ago(m.created_at)} · confidence {m.confidence.toFixed(1)}
                    {m.tags && <> · <span className="mono">#{m.tags.split(",").join(" #")}</span></>}
                    {m.supersedes && <> · <GitBranch size={11} style={{ verticalAlign: -1 }} /> replaces an older memory</>}
                    {((m as any).helped > 0 || (m as any).hurt > 0) && (
                      <span title="How answers that used this memory turned out (your 👍 / 👎)"> · helped {(m as any).helped} · hurt {(m as any).hurt}</span>
                    )}
                  </div>
                  {(m as any).stale_reason && (m as any).hurt > (m as any).helped && (
                    <div className="small" style={{ color: "var(--warn)" }}>May be out of date: {(m as any).stale_reason}</div>
                  )}
                </div>
                <div className="row" style={{ gap: 2, flexWrap: "nowrap" }}>
                  {(m.status === "proposed" || m.status === "conflict") && <button className="btn btn-sm" onClick={() => act(api(`/api/memory/${m.id}/approve`, { method: "POST" }), "Approved")}><Check size={13} /> Keep</button>}
                  {m.trust && m.trust !== "high" && <button className="btn btn-sm btn-ghost" title="You vouch for this memory (its claims no longer wait for review)" onClick={() => act(api(`/api/memory-trust/${m.id}`, { body: { trust: "high" } }), "Trusted")}><ShieldCheck size={13} /> Trust it</button>}
                  {m.status === "active" && m.kind === "thread" && <button className="btn btn-sm btn-ghost" onClick={() => act(api(`/api/memory/${m.id}/close`, { method: "POST" }), "Thread closed")}>Done</button>}
                  {m.status === "active" && <button className="btn btn-ghost btn-icon btn-sm" title={m.pinned ? "Unpin" : "Pin (always recalled)"} onClick={() => act(api(`/api/memory/${m.id}/pin?pinned=${!m.pinned}`, { method: "POST" }))}>{m.pinned ? <PinOff size={14} /> : <Pin size={14} />}</button>}
                  {m.status === "active" && <button className="btn btn-ghost btn-icon btn-sm" title="Correct" onClick={() => setEditing({ id: m.id, text: m.content })}><Pencil size={14} /></button>}
                  <button className="btn btn-ghost btn-icon btn-sm" title="Sources & lineage" onClick={() => api<Mem>(`/api/memory/${m.id}`).then(setDetail)}><GitBranch size={14} /></button>
                  <button className="btn btn-ghost btn-icon btn-sm" title="Forget" onClick={() => act(api(`/api/memory/${m.id}`, { method: "DELETE" }), "Forgotten")}><Trash2 size={14} /></button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>}

      {detail && (
        <Modal title="Memory provenance" onClose={() => setDetail(null)}>
          <div className="modal-body col">
            <div><span className="badge badge-accent">{detail.kind}</span> {detail.content}</div>
            <div className="small muted">status {detail.status} · confidence {detail.confidence} · lineage: {(detail.lineage || []).join(" ← ")}</div>
            <h3 style={{ margin: "8px 0 0", fontSize: 14 }}>Sources ({detail.sources?.length || 0})</h3>
            {(detail.sources || []).map((s, i) => (
              <div key={i} className="note-box"><b>{s.source_type}</b> <span className="mono">{s.source_id}</span> · {ago(s.created_at)}<div>{s.excerpt}</div></div>
            ))}
            <div className="small muted">Repeating a fact adds a source here but never raises confidence — repetition isn't evidence.</div>
          </div>
        </Modal>
      )}
    </div>
  );
}
