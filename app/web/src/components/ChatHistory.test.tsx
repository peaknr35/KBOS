import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";

const calls: { path: string; opts?: any }[] = [];
const replies: Record<string, any> = {};
let failList = 0;
vi.mock("../lib/api", () => ({
  api: vi.fn(async (path: string, opts?: any) => {
    calls.push({ path, opts });
    if (path === "/api/conversations" && failList > 0) { failList -= 1; throw new Error("server is down"); }
    return replies[path] ?? { ok: true };
  }),
  // An answer that is still streaming: it waits for release(), then finishes, unless it was aborted first.
  stream: vi.fn(async function* (_path: string, _body: any, opts?: { signal?: AbortSignal }) {
    await new Promise<void>((r) => { release = r; });
    if (opts?.signal?.aborted) { const e = new Error("aborted"); e.name = "AbortError"; throw e; }
    yield { event: "done", data: { answer: "late answer", conversation_id: "conv_1" } };
  }),
}));
let release: () => void = () => {};

import { ChatHistory } from "./ChatHistory";
import { conversationDate, conversationLabel, toChatMessages } from "./conversations";
import { useChat } from "../store/chat";

const cite = { id: "S1", kind: "note", title: "Address card", location: "notes/address.md", date: "2026-10-01", passage: "Lisbon" };
const stored = {
  id: "conv_1", title: "Where do I live?", channel: "dashboard", created_at: "2026-11-01T10:00:00+00:00", updated_at: "2026-11-02T09:30:00+00:00",
  messages: [
    { id: "msg_u", conversation_id: "conv_1", role: "user", content: "Where do I live?", citations: null },
    { id: "msg_a", conversation_id: "conv_1", role: "assistant", content: "In Lisbon [S1].", citations: [cite] },
  ],
};
const list = [
  { id: "conv_1", title: "Where do I live?", channel: "dashboard", created_at: stored.created_at, updated_at: stored.updated_at },
  { id: "conv_2", title: "", channel: "dashboard", created_at: "2026-10-20T08:00:00+00:00", updated_at: "2026-10-20T08:00:00+00:00" },
];

beforeEach(() => {
  failList = 0;
  replies["/api/conversations"] = list;
  replies["/api/conversations/conv_1"] = stored;
  useChat.setState({ conversationId: null, messages: [], busy: false, capsule: null });
});
afterEach(() => { cleanup(); calls.length = 0; });

describe("a stored conversation as chat messages", () => {
  it("keeps the order, marks every message done, and gives an answer its sources and its id for feedback", () => {
    const [q, a] = toChatMessages(stored);
    expect(q).toEqual({ id: "msg_u", role: "user", content: "Where do I live?", status: "done", citations: [], answerId: null });
    expect(a.role).toBe("assistant");
    expect(a.status).toBe("done");
    expect(a.citations).toEqual([cite]);
    expect(a.sources).toEqual([cite]);
    expect(a.answerId).toBe("msg_a");
  });

  it("survives a conversation with no messages, no citations, or nothing at all", () => {
    expect(toChatMessages({ id: "c" })).toEqual([]);
    expect(toChatMessages(null)).toEqual([]);
    const [a] = toChatMessages({ messages: [{ id: "m", role: "assistant", content: "Hi" }] });
    expect(a.citations).toEqual([]);
    expect(a.sources).toBeUndefined();
  });

  it("names and dates a row, with a fallback for a missing title or date", () => {
    expect(conversationLabel(list[0])).toBe("Where do I live?");
    expect(conversationLabel(list[1])).toBe("Untitled chat");
    expect(conversationDate(list[0])).toContain("2026");
    expect(conversationDate({ id: "x" })).toBe("");
    expect(conversationDate({ id: "x", updated_at: "not a date" })).toBe("");
  });
});

describe("the history panel", () => {
  it("lists past chats with title and date, and reopens one with its sources in one click", async () => {
    const onClose = vi.fn();
    render(<ChatHistory onClose={onClose} />);
    fireEvent.click(await screen.findByText("Where do I live?"));
    await waitFor(() => expect(useChat.getState().conversationId).toBe("conv_1"));
    expect(screen.getByText("Untitled chat")).toBeTruthy();
    const msgs = useChat.getState().messages;
    expect(msgs.map((m) => m.content)).toEqual(["Where do I live?", "In Lisbon [S1]."]);
    expect(msgs[1].sources).toEqual([cite]);
    expect(onClose).toHaveBeenCalled();
  });

  it("says so when there are none", async () => {
    replies["/api/conversations"] = [];
    render(<ChatHistory onClose={() => {}} />);
    expect(await screen.findByText(/No past chats yet/)).toBeTruthy();
  });

  it("shows the error with Retry when the list fails, and loads on retry", async () => {
    failList = 1;
    render(<ChatHistory onClose={() => {}} />);
    expect(await screen.findByText(/Could not load your chats: server is down/)).toBeTruthy();
    fireEvent.click(screen.getByText("Retry"));
    expect(await screen.findByText("Where do I live?")).toBeTruthy();
    expect(screen.queryByText(/Could not load/)).toBeNull();
  });

  it("deletes only after a confirm, and clears the chat if it was the open one", async () => {
    useChat.setState({ conversationId: "conv_1", messages: toChatMessages(stored) });
    render(<ChatHistory onClose={() => {}} />);
    fireEvent.click(await screen.findByLabelText("Delete chat: Where do I live?"));
    expect(calls.some((c) => c.opts?.method === "DELETE")).toBe(false);
    fireEvent.click(screen.getByText("Cancel"));
    expect(calls.some((c) => c.opts?.method === "DELETE")).toBe(false);
    fireEvent.click(screen.getByLabelText("Delete chat: Where do I live?"));
    fireEvent.click(screen.getByText("Delete"));
    await waitFor(() => expect(calls.some((c) => c.path === "/api/conversations/conv_1" && c.opts?.method === "DELETE")).toBe(true));
    await waitFor(() => expect(screen.queryByText("Where do I live?")).toBeNull());
    expect(useChat.getState().conversationId).toBeNull();
    expect(useChat.getState().messages).toEqual([]);
    expect(screen.getByText("Untitled chat")).toBeTruthy();
  });

  it("deleting the open chat while its answer is still streaming ends the stream, so the deleted id never comes back", async () => {
    useChat.setState({ conversationId: "conv_1", messages: toChatMessages(stored) });
    const asking = useChat.getState().ask("One more thing?");
    await waitFor(() => expect(useChat.getState().busy).toBe(true));
    render(<ChatHistory onClose={() => {}} />);
    fireEvent.click(await screen.findByLabelText("Delete chat: Where do I live?"));
    fireEvent.click(screen.getByText("Delete"));
    await waitFor(() => expect(calls.some((c) => c.path === "/api/conversations/conv_1" && c.opts?.method === "DELETE")).toBe(true));
    await waitFor(() => expect(screen.queryByText("Where do I live?")).toBeNull());
    release();
    await asking;
    expect(useChat.getState().conversationId).toBeNull();
    expect(useChat.getState().messages).toEqual([]);
    expect(useChat.getState().busy).toBe(false);
  });

  it("the New pill's newChat() also ends a streaming answer", async () => {
    useChat.setState({ conversationId: "conv_1", messages: toChatMessages(stored) });
    const asking = useChat.getState().ask("One more thing?");
    await waitFor(() => expect(useChat.getState().busy).toBe(true));
    useChat.getState().newChat();
    release();
    await asking;
    expect(useChat.getState().conversationId).toBeNull();
    expect(useChat.getState().messages).toEqual([]);
  });
});
