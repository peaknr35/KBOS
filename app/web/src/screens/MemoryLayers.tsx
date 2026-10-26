import { useEffect, useState } from "react";
import { Check, GitCommitVertical, Lightbulb, RotateCcw, ShieldCheck, X } from "lucide-react";
import { api } from "../lib/api";
import { ago } from "../lib/format";
import { Empty, toast } from "../components/ui";

// The learned layers on top of raw memories (backend: memory/claims.py, neuro/sleep.py). Never edits a memory.

interface Claim {
  id: string; statement: string; status: string; reason: string; revision: number; min_trust: string; updated_at: string;
  sources: { id: string; kind: string; content: string; trust: string }[];
}
interface Release { version: number; claims: number; note: string; active: boolean; created_at: string }
interface Insight { id: number; kind: string; title: string; body: string; status: string; created_at: string }

const CLAIM_BADGE: Record<string, string> = { approved: "badge-ok", needs_review: "badge-warn", contradicted: "badge-bad", rejected: "", superseded: "" };
export const TRUST_BADGE: Record<string, string> = { high: "badge-ok", medium: "badge-accent", low: "badge-warn" };

export function Claims({ onChange }: { onChange?: () => void }) {
  const [list, setList] = useState<Claim[] | null>(null);
  const [show, setShow] = useState("live");
  const load = () => api<Claim[]>("/api/claims").then(setList).catch((e) => toast(e.message, "bad"));
  useEffect(() => { load(); }, []);
  const set = (id: string, status: string) =>
    api(`/api/claims/${id}`, { body: { status } }).then(() => { toast(`Claim ${status.replace("_", " ")} — release updated`, "ok"); load(); onChange?.(); })
      .catch((e) => toast(e.message, "bad"));
  const shown = (list || []).filter((c) => show === "all" || !["superseded", "rejected"].includes(c.status));
  return (
    <div className="card">
      <div className="row" style={{ marginBottom: 8 }}>
        <span className="muted small" style={{ flex: 1 }}>A claim is something at least two <b>independent</b> memories agree on. Approved claims
          go into the active release, which answers and research runs use. Claims built on an AI worker's or a document's word wait for you.</span>
        <select className="select" style={{ width: 150 }} value={show} onChange={(e) => setShow(e.target.value)}>
          <option value="live">Current</option><option value="all">Incl. superseded</option>
        </select>
        <button className="btn btn-sm" onClick={() => api("/api/claims/build", { method: "POST" }).then((r) => {
          toast(`${r.claims_created} new · ${r.claims_revised} revised · ${r.contradictions} conflict(s) · release v${r.release}`, "ok"); load(); onChange?.();
        }).catch((e) => toast(e.message, "bad"))}><ShieldCheck size={14} /> Build claims</button>
      </div>
      {!list ? null : shown.length === 0 ? (
        <Empty icon={<ShieldCheck size={28} />} title="No claims yet">They form when two or more memories agree — sleep builds them, or press Build claims.</Empty>
      ) : (
        <div className="list">
          {shown.map((c) => (
            <div key={c.id} className="list-item" style={{ alignItems: "flex-start" }}>
              <span className={`badge ${CLAIM_BADGE[c.status] || ""}`}>{c.status.replace("_", " ")}</span>
              <div style={{ flex: 1, minWidth: 0 }}>
                <div>{c.statement}</div>
                <div className="small muted">r{c.revision} · {c.sources.length} sources · lowest trust {c.min_trust} · {c.reason} · {ago(c.updated_at)}</div>
                <ul className="small" style={{ margin: "4px 0 0", paddingLeft: 16 }}>
                  {c.sources.map((s) => <li key={s.id}><span className={`badge ${TRUST_BADGE[s.trust] || ""}`} style={{ fontSize: 9.5 }}>{s.trust}</span> {s.content}</li>)}
                </ul>
              </div>
              {c.status !== "superseded" && (
                <div className="row" style={{ gap: 2, flexWrap: "nowrap" }}>
                  {c.status !== "approved" && <button className="btn btn-sm" onClick={() => set(c.id, "approved")}><Check size={13} /> Approve</button>}
                  {c.status !== "rejected" && <button className="btn btn-sm btn-ghost" onClick={() => set(c.id, "rejected")}><X size={13} /> Reject</button>}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function Releases() {
  const [data, setData] = useState<{ active: any; versions: Release[] } | null>(null);
  const load = () => api("/api/releases").then(setData).catch((e) => toast(e.message, "bad"));
  useEffect(() => { load(); }, []);
  const act = (p: Promise<any>, msg: string) => p.then(() => { toast(msg, "ok"); load(); }).catch((e) => toast(e.message, "bad"));
  return (
    <div className="card">
      <div className="row" style={{ marginBottom: 8 }}>
        <span className="muted small" style={{ flex: 1 }}>Each release is an immutable snapshot of the approved claims. The active one is what KBOS reasons from.
          Roll back if a change made things worse — nothing is lost.</span>
        <button className="btn btn-sm" onClick={() => act(api("/api/releases/publish", { method: "POST" }), "Published (no-op if nothing changed)")}><GitCommitVertical size={14} /> Publish</button>
        <button className="btn btn-sm btn-ghost" disabled={!data?.versions?.length || data.versions.length < 2}
          onClick={() => act(api("/api/releases/rollback", { method: "POST" }), "Rolled back to the previous release")}><RotateCcw size={14} /> Roll back</button>
      </div>
      {!data ? null : data.versions.length === 0 ? <Empty icon={<GitCommitVertical size={28} />} title="No releases yet">The first one is published when a claim is approved.</Empty> : (
        <table className="table">
          <thead><tr><th>Version</th><th>Claims</th><th>Note</th><th>Published</th><th></th></tr></thead>
          <tbody>
            {data.versions.map((r) => (
              <tr key={r.version}>
                <td><b>v{r.version}</b> {r.active && <span className="badge badge-ok">active</span>}</td>
                <td>{r.claims}</td><td className="muted small">{r.note}</td><td className="small">{ago(r.created_at)}</td>
                <td>{!r.active && <button className="btn btn-sm btn-ghost" onClick={() => act(api(`/api/releases/${r.version}/activate`, { method: "POST" }), `v${r.version} is active`)}>Activate</button>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {data && data.active?.manifest?.length > 0 && (
        <div style={{ marginTop: 10 }}>
          <div className="small muted" style={{ marginBottom: 4 }}>In v{data.active.version}:</div>
          <ul className="small" style={{ margin: 0, paddingLeft: 16 }}>{data.active.manifest.map((c: any) => <li key={c.id}>{c.statement}</li>)}</ul>
        </div>
      )}
    </div>
  );
}

export function Insights({ onChange }: { onChange?: () => void }) {
  const [list, setList] = useState<Insight[] | null>(null);
  const load = () => api<Insight[]>("/api/insights").then(setList).catch((e) => toast(e.message, "bad"));
  useEffect(() => { load(); }, []);
  const set = (id: number, status: string) => api(`/api/insights/${id}`, { body: { status } }).then(() => { load(); onChange?.(); });
  return (
    <div className="card">
      <div className="muted small" style={{ marginBottom: 8 }}>Written while KBOS sleeps: links between memories, recurring themes, possible duplicates,
        threads left open too long, conflicts, and (with a model) a few cited patterns. Suggestions only — nothing was changed.</div>
      {!list ? null : list.length === 0 ? <Empty icon={<Lightbulb size={28} />} title="No insights yet">Press Sleep now, or let KBOS sleep when you're idle.</Empty> : (
        <div className="list">
          {list.map((i) => (
            <div key={i.id} className="list-item" style={{ alignItems: "flex-start", opacity: i.status === "seen" ? 0.65 : 1 }}>
              <span className={`badge ${i.kind === "conflict" ? "badge-bad" : i.kind === "stale" || i.kind === "duplicate" ? "badge-warn" : "badge-accent"}`}>{i.kind}</span>
              <div style={{ flex: 1, minWidth: 0 }}>
                <b>{i.title}</b> {i.status === "new" && <span className="badge badge-ok" style={{ fontSize: 9.5 }}>new</span>}
                <div className="small muted">{i.body}</div>
              </div>
              <div className="row" style={{ gap: 2, flexWrap: "nowrap" }}>
                {i.status === "new" && <button className="btn btn-sm btn-ghost" onClick={() => set(i.id, "seen")}>Seen</button>}
                <button className="btn btn-ghost btn-icon btn-sm" title="Dismiss" onClick={() => set(i.id, "dismissed")}><X size={14} /></button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
