import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Check, CheckCircle2, ExternalLink, Pencil, X } from "lucide-react";
import { api } from "../lib/api";
import { ago } from "../lib/format";
import { useChat, type ChatMessage } from "../store/chat";
import { Empty, Modal, toast } from "./ui";

/** Trust you can check (M60): the review inbox, "Still true?", and where a memory came from. */

type Source = { source_type: string; source_id: string; excerpt: string; created_at: string; label?: string; link?: Link | null };
type Link = { kind: string; conversation_id?: string; message_id?: string; memory_id?: string; card_id?: string; run_id?: string };
type Item = { id: string; kind: string; content: string; status: string; trust?: string; created_at: string; last_confirmed?: string;
  source?: Source | null; rival?: { id: string; content: string; created_at: string } | null; quarantined?: boolean };

/** Open the chat a memory came from, on the home screen. */
export function useOpenConversation() {
  const nav = useNavigate();
  return async (cid: string) => {
    try {
      const c = await api<any>(`/api/conversations/${cid}`);
      const msgs: ChatMessage[] = (c.messages || []).map((m: any) => ({ id: m.id, role: m.role, content: m.content, status: "done",
        citations: m.citations || [], answerId: m.role === "assistant" ? m.id : null }));
      useChat.getState().load(cid, msgs);
      nav("/");
    } catch (e: any) { toast(e.message, "bad"); }
  };
}

export function SourceLine({ s, onMemory }: { s: Source; onMemory?: (id: string) => void }) {
  const open = useOpenConversation();
  const link = s.link;
  return (
    <div className="note-box">
      <b>{s.label || s.source_type}</b> · {ago(s.created_at)}
      {link?.kind === "conversation" && link.conversation_id && (
        <button className="btn btn-sm btn-ghost" style={{ marginLeft: 6 }} onClick={() => open(link.conversation_id!)}>
          <ExternalLink size={12} /> Open the chat
        </button>
      )}
      {link?.kind === "memory" && link.memory_id && onMemory && (
        <button className="btn btn-sm btn-ghost" style={{ marginLeft: 6 }} onClick={() => onMemory(link.memory_id!)}>
          <ExternalLink size={12} /> See that memory
        </button>
      )}
      {s.excerpt && s.excerpt !== "-" && <div>{s.excerpt}</div>}
    </div>
  );
}

/** Where a memory came from and every decision about it since (GET /api/memory/<id>/why). */
export function WhyModal({ id, onClose }: { id: string; onClose: () => void }) {
  const [cur, setCur] = useState(id);
  const [w, setW] = useState<any>(null);
  useEffect(() => { api<any>(`/api/memory/${cur}/why`).then(setW).catch((e) => toast(e.message, "bad")); }, [cur]);
  const m = w?.memory;
  return (
    <Modal title="Where this memory came from" onClose={onClose}>
      <div className="modal-body col">
        {!m ? <div className="muted small">Loading…</div> : <>
          <div><span className="badge badge-accent">{m.kind}</span> {m.content}</div>
          <div className="small muted">
            {m.status} · trust {m.trust || "high"} · confidence {Number(m.confidence).toFixed(1)} · true {(m.valid_from || m.created_at).slice(0, 10)} → {(m.valid_until || "now").slice(0, 10)}
            {m.confirmed_at && <> · last confirmed {m.confirmed_at.slice(0, 10)}</>}
          </div>
          <h3 style={{ margin: "8px 0 0", fontSize: 14 }}>Sources</h3>
          {(m.sources || []).map((s: Source, i: number) => <SourceLine key={i} s={s} onMemory={setCur} />)}
          {(w.events || []).length > 0 && <>
            <h3 style={{ margin: "8px 0 0", fontSize: 14 }}>History</h3>
            <ol className="small" style={{ margin: 0, paddingLeft: 18 }}>
              {w.events.map((e: any, i: number) => (
                <li key={i}>{e.at.slice(0, 16).replace("T", " ")} · {e.event} by {e.actor}{e.note ? ` — ${e.note}` : ""}</li>
              ))}
            </ol>
          </>}
          {w.replaced_by && <div className="small">Replaced by: {w.replaced_by.content}</div>}
          <div className="small muted">Repeating a fact adds a source but never raises confidence — repetition isn't evidence.</div>
        </>}
      </div>
    </Modal>
  );
}

/** What waits for you: keep it, edit it and keep your version, or reject it. A conflict shows both sides. */
export function ReviewInbox({ onChange }: { onChange?: () => void }) {
  const [items, setItems] = useState<Item[]>([]);
  const [editing, setEditing] = useState<{ id: string; text: string } | null>(null);
  const [why, setWhy] = useState<string | null>(null);
  const load = () => api<Item[]>("/api/memory/review").then(setItems).catch((e) => toast(e.message, "bad"));
  useEffect(() => { load(); }, []);
  const act = (p: Promise<any>, msg: string) => p.then(() => { toast(msg, "ok"); setEditing(null); load(); onChange?.(); })
    .catch((e) => toast(e.message, "bad"));
  if (items.length === 0)
    return <div className="card"><Empty icon={<CheckCircle2 size={30} />} title="Nothing waits for you">
      What your AI tools and other people propose lands here first. Nothing becomes a fact until you keep it.</Empty></div>;
  return (
    <div className="card">
      <div className="list">
        {items.map((m) => (
          <div key={m.id} className="list-item" style={{ alignItems: "flex-start" }} data-testid="review-item">
            <span className={`badge ${m.status === "proposed" ? "badge-warn" : "badge-bad"}`}
              title={m.quarantined ? "Asks to reveal a secret: kept aside, never used, can't be kept" : undefined}>
              {m.quarantined ? "quarantined" : m.status === "conflict" ? "conflict" : "proposed"}</span>
            <div style={{ flex: 1, minWidth: 0 }}>
              {m.rival ? (
                <div className="grid grid-2" style={{ gap: 8 }}>
                  <div className="note-box"><div className="small muted">Kept now ({m.rival.created_at.slice(0, 10)})</div>{m.rival.content}</div>
                  <div className="note-box"><div className="small muted">New</div>{m.content}</div>
                </div>
              ) : editing?.id !== m.id && <div>{m.content}</div>}
              {editing?.id === m.id && (
                <div className="row" style={{ flexWrap: "nowrap", marginTop: 6 }}>
                  <input className="input" autoFocus aria-label="Your wording" value={editing.text}
                    onChange={(e) => setEditing({ id: m.id, text: e.target.value })} />
                  <button className="btn btn-sm btn-primary" aria-label="Keep your version"
                    onClick={() => act(api(`/api/memory/${m.id}/edit`, { body: { text: editing.text } }), "Kept your version")}><Check size={14} /></button>
                  <button className="btn btn-sm btn-ghost" aria-label="Cancel" onClick={() => setEditing(null)}><X size={14} /></button>
                </div>
              )}
              <div className="small muted">
                [{m.kind}] · from {m.source?.label || m.source?.source_type || "unknown"} · {ago(m.created_at)}
                {m.trust && <> · {m.trust} trust</>}
                <button className="btn btn-sm btn-ghost" onClick={() => setWhy(m.id)}>Where from?</button>
              </div>
            </div>
            <div className="row" style={{ gap: 2, flexWrap: "nowrap" }}>
              {!m.quarantined && <>
                <button className="btn btn-sm" onClick={() => act(api(`/api/memory/${m.id}/approve`, { method: "POST" }), "Kept")}><Check size={13} /> Keep</button>
                <button className="btn btn-sm btn-ghost" onClick={() => setEditing({ id: m.id, text: m.content })}><Pencil size={13} /> Edit &amp; keep</button>
              </>}
              {m.rival && <button className="btn btn-sm btn-ghost" title="The kept one is right: the new one becomes history"
                onClick={() => act(api("/api/memory/resolve", { body: { keep: m.rival!.id, drop: m.id } }), "Kept the old one")}>Keep old</button>}
              <button className="btn btn-sm btn-ghost" onClick={() => act(api(`/api/memory/${m.id}/reject`, { method: "POST" }), "Rejected: never used")}><X size={13} /> Reject</button>
            </div>
          </div>
        ))}
      </div>
      {why && <WhyModal id={why} onClose={() => setWhy(null)} />}
    </div>
  );
}

/** Facts nobody confirmed in a long time: still true, or changed? Nothing is hidden meanwhile. */
export function StillTrue({ onChange }: { onChange?: () => void }) {
  const [items, setItems] = useState<Item[]>([]);
  const [editing, setEditing] = useState<{ id: string; text: string } | null>(null);
  const load = () => api<Item[]>("/api/memory/still-true").then(setItems).catch((e) => toast(e.message, "bad"));
  useEffect(() => { load(); }, []);
  const act = (p: Promise<any>, msg: string) => p.then(() => { toast(msg, "ok"); setEditing(null); load(); onChange?.(); })
    .catch((e) => toast(e.message, "bad"));
  if (items.length === 0)
    return <div className="card"><Empty icon={<CheckCircle2 size={30} />} title="Everything was confirmed recently">
      Facts you haven't confirmed in a long while are asked about here. Until then they're still used, marked "unconfirmed".</Empty></div>;
  return (
    <div className="card">
      <div className="list">
        {items.map((m) => (
          <div key={m.id} className="list-item">
            <span className="badge">{m.kind}</span>
            <div style={{ flex: 1, minWidth: 0 }}>
              {editing?.id === m.id ? (
                <div className="row" style={{ flexWrap: "nowrap" }}>
                  <input className="input" autoFocus aria-label="What is true now" value={editing.text} onChange={(e) => setEditing({ id: m.id, text: e.target.value })} />
                  <button className="btn btn-sm btn-primary" aria-label="Save"
                    onClick={() => act(api(`/api/memory/${m.id}/correct`, { body: { text: editing.text } }), "Updated: the old value is kept as history")}><Check size={14} /></button>
                  <button className="btn btn-sm btn-ghost" aria-label="Cancel" onClick={() => setEditing(null)}><X size={14} /></button>
                </div>
              ) : <div>{m.content}</div>}
              <div className="small muted">last confirmed {(m.last_confirmed || m.created_at).slice(0, 10)}</div>
            </div>
            <button className="btn btn-sm" onClick={() => act(api(`/api/memory/${m.id}/confirm`, { method: "POST" }), "Confirmed")}><Check size={13} /> Still true</button>
            <button className="btn btn-sm btn-ghost" onClick={() => setEditing({ id: m.id, text: m.content })}><Pencil size={13} /> Changed</button>
          </div>
        ))}
      </div>
    </div>
  );
}

/** How an answer was made (M60): what it used, and what it left out and why. */
export function HowMade({ p }: { p: any }) {
  if (!p) return null;
  const used = p.memories_used || [], cited = p.documents_cited || [], read = p.documents_not_cited || [];
  const leftM = p.memories_left_out || [], leftP = p.passages_left_out || [], flagged = p.passages_flagged || [];
  const n = used.length + cited.length + read.length + leftM.length + leftP.length + flagged.length;
  return (
    <details className="thinking how-made">
      <summary>How this answer was made{n ? ` · ${used.length} memories, ${cited.length} cited, ${leftM.length + leftP.length} left out` : ""}</summary>
      <div className="small col" style={{ gap: 4, padding: "6px 2px" }}>
        {p.note && <div>{p.note}</div>}
        {used.map((m: any) => <div key={m.id}>Used memory: {m.content} <span className="muted">({m.kind}, {m.trust || "high"} trust, from {m.from})</span></div>)}
        {cited.map((d: any) => <div key={d.id}>Cited [{d.id}] {d.title}</div>)}
        {read.map((d: any) => <div key={d.id} className="muted">Read, not cited: [{d.id}] {d.title}</div>)}
        {leftM.map((m: any) => <div key={m.id} style={{ color: "var(--warn)" }}>Left out memory: {m.content} — {m.reason}</div>)}
        {leftP.map((x: any, i: number) => <div key={i} style={{ color: "var(--warn)" }}>Left out passage: {x.title} — {x.reason}</div>)}
        {flagged.map((x: any, i: number) => <div key={`f${i}`} style={{ color: "var(--warn)" }}>Flagged passage: {x.title} — {x.reason}</div>)}
        {!n && !p.note && <div className="muted">Nothing from your memory or documents was used.</div>}
      </div>
    </details>
  );
}

/** On the phone (Pocket): what memory needs from you, folded to one line until you open it (M60/M62). */
export function MemoryToCheck() {
  const [h, setH] = useState<{ waiting: number; conflicts: number; unconfirmed: number } | null>(null);
  const [open, setOpen] = useState<"" | "review" | "still">("");
  const load = () => api<any>("/api/memory/health").then(setH).catch(() => {});
  useEffect(() => { load(); }, []);
  if (!h) return null;
  const review = h.waiting + h.conflicts;
  if (!review && !h.unconfirmed)
    return <div className="card card-tight small muted pocket-card">Memory: nothing waits for you; every fact is confirmed.</div>;
  return (
    <div className="card col pocket-card trust-pocket" data-testid="memory-to-check">
      <b>Memory to check</b>
      <div className="row" style={{ gap: 6 }}>
        {review > 0 && <button className={`btn btn-sm ${open === "review" ? "btn-primary" : ""}`} onClick={() => setOpen(open === "review" ? "" : "review")}>
          {review} waiting for you</button>}
        {h.unconfirmed > 0 && <button className={`btn btn-sm ${open === "still" ? "btn-primary" : ""}`} onClick={() => setOpen(open === "still" ? "" : "still")}>
          {h.unconfirmed} still true?</button>}
      </div>
      {open === "review" && <ReviewInbox onChange={load} />}
      {open === "still" && <StillTrue onChange={load} />}
    </div>
  );
}
