import { create } from "zustand";
import { persist, createJSONStorage } from "zustand/middleware";
import { stream } from "../lib/api";
import type { EvidenceItem } from "../lib/types";
import { useKeys } from "./keys";

export interface Target {
  provider: string;
  model: string;
}

export interface Column {
  key: string;
  provider: string;
  model: string;
  text: string;
  status: "waiting" | "streaming" | "done" | "error";
  latencyMs?: number;
  firstTokenMs?: number | null;
  tokensIn?: number;
  tokensOut?: number;
  cost?: number;
  citations?: EvidenceItem[];
  error?: string;
}

interface CompareState {
  prompt: string;
  targets: Target[];
  independent: boolean;
  columns: Column[];
  sources: EvidenceItem[];
  frozen: boolean;
  busy: boolean;
  setPrompt: (p: string) => void;
  setTargets: (t: Target[]) => void;
  setIndependent: (v: boolean) => void;
  run: () => Promise<void>;
}

export const useCompare = create<CompareState>()(
  persist(
    (set, get) => ({
      prompt: "",
      targets: [],
      independent: false,
      columns: [],
      sources: [],
      frozen: true,
      busy: false,
      setPrompt: (prompt) => set({ prompt }),
      setTargets: (targets) => set({ targets }),
      setIndependent: (independent) => set({ independent }),
      run: async () => {
        const { prompt, targets, independent } = get();
        const keys = useKeys.getState().keys;
        const cols: Column[] = targets.map((t, i) => ({ key: `${t.provider}:${t.model}#${i}`, provider: t.provider, model: t.model, text: "", status: "waiting" }));
        set({ columns: cols, sources: [], busy: true });
        const up = (key: string, p: Partial<Column> | ((c: Column) => Partial<Column>)) =>
          set((s) => ({ columns: s.columns.map((c) => (c.key === key ? { ...c, ...(typeof p === "function" ? p(c) : p) } : c)) }));
        try {
          const body = {
            prompt, independent,
            targets: targets.map((t) => ({ provider: t.provider, model: t.model || null, key: keys[t.provider] || null })),
          };
          for await (const ev of stream("/api/compare", body)) {
            const d = ev.data;
            if (ev.event === "sources") set({ sources: d.items, frozen: d.frozen });
            else if (ev.event === "start") up(d.target, { status: "streaming", model: d.model });
            else if (ev.event === "delta") up(d.target, (c) => ({ text: c.text + d.text }));
            else if (ev.event === "result")
              up(d.target, {
                status: "done", text: d.text, latencyMs: d.latency_ms, firstTokenMs: d.first_token_ms,
                tokensIn: d.tokens_in, tokensOut: d.tokens_out, cost: d.cost_usd, citations: d.citations,
              });
            else if (ev.event === "error") up(d.target, { status: "error", error: d.message });
          }
        } finally {
          set({ busy: false });
        }
      },
    }),
    { name: "kbos.compare", storage: createJSONStorage(() => sessionStorage), partialize: ({ busy: _b, ...s }) => s as any },
  ),
);
