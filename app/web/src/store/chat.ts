import { create } from "zustand";
import { persist, createJSONStorage } from "zustand/middleware";
import { stream } from "../lib/api";
import type { EvidenceItem, MemoryDecision, Usage } from "../lib/types";
import { useSettings } from "./settings";
import { fireAnswerDone, fireChat, fireQuestion, fireTokens, ingestEvent } from "../brain/feed";

// Chat lives in a store (not a component) so a streaming answer keeps going when you switch screens,
// and survives reloads in this tab (sessionStorage).
export interface Step {
  message: string;
  at: number;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  status?: "streaming" | "done" | "error" | "interrupted";
  steps?: Step[];
  sources?: EvidenceItem[];
  citations?: EvidenceItem[];
  usage?: Usage;
  memory?: MemoryDecision[];
  usedWeb?: boolean;
  answerId?: string | null;         // the stored answer, for 👍 / 👎 / a correction (M29)
  memoryAbstained?: string | null;  // why memory had nothing reliable, if it didn't
  excluded?: { id: string; reason: string }[];  // memories that matched but didn't apply here (M32)
  missing?: string[];               // question terms none of the passages covered (M32)
  mode?: "chat" | "learn" | "mine"; // knowledge/intent.py: small talk, general knowledge, or from your notes
  modeWhy?: string;
  provenance?: any;                 // how this answer was made: used, and left out with why (M60)
  feedback?: "good" | "bad";
  error?: string;
  startedAt?: number;
  finishedAt?: number;
}

interface ChatState {
  conversationId: string | null;
  capsule: { id: string; title: string } | null;   // M68: this chat continues from saved context (sent with every question)
  messages: ChatMessage[];
  busy: boolean;
  ask: (text: string, notes?: "auto" | "always" | "never") => Promise<void>;
  stop: () => void;
  newChat: () => void;
  load: (conversationId: string, messages: ChatMessage[]) => void;
  continueFrom: (capsule: { id: string; title: string } | null) => void;
}

let controller: AbortController | null = null;
const uid = () => Math.random().toString(36).slice(2, 10);

export const useChat = create<ChatState>()(
  persist(
    (set, get) => {
      const patch = (id: string, fn: (m: ChatMessage) => Partial<ChatMessage>) =>
        set((s) => ({ messages: s.messages.map((m) => (m.id === id ? { ...m, ...fn(m) } : m)) }));

      return {
        conversationId: null,
        capsule: null,
        messages: [],
        busy: false,
        newChat: () => {
          // Same as load(): end an answer that is still streaming, so its "done" can't point the new chat at the old one.
          controller?.abort();
          controller = null;
          set({ conversationId: null, messages: [], busy: false, capsule: null });
        },
        load: (conversationId, messages) => {
          // Opening a stored chat ends an answer that is still streaming, so its "done" can't point this chat at the old one.
          controller?.abort();
          controller = null;
          set({ conversationId, messages, busy: false, capsule: null });
        },
        continueFrom: (capsule) => set({ conversationId: null, messages: [], busy: false, capsule }),
        stop: () => {
          controller?.abort();
          set({ busy: false });
        },
        ask: async (text, notes = "auto") => {
          const { provider, model, useWeb } = useSettings.getState();
          const user: ChatMessage = { id: uid(), role: "user", content: text };
          const reply: ChatMessage = { id: uid(), role: "assistant", content: "", status: "streaming", steps: [], sources: [], startedAt: Date.now() };
          set((s) => ({ messages: [...s.messages, user, reply], busy: true }));
          fireQuestion();
          let lastTokenFire = 0;
          controller = new AbortController();
          try {
            const body = { message: text, conversation_id: get().conversationId, provider: provider || null, model: model || null, use_web: useWeb, notes, capsule_id: get().capsule?.id || null };
            for await (const ev of stream("/api/chat", body, { signal: controller.signal })) {
              const d = ev.data;
              if (ev.event === "status") {
                patch(reply.id, (m) => ({ steps: [...(m.steps || []), { message: d.message, at: Date.now() }] }));
                fireChat(d.message);
              } else if (ev.event === "sources") patch(reply.id, () => ({ sources: d.items }));
              else if (ev.event === "delta") {
                patch(reply.id, (m) => ({ content: m.content + d.text }));
                if (Date.now() - lastTokenFire > 120) { lastTokenFire = Date.now(); fireTokens(); }
              } else if (ev.event === "error") patch(reply.id, () => ({ status: "error", error: d.message }));
              else if (ev.event === "done") {
                fireAnswerDone((d.memory || []).length > 0);
                // personal mode: the server logs this call to /api/activity (one source of truth). Public mode stores nothing, so record it here.
                if (useSettings.getState().config?.mode === "public" && d.usage)
                  ingestEvent({ type: "usage", message: `${d.usage.tokens_in} in / ${d.usage.tokens_out} out`, data: { ...d.usage, role: "writer", persona: "chat", context: d.context } });
                patch(reply.id, () => ({
                  status: "done", content: d.answer, citations: d.citations, usage: d.usage, memory: d.memory,
                  usedWeb: d.used_web, finishedAt: Date.now(), answerId: d.answer_id || null, memoryAbstained: d.memory_abstained || null,
                  excluded: d.excluded || [], missing: d.missing || [], mode: d.mode || "mine", modeWhy: d.mode_why || "",
                  provenance: d.provenance || null,
                }));
                if (d.conversation_id) set({ conversationId: d.conversation_id });
              }
            }
          } catch (e: any) {
            if (e?.name !== "AbortError") patch(reply.id, () => ({ status: "error", error: e?.message || String(e) }));
            else patch(reply.id, () => ({ status: "interrupted" }));
          } finally {
            set({ busy: false });
            controller = null;
          }
        },
      };
    },
    {
      name: "kbos.chat",
      storage: createJSONStorage(() => sessionStorage),
      partialize: (s) => ({ conversationId: s.conversationId, messages: s.messages, capsule: s.capsule }),
      onRehydrateStorage: () => (state) => {
        // A reload kills an in-flight fetch; mark it instead of showing a spinner forever.
        state?.messages.forEach((m) => {
          if (m.status === "streaming") m.status = "interrupted";
        });
      },
    },
  ),
);
