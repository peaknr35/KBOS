import { useEffect, useState } from "react";
import { BookA, Check, Plus, Trash2 } from "lucide-react";
import { api } from "../lib/api";
import { toast } from "./ui";

type Example = { document_id?: string; title?: string; sentence?: string; why?: string };
type Term = { id: string; pref_label: string; type: string; scope: string; status: string; seen: number;
  alt_labels: string[]; examples: Example[] };
type Types = { version: number; types: Record<string, { label: string; layer: string }> };

/** Today's vocabulary review (M31): names KBOS met in your documents but couldn't place wait here with the document,
 *  the sentence and why it guessed that type. Tagging never waits: approving a term re-tags the documents it was seen in. */
export function VocabReview() {
  const [review, setReview] = useState<Term[]>([]);
  const [types, setTypes] = useState<Types | null>(null);
  const [pick, setPick] = useState<Record<string, string>>({});
  const [name, setName] = useState("");
  const [type, setType] = useState("concept");
  const [alts, setAlts] = useState("");
  const [scope, setScope] = useState("global");
  const load = () => api<Term[]>("/api/vocab/review").then(setReview).catch(() => {});   // quiet on purpose: an extra panel; the screen it sits in reports a server that can't be reached
  useEffect(() => { load(); api<Types>("/api/vocab/types").then(setTypes).catch(() => {}); }, []);   // quiet on purpose: an extra panel; the screen it sits in reports a server that can't be reached
  const set = (t: Term, status: string) =>
    api<{ tagged: number }>(`/api/vocab/terms/${t.id}`, { method: "PATCH", body: { status, type: pick[t.id] || t.type } })
      .then((r) => { if (status === "active") toast(`${t.pref_label} approved: tagged ${r.tagged} document(s)`, "ok"); load(); })
      .catch((e) => toast(e.message, "bad"));
  const add = async () => {
    try {
      const r = await api<{ pref_label: string; tagged: number }>("/api/vocab/terms", {
        body: { pref_label: name, type, scope, alt_labels: alts.split(",").map((a) => a.trim()).filter(Boolean) } });
      toast(`${r.pref_label} added: tagged ${r.tagged} document(s)`, "ok");
      setName(""); setAlts(""); load();
    } catch (e: any) { toast(e.message, "bad"); }
  };
  const typeOptions = Object.entries(types?.types || { concept: { label: "Concept", layer: "other" } });
  return (
    <div className="card">
      <h3><BookA size={15} /> Your vocabulary</h3>
      {review.length > 0 ? (
        <div className="list">
          {review.map((t) => {
            const ex = t.examples[0] || {};
            return (
              <div key={t.id} className="list-item" style={{ alignItems: "flex-start" }}>
                <span className="badge badge-warn">proposed</span>
                <div style={{ flex: 1 }}>
                  <div><b>{t.pref_label}</b> <span className="small muted">· {t.scope} · seen in {t.seen} document(s)</span></div>
                  {ex.sentence && <div className="small muted">“{ex.sentence}” — {ex.title}</div>}
                  {ex.why && <div className="small muted">Why: {ex.why}</div>}
                </div>
                <select className="select" style={{ height: 28, width: 170 }} value={pick[t.id] || t.type}
                  onChange={(e) => setPick({ ...pick, [t.id]: e.target.value })}>
                  {typeOptions.map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
                </select>
                <button className="btn btn-sm btn-primary" title="Approve: documents that use it get tagged" onClick={() => set(t, "active")}>
                  <Check size={13} /> Approve</button>
                <button className="btn btn-sm btn-ghost" title="Not a term (kept so it isn't proposed again)" onClick={() => set(t, "retired")}>
                  <Trash2 size={13} /></button>
              </div>
            );
          })}
        </div>
      ) : <div className="small muted">No terms to review. In a scope with a glossary, names your documents keep using that no term covers are proposed here.</div>}
      <div className="row" style={{ marginTop: 10, flexWrap: "wrap", gap: 6 }}>
        <input className="input" style={{ height: 32, flex: "2 1 160px" }} placeholder="Official name, e.g. Order Fulfilment" value={name} onChange={(e) => setName(e.target.value)} />
        <input className="input" style={{ height: 32, flex: "2 1 160px" }} placeholder="Synonyms, comma separated" value={alts} onChange={(e) => setAlts(e.target.value)} />
        <select className="select" style={{ height: 32, flex: "1 1 140px" }} value={type} onChange={(e) => setType(e.target.value)}>
          {typeOptions.map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
        </select>
        <input className="input" style={{ height: 32, flex: "1 1 120px" }} placeholder="global or client:acme" value={scope} onChange={(e) => setScope(e.target.value)} />
        <button className="btn btn-sm" disabled={name.trim().length < 2} onClick={add}><Plus size={13} /> Term</button>
      </div>
    </div>
  );
}
