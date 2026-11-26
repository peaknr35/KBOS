import { create } from "zustand";
import { persist, createJSONStorage } from "zustand/middleware";
import { api, stream } from "../lib/api";
import type { EvidenceItem, Run, RunEvent, Stage } from "../lib/types";
import { useSettings } from "./settings";
import { ingestEvent } from "../brain/feed";

// Two kinds of research, one view model:
//  - durable runs (personal mode): background workers; we subscribe to /api/runs/{id}/events and resume with Last-Event-ID
//  - live sessions (stateless /api/research/stream): used in public mode or when you want an answer right now
export interface LiveSession {
  id: string;
  question: string;
  status: "running" | "done" | "error";
  stage: Stage;
  events: RunEvent[];
  sources: EvidenceItem[];
  spec?: string;
  report?: { title: string; markdown: string; html?: string | null; verification?: any };
  error?: string;
  startedAt: number;
  elapsedMs?: number;
  tokens?: number;
  cost?: number;
}

export interface RunView {
  run?: Run;
  events: RunEvent[];
  lastEventId: number;
  sources: EvidenceItem[];
}

interface ResearchState {
  live: Record<string, LiveSession>;
  liveOrder: string[];
  runs: Record<string, RunView>;
  selected: { kind: "live" | "run"; id: string } | null;
  startLive: (question: string, persona?: string) => Promise<string>;
  startRun: (goal: string, persona?: string, spec?: string) => Promise<string>;
  watch: (runId: string) => void;
  refreshRun: (runId: string) => Promise<void>;
  select: (s: ResearchState["selected"]) => void;
  removeLive: (id: string) => void;
}

const watchers = new Map<string, AbortController>(); // module-level: one subscription per run, survives navigation
const uid = () => Math.random().toString(36).slice(2, 10);

export const useResearch = create<ResearchState>()(
  persist(
    (set, get) => ({
      live: {},
      liveOrder: [],
      runs: {},
      selected: null,
      select: (selected) => set({ selected }),
      removeLive: (id) =>
        set((s) => {
          const live = { ...s.live };
          delete live[id];
          return { live, liveOrder: s.liveOrder.filter((x) => x !== id) };
        }),

      startLive: async (question, persona) => {
        const id = uid();
        const { provider } = useSettings.getState();
        const session: LiveSession = { id, question, status: "running", stage: "planning", events: [], sources: [], startedAt: Date.now() };
        set((s) => ({ live: { ...s.live, [id]: session }, liveOrder: [id, ...s.liveOrder], selected: { kind: "live", id } }));
        const up = (fn: (x: LiveSession) => Partial<LiveSession>) =>
          set((s) => (s.live[id] ? { live: { ...s.live, [id]: { ...s.live[id], ...fn(s.live[id]) } } } : {}));
        try {
          for await (const ev of stream("/api/research/stream", { question, provider: provider || null, persona: persona || null })) {
            const d = ev.data as RunEvent & { stage?: Stage };
            ingestEvent({ ...d, data: { ...(d.data || {}), role: (d as any).role, persona: (d as any).persona }, type: ev.event === "final_report" ? "done" : ev.event });
            if (ev.event === "usage") continue;
            up((x) => ({ events: [...x.events, d] }));
            if (ev.event === "stage" && d.stage) up(() => ({ stage: d.stage as Stage }));
            if (ev.event === "source") up((x) => ({ sources: [...x.sources, d.data as EvidenceItem] }));
            if (ev.event === "spec") up(() => ({ spec: d.data.spec_md }));
            if (ev.event === "final_report") up(() => ({ stage: "final_report", report: d.data as any, sources: d.data.sources }));
            if (ev.event === "error") up(() => ({ status: "error", error: d.message }));
            if (ev.event === "done") up((x) => ({ status: x.status === "error" ? "error" : "done", elapsedMs: d.data.elapsed_ms, tokens: d.data.tokens, cost: d.data.cost_usd }));
          }
        } catch (e: any) {
          up(() => ({ status: "error", error: e?.message || String(e) }));
        }
        return id;
      },

      startRun: async (goal, persona, spec) => {
        const { provider } = useSettings.getState();
        const run: Run = await api("/api/runs", { body: { goal, persona: persona || "researcher", provider: provider || null, spec: spec || null } });
        set((s) => ({ runs: { ...s.runs, [run.id]: { run, events: [], lastEventId: 0, sources: [] } }, selected: { kind: "run", id: run.id } }));
        get().watch(run.id);
        return run.id;
      },

      refreshRun: async (runId) => {
        const run: Run = await api(`/api/runs/${runId}`);
        set((s) => ({ runs: { ...s.runs, [runId]: { ...(s.runs[runId] || { events: [], lastEventId: 0, sources: [] }), run } } }));
      },

      watch: (runId) => {
        if (watchers.has(runId)) return;
        const ctrl = new AbortController();
        watchers.set(runId, ctrl);
        const loop = async () => {
          let delay = 1000;
          while (!ctrl.signal.aborted) {
            try {
              const view = get().runs[runId];
              for await (const ev of stream(`/api/runs/${runId}/events`, undefined, { signal: ctrl.signal, lastEventId: String(view?.lastEventId || 0) })) {
                delay = 1000;
                if (ev.event === "end") {
                  await get().refreshRun(runId);
                  watchers.delete(runId);
                  return;
                }
                const e = ev.data as RunEvent;
                set((s) => {
                  const v = s.runs[runId] || { events: [], lastEventId: 0, sources: [] };
                  if (e.id && e.id <= v.lastEventId) return {};
                  return {
                    runs: {
                      ...s.runs,
                      [runId]: {
                        ...v,
                        events: e.type === "usage" ? v.events : [...v.events, e],
                        lastEventId: e.id || v.lastEventId,
                        sources: e.type === "source" ? [...v.sources, e.data as EvidenceItem] : v.sources,
                      },
                    },
                  };
                });
                if (["status", "question", "artifact", "done", "stage"].includes(e.type)) get().refreshRun(runId).catch(() => {});   // quiet on purpose: a refresh inside the reconnecting stream; the next event or reconnect retries
              }
            } catch (err: any) {
              if (ctrl.signal.aborted) return;
            }
            await new Promise((r) => setTimeout(r, delay)); // reconnect; Last-Event-ID replays anything missed
            delay = Math.min(delay * 2, 15000);
          }
        };
        get().refreshRun(runId).catch(() => {});   // quiet on purpose: a refresh inside the reconnecting stream; the next event or reconnect retries
        loop();
      },
    }),
    {
      name: "kbos.research",
      storage: createJSONStorage(() => sessionStorage),
      partialize: (s) => ({ live: s.live, liveOrder: s.liveOrder, runs: s.runs, selected: s.selected }),
      onRehydrateStorage: () => (state) => {
        Object.values(state?.live || {}).forEach((l) => {
          if (l.status === "running") {
            l.status = "error";
            l.error = "Interrupted by a page reload (live sessions run in this tab; use a background run to survive reloads).";
          }
        });
      },
    },
  ),
);
