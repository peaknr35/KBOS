import { useEffect, useState } from "react";
import { ArrowRightLeft, Bookmark, Copy, History, X } from "lucide-react";
import { api } from "../lib/api";
import { Modal, toast } from "./ui";
import { useChat, type ChatMessage } from "../store/chat";

// Context capsules (M68): keep an answer as saved context with an ID, then carry on with any other model.
// Nothing is saved until you press the button; the answer is kept as an AI suggestion, never as something you said.

const LABEL: Record<string, string> = {
  you_said: "You said", ai_suggested: "AI suggestion (unverified)", decision: "Decision",
  constraint: "Constraint", open_question: "Still open",
};

const copy = (text: string, what: string) =>
  navigator.clipboard.writeText(text).then(() => toast(`Copied ${what}`, "ok"), () => toast("Couldn't copy", "bad"));

export function SaveSnapshot({ question, m }: { question: string; m: ChatMessage }) {
  const parent = useChat((s) => s.capsule);
  const continueFrom = useChat((s) => s.continueFrom);
  const [saved, setSaved] = useState<{ id: string; title: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false);
  const save = async () => {
    setBusy(true);
    try {
      const c = await api<any>("/api/capsules", {
        body: {
          title: (question || "Saved answer").replace(/\s+/g, " ").slice(0, 80),
          parent: parent?.id || null,
          model: m.usage ? `${m.usage.provider}/${m.usage.model}` : "",
          items: [{ text: question, label: "you_said", source: "your question" }, { text: m.content, label: "ai_suggested", source: "the answer" }]
            .filter((i) => i.text.trim()),
          files: (m.citations || []).slice(0, 20).map((c) => ({ id: c.id, title: c.title, location: c.location })),
        },
      });
      setSaved({ id: c.id, title: c.title });
      toast(`Saved as ${c.id}`, "ok");
    } catch (e: any) { toast(e.message, "bad"); } finally { setBusy(false); }
  };
  if (!saved)
    return (
      <button className="btn btn-ghost btn-sm" disabled={busy} onClick={save} title="Keep this question and answer as context any AI can load by ID">
        <Bookmark size={13} /> {busy ? "Saving…" : "Save snapshot"}
      </button>
    );
  return (
    <span className="row" style={{ gap: 4 }}>
      <button className="badge badge-ok" onClick={() => copy(saved.id, saved.id)} title="Copy the ID"><Copy size={11} /> {saved.id}</button>
      <button className="btn btn-ghost btn-sm" onClick={() => setOpen(true)}><History size={13} /> View</button>
      <button className="btn btn-ghost btn-sm" onClick={() => { continueFrom(saved); toast("New chat: pick any model below, then ask", "info"); }}
        title="Start a new chat that carries this context; pick a different model in the composer">
        <ArrowRightLeft size={13} /> Continue with another model
      </button>
      {open && <CapsulePanel id={saved.id} onClose={() => setOpen(false)} />}
    </span>
  );
}

export function ContinueBanner() {
  const capsule = useChat((s) => s.capsule);
  const continueFrom = useChat((s) => s.continueFrom);
  const [open, setOpen] = useState(false);
  if (!capsule) return null;
  return (
    <div className="glass note-box row small" style={{ gap: 8 }}>
      <ArrowRightLeft size={13} />
      <span className="ellipsis" style={{ flex: 1 }}>Continuing from <b>{capsule.id}</b>: {capsule.title}. Any model you pick gets it as data.</span>
      <button className="btn btn-ghost btn-sm" onClick={() => setOpen(true)}>View</button>
      <button className="btn btn-ghost btn-icon btn-sm" onClick={() => continueFrom(null)} aria-label="Stop using this context"><X size={14} /></button>
      {open && <CapsulePanel id={capsule.id} onClose={() => setOpen(false)} />}
    </div>
  );
}

export function CapsulePanel({ id, onClose }: { id: string; onClose: () => void }) {
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState("");
  const continueFrom = useChat((s) => s.continueFrom);
  const load = () => api<any>(`/api/capsules/${id}`).then(setD, (e) => setErr(e.message));
  useEffect(() => { load(); }, [id]); // eslint-disable-line react-hooks/exhaustive-deps
  const c = d?.capsule;
  return (
    <Modal title={<>Saved context <b>{id}</b>{c ? ` · ${c.title}` : ""}</>} onClose={onClose}>
      {err && <div className="error-box">{err}</div>}
      {!c && !err && <div className="muted small">Loading…</div>}
      {c && (
        <div style={{ display: "flex", flexDirection: "column", gap: 12, padding: "4px 16px 16px" }}>
          <div className="small muted">
            {c.status === "revoked" ? "Revoked: no AI can load it." : `Scope ${c.scope}. Made with ${c.model || c.source_tool} on ${c.created_at.slice(0, 16).replace("T", " ")}.`}
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            {c.items.map((it: any, i: number) => (
              <div key={i} className="card card-tight small">
                <span className={`badge ${it.label === "ai_suggested" ? "badge-warn" : ""}`}>{LABEL[it.label] || it.label}</span>
                <div style={{ whiteSpace: "pre-wrap", marginTop: 4 }}>{it.text.length > 600 ? it.text.slice(0, 600) + "…" : it.text}</div>
              </div>
            ))}
          </div>
          {d.history.length > 1 && (
            <div className="small">
              <b>History</b>
              <ol style={{ margin: "4px 0 0 18px" }}>
                {d.history.map((h: any) => (
                  <li key={h.id}>{h.id} · {h.status === "active" ? `${h.model || h.source_tool} · ${h.created_at.slice(0, 16).replace("T", " ")}` : h.title}</li>
                ))}
              </ol>
            </div>
          )}
          <div className="row" style={{ gap: 6, flexWrap: "wrap" }}>
            <button className="btn btn-sm" onClick={() => copy(id, "the ID")}><Copy size={13} /> Copy ID</button>
            <button className="btn btn-sm" onClick={() => copy(d.paste, "it for pasting")} title="For apps that can't connect to KBOS">Copy for paste</button>
            <button className="btn btn-sm" onClick={() => copy(JSON.stringify(d.ctp, null, 2), "it as CTP")} title="Context Transfer Protocol 0.1 JSON">Copy as CTP</button>
            {c.status === "active" && (
              <button className="btn btn-sm" onClick={() => { continueFrom({ id, title: c.title }); onClose(); }}><ArrowRightLeft size={13} /> Continue with another model</button>
            )}
            <span className="spacer" />
            {c.status === "active" && (
              <button className="btn btn-sm btn-danger" onClick={async () => {
                if (!confirm(`Revoke ${id}? No AI will be able to load it, and its share links end.`)) return;
                try { await api(`/api/capsules/${id}/revoke`, { body: {} }); toast(`Revoked ${id}`, "ok"); load(); } catch (e: any) { toast(e.message, "bad"); }
              }}>Revoke</button>
            )}
          </div>
        </div>
      )}
    </Modal>
  );
}
