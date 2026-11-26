// Connects the brain to reality. Nothing here is decorative:
//  - /api/activity SSE: every run + system event (from any device) → region firing, signals, token flow, thought stream
//  - /api/brain poll: real counts (1 lit neuron = 1 item) + a brainstem heartbeat only when the server answered
//  - the context ledger: every model call's tokens in/out, cost, latency, what the prompt was made of, and wasted context
import { create } from "zustand";
import { api, stream } from "../lib/api";
import type { RunEvent } from "../lib/types";
import { brainBus, inBrain, useBrainNav, useBrainUI, type BrainNode } from "./bus";
import { chatStatusToActions, eventToActions, regionCounts, type RegionId } from "./regions";

export interface BrainStats {
  documents: number; wiki_pages?: number; passages: number;
  synapses?: number; strong_synapses?: number; insights?: number; insights_new?: number; claims_approved?: number; claims_review?: number;
  release?: number | null; lessons?: number; open_threads?: number; last_sleep?: { at: string; new_synapses: number; new_insights: number } | null;
  modulators?: Record<"da" | "ach" | "ne" | "sht", { level: number; name: string; means: string; why: string }>; memories: number; memory_links: number; needs_review: number; skills: number;
  conversations: number; messages: number; runs: number; runs_active: number; runs_waiting: number; tasks_running: number;
  tasks_done: number; artifacts: number; calendar_today: number; tokens_24h: number; eval_pass_rate: number | null;
  eval_results: number; manifests: number; sources_gathered: number; verifications: number; tool_calls: number;
  model_calls_24h: number; judge_calls: number; judge_active: boolean; tokens_in_24h: number; tokens_out_24h: number; cost_24h: number; context_waste_24h: number; cached_24h?: number; saved_24h?: number;
  last_event_id: number;
}

export interface LedgerEntry {
  id: string;
  at: number;
  region: RegionId;
  who: string; // persona / "chat"
  model: string;
  tokensIn: number;
  tokensOut: number;
  cost: number;
  latencyMs: number;
  parts: Record<string, number>; // estimated tokens per prompt part
  evidenceSent?: number;
  evidenceCited?: number;
  wasted?: number; // evidence tokens sent but never cited
  cached?: number; // prompt tokens the provider served from its cache (M50)
  saved?: number;  // $ the cache saved on this call
}

export const useBrainStats = create<{ stats: BrainStats | null; alive: boolean; set: (s: BrainStats) => void; down: () => void }>((set) => ({
  stats: null,
  alive: false,
  set: (stats) => set({ stats, alive: true }),
  down: () => set({ alive: false }),
}));

export const useLedger = create<{ entries: LedgerEntry[]; add: (e: LedgerEntry) => void; attachContext: (region: RegionId, d: any) => void }>((set) => ({
  entries: [],
  add: (e) => set((s) => ({ entries: [e, ...s.entries].slice(0, 60) })),
  // a research writer reports cited-vs-sent after its call; attach it to that writer's most recent call
  attachContext: (region, d) =>
    set((s) => {
      const i = s.entries.findIndex((x) => x.region === region);
      if (i < 0) return {};
      const entries = s.entries.slice();
      entries[i] = { ...entries[i], evidenceSent: d.evidence_sent, evidenceCited: d.evidence_cited, wasted: d.evidence_unused_tokens };
      return { entries };
    }),
}));

const ROLE: Record<string, RegionId> = { director: "prefrontal", researcher: "parietal", writer: "broca", verifier: "cingulate", judge: "basal_ganglia" };
let seq = 0;

export function ledgerFromUsage(e: RunEvent) {
  const d = e.data || {};
  const ctx = d.context || {};
  useLedger.getState().add({
    id: `${e.id ?? "local"}-${++seq}`, at: Date.now(), region: ROLE[d.role] || "broca", who: d.persona || d.role || "chat",
    model: `${d.provider || ""} ${d.model || ""}`.trim(), tokensIn: d.tokens_in ?? 0, tokensOut: d.tokens_out ?? 0,
    cost: d.cost_usd ?? 0, latencyMs: d.latency_ms ?? 0, parts: ctx.parts || {},
    evidenceSent: ctx.evidence_sent, evidenceCited: ctx.evidence_cited, wasted: ctx.evidence_unused_tokens,
    cached: d.tokens_cached ?? ctx.cache?.cached_tokens ?? 0, saved: d.saved_usd ?? ctx.cache?.saved_usd ?? 0,
  });
}

/** A background job (import, sync, labelling, wiki build) as the server reports it. */
export interface JobState {
  job_id: string; name: string; kind: string; status: "started" | "progress" | "waiting" | "done" | "failed" | "stopped";
  done: number; total: number; unit: string; current: string; detail: string; elapsed_s: number; eta_s: number | null; updated_at?: string;
}
export interface JobLogLine { at: string; job: string; status: string; text: string }
export const useJobs = create<{
  jobs: Record<string, JobState>; log: JobLogLine[];
  set: (list: JobState[]) => void; update: (j: JobState, message?: string) => void;
}>((set) => ({
  jobs: {},
  log: [],
  set: (list) => set((s) => ({ jobs: { ...Object.fromEntries(list.map((j) => [j.job_id, j])) }, log: s.log })),
  update: (j, message) => set((s) => {
    const prev = s.jobs[j.job_id];
    const milestone = message && (j.detail || j.status !== "progress" || prev?.status !== j.status);
    return {
      jobs: { ...s.jobs, [j.job_id]: { ...prev, ...j } },
      log: milestone ? [{ at: j.updated_at || new Date().toISOString(), job: j.name, status: j.status, text: message! }, ...s.log].slice(0, 300) : s.log,
    };
  }),
}));

export const isRunning = (j: JobState) => ["started", "progress", "waiting"].includes(j.status);

function logEvent(e: RunEvent) {
  if (e.type === "step" && /deciding next action/.test(e.message)) return;
  // job progress ticks update the Jobs panel; only milestones (start, folder done, finish) go in the thought stream
  if (e.type === "job" && e.data?.status === "progress" && !e.data?.detail) return;
  const region: RegionId = e.type === "memory" || e.type === "sleep" || e.type === "claims" ? "hippocampus" : e.type === "insight" ? "prefrontal"
    : e.type === "ingest" ? "temporal" : e.type === "usage" ? "brainstem"
    : e.type === "job" ? (e.data?.kind === "wiki" ? "broca" : "occipital") : e.type === "wiki" ? "temporal"
    : e.type === "context" ? "thalamus" : ROLE[e.data?.role] || "cerebellum";
  const tone = e.type === "error" || e.data?.status === "failed" ? "bad" : e.type === "question" || e.data?.status === "waiting" ? "warn"
    : e.type === "done" || e.data?.status === "done" ? "ok" : undefined;
  const who = e.type === "usage" ? `${e.data?.persona || e.data?.role || "model"} · ` : "";
  useBrainUI.getState().log(region, who + e.message, tone);
}

/** The live link to the server's event stream: connected, or reconnecting (shown on the phone as a dot). */
export const useLive = create<{ connected: boolean; lastAt: number; set: (connected: boolean) => void; seen: () => void }>((set) => ({
  connected: false,
  lastAt: 0,
  set: (connected) => set({ connected }),
  seen: () => set({ connected: true, lastAt: Date.now() }),
}));

const listeners = new Set<(e: RunEvent) => void>();
/** Hear every server event as it arrives (any device's work): screens refresh the moment something changes. */
export function onActivity(fn: (e: RunEvent) => void): () => void {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

/** Feed one server event into every view (brain, thought stream, ledger, and any screen listening). The brain on
 *  screen (M40) fires, logs and counts only its own events; one of its child brains' events pulses that child's dot. */
export function ingestEvent(e: RunEvent) {
  const brain = useBrainNav.getState().id;
  const scope = (e as RunEvent & { scope?: string | null }).scope;
  if (inBrain(scope, brain)) {
    brainBus.emit(eventToActions(e));
    logEvent(e);
    if (e.type === "usage") ledgerFromUsage(e);
    if (e.type === "context") useLedger.getState().attachContext(ROLE[e.data?.role] || "broca", e.data);
    if (scope && scope !== brain) brainBus.emit({ kind: "seed", id: scope });
    const cited = (e.data?.cited_scopes as string[] | undefined)?.filter((x) => x !== brain && inBrain(x, brain)) || [];
    for (let i = 1; i < cited.length; i++) brainBus.emit({ kind: "nerve", a: cited[0], b: cited[i] });   // an answer drew on both
  }
  if (e.type === "job" && e.data?.job_id) useJobs.getState().update({ ...(e.data as JobState), updated_at: e.created_at }, e.message);
  listeners.forEach((fn) => { try { fn(e); } catch { /* one screen's handler never stops the feed */ } });
}

/** The brain on screen's numbers: the whole brain, or one folder's brain built exactly like it (M40). */
export function brainStatsPath(): string {
  const id = useBrainNav.getState().id;
  return id === "all" ? "/api/brain" : `/api/brain?brain=${encodeURIComponent(id)}`;
}

let started = false;
export function startBrainFeed(personal: boolean) {
  if (started || !personal) return;
  started = true;
  const refresh = () => {
    const asked = useBrainNav.getState().id;
    return api<BrainStats>(brainStatsPath())
      .then((s) => {
        if (useBrainNav.getState().id !== asked) return;   // you went to another brain meanwhile
        useBrainStats.getState().set(s);
        brainBus.emit({ kind: "fire", region: "brainstem", amount: 0.15 }); // heartbeat = the server really answered
      })
      .catch(() => useBrainStats.getState().down());
  };
  // a different brain on screen: its own numbers and child brains at once, and a fresh thought stream
  const loadNode = () => api<BrainNode>(`/api/brains?id=${encodeURIComponent(useBrainNav.getState().id)}`)
    .then((n) => { if (n.id === useBrainNav.getState().id) useBrainNav.getState().setNode(n); }).catch(() => {});   // quiet on purpose: live feed; the next refresh retries, and refresh() above marks the server down
  useBrainNav.subscribe((s, prev) => {
    if (s.id === prev.id) return;
    useBrainUI.setState({ feed: [] });
    refresh();
    loadNode();
  });
  loadNode();
  setInterval(loadNode, 20000);                   // children's sizes and which ones are active now
  // stats refresh at most every 2 s, however many events arrive (an import emits one per file)
  let lastRefresh = 0, pending = false;
  const refreshSoon = () => {
    if (pending) return;
    const wait = Math.max(0, 2000 - (Date.now() - lastRefresh));
    pending = true;
    setTimeout(() => { pending = false; lastRefresh = Date.now(); refresh(); }, wait);
  };
  refresh();
  setInterval(refresh, 8000);
  const loadJobs = () => api<JobState[]>("/api/jobs").then((l) => useJobs.getState().set(l)).catch(() => {});   // quiet on purpose: background poll for the jobs pill; the Jobs screen loads the list itself and shows a failure
  loadJobs();
  setInterval(loadJobs, 10000); // catches jobs whose process died (shown as stopped)

  let last = "";
  let wake: (() => void) | null = null;          // cuts a reconnect wait short (the app came back to the foreground)
  let abort: AbortController | null = null;
  const loop = async () => {
    let delay = 1500;
    for (;;) {
      abort = new AbortController();
      useLive.getState().set(true);             // optimistic: a failed connect lands in catch below within moments
      try {
        for await (const ev of stream("/api/activity", undefined, { lastEventId: last || undefined, signal: abort.signal })) {
          delay = 1500;
          useLive.getState().seen();
          const e = ev.data as RunEvent;
          if (ev.id) last = ev.id;
          ingestEvent(e);
          if (["memory", "ingest", "done", "artifact", "usage", "wiki", "job", "sleep", "insight", "claims"].includes(e.type)) refreshSoon();
        }
      } catch {
        /* reconnect below */
      }
      useLive.getState().set(false);
      await new Promise<void>((r) => { wake = r; setTimeout(r, delay); });
      wake = null;
      delay = Math.min(delay * 2, 20000);
    }
  };
  loop();
  // A phone suspends the connection while the app is in the background: back in front, reconnect now (replaying what
  // was missed from the last event id) instead of waiting out the back-off.
  let hiddenAt = 0;
  const resume = () => {
    if (document.visibilityState !== "visible") {
      hiddenAt = Date.now();
      return;
    }
    if (wake) wake();
    else if (hiddenAt && Date.now() - hiddenAt > 15000) abort?.abort();   // away a while: the OS likely cut the link
    hiddenAt = 0;
    refresh();
  };
  document.addEventListener("visibilitychange", resume);
  window.addEventListener("online", resume);
  window.addEventListener("pageshow", resume);
}

export const countsFrom = (s: BrainStats) => regionCounts(s);

/** Called by the chat store for each status line of a streaming answer. */
export function fireChat(status: string) {
  brainBus.emit(chatStatusToActions(status));
  const region: RegionId = /^judge/i.test(status) ? "basal_ganglia" : /recall/i.test(status) ? "hippocampus" : /notes|found/i.test(status) ? "temporal" : /web/i.test(status) ? "occipital" : /writing/i.test(status) ? "broca" : "thalamus";
  useBrainUI.getState().log(region, status);
}

export function fireTokens() {
  brainBus.emit({ kind: "fire", region: "broca", amount: 0.06 });
}

export function fireAnswerDone(learned: boolean) {
  brainBus.emit([{ kind: "signal", from: "broca", to: "cingulate", count: 3 }, { kind: "fire", region: "broca", amount: 0.4 }]);
  if (learned) brainBus.emit([{ kind: "signal", from: "broca", to: "hippocampus", count: 6 }, { kind: "fire", region: "hippocampus", amount: 0.6 }]);
  useBrainUI.getState().log("broca", learned ? "Answered — and learned something about you" : "Answered", "ok");
}

export function fireQuestion() {
  brainBus.emit([{ kind: "signal", from: "occipital", to: "thalamus", count: 6 }, { kind: "fire", region: "occipital", amount: 0.8 }]);
  useBrainUI.getState().log("occipital", "Perceived a new question");
}
