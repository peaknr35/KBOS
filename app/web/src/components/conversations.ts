import type { ChatMessage } from "../store/chat";

/** Stored conversations (GET /api/conversations, /api/conversations/<id>) turned into what the chat shows.
 *  Shared by the home screen's history panel and "Open the chat" on a memory's source. */

export interface ConversationRow { id: string; title?: string | null; channel?: string | null; created_at?: string; updated_at?: string }

/** A stored conversation's messages as chat messages. The server keeps the sources an answer cited, so those come
 *  back as its source cards; steps, cost and "how it was made" are not part of a stored conversation and stay empty. */
export function toChatMessages(conversation: any): ChatMessage[] {
  return (conversation?.messages || []).map((m: any): ChatMessage => {
    const citations = Array.isArray(m.citations) ? m.citations : [];
    const assistant = m.role === "assistant";
    return {
      id: m.id, role: assistant ? "assistant" : "user", content: m.content || "", status: "done",
      citations, ...(assistant && citations.length ? { sources: citations } : {}),
      answerId: assistant ? m.id : null,
    };
  });
}

/** What to call a conversation in a list: its title (the first question), or a plain fallback. */
export function conversationLabel(c: ConversationRow): string {
  return (c.title || "").trim() || "Untitled chat";
}

/** The day and time a conversation was last used, in the reader's locale; "" if the date is missing or broken. */
export function conversationDate(c: ConversationRow): string {
  const iso = c.updated_at || c.created_at;
  if (!iso) return "";
  const d = new Date(iso);
  if (isNaN(d.getTime())) return "";
  return d.toLocaleString(undefined, { year: "numeric", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}
