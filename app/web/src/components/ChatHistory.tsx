import { useEffect, useState } from "react";
import { AlertCircle, Loader2, Trash2, X } from "lucide-react";
import { api } from "../lib/api";
import { useChat } from "../store/chat";
import { toast } from "./ui";
import { conversationDate, conversationLabel, toChatMessages, type ConversationRow } from "./conversations";

/** Past chats on the home screen: the server's list (latest first), click one to reopen it with its sources,
 *  delete one after a confirm. A failed load says so and offers Retry. */
export function ChatHistory({ onClose, onOpened }: { onClose: () => void; onOpened?: () => void }) {
  const [items, setItems] = useState<ConversationRow[] | null>(null);
  const [error, setError] = useState("");
  const [opening, setOpening] = useState("");
  const [confirming, setConfirming] = useState("");
  const [deleting, setDeleting] = useState("");
  const current = useChat((s) => s.conversationId);

  const load = () => {
    setError(""); setItems(null);
    api<ConversationRow[]>("/api/conversations")
      .then((r) => setItems(Array.isArray(r) ? r : []))
      .catch((e: any) => setError(e?.message || "The server did not answer."));
  };
  useEffect(load, []);

  const open = async (id: string) => {
    if (opening) return;
    setOpening(id);
    try {
      const c = await api<any>(`/api/conversations/${id}`);
      useChat.getState().load(id, toChatMessages(c));
      onOpened?.();
      onClose();
    } catch (e: any) { toast(`Could not open that chat: ${e?.message || e}`, "bad"); setOpening(""); }
  };

  const remove = async (id: string) => {
    setDeleting(id);
    // An answer still streaming into this chat would save it again on the server after the delete: end it first.
    if (useChat.getState().conversationId === id && useChat.getState().busy) useChat.getState().stop();
    try {
      await api(`/api/conversations/${id}`, { method: "DELETE" });
      setItems((xs) => (xs || []).filter((x) => x.id !== id));
      if (useChat.getState().conversationId === id) useChat.getState().newChat();
      toast("Chat deleted", "ok");
    } catch (e: any) { toast(`Could not delete that chat: ${e?.message || e}`, "bad"); } finally { setDeleting(""); setConfirming(""); }
  };

  return (
    <div className="glass chat-history fade" role="region" aria-label="Chat history">
      <div className="chat-history-head">
        <b>Chat history</b>
        {items && items.length > 0 && <span className="muted small">{items.length} chat{items.length === 1 ? "" : "s"}</span>}
        <span className="spacer" />
        <button className="btn btn-sm btn-ghost btn-icon" onClick={onClose} aria-label="Close chat history"><X size={15} /></button>
      </div>
      {error ? (
        <div className="error-box chat-history-error" role="alert">
          <span><AlertCircle size={14} style={{ verticalAlign: -2 }} /> Could not load your chats: {error}</span>
          <button className="btn btn-sm" onClick={load}>Retry</button>
        </div>
      ) : items === null ? (
        <div className="muted small chat-history-note"><Loader2 size={13} className="spin" /> Loading…</div>
      ) : items.length === 0 ? (
        <div className="muted small chat-history-note">No past chats yet. Ask something and it will show up here.</div>
      ) : (
        <ul className="chat-history-list">
          {items.map((c) => (
            <li key={c.id} className={`chat-history-item ${c.id === current ? "on" : ""}`}>
              <button className="chat-history-open" onClick={() => open(c.id)} disabled={!!opening || deleting === c.id}
                title="Open this chat" aria-current={c.id === current ? "true" : undefined}>
                <span className="chat-history-title">{conversationLabel(c)}</span>
                <span className="muted small">
                  {opening === c.id ? "Opening…" : conversationDate(c)}{c.id === current ? " · open now" : ""}
                </span>
              </button>
              {confirming === c.id ? (
                <span className="chat-history-confirm small">
                  Delete this chat?
                  <button className="btn btn-sm chat-history-danger" disabled={deleting === c.id} onClick={() => remove(c.id)}>
                    {deleting === c.id ? "Deleting…" : "Delete"}
                  </button>
                  <button className="btn btn-sm btn-ghost" disabled={deleting === c.id} onClick={() => setConfirming("")}>Cancel</button>
                </span>
              ) : (
                <button className="btn btn-sm btn-ghost btn-icon" onClick={() => setConfirming(c.id)}
                  aria-label={`Delete chat: ${conversationLabel(c)}`} title="Delete this chat"><Trash2 size={14} /></button>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
