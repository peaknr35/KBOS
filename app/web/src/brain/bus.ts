// Tiny pub/sub between "things that happen" (chat stream, run events, system activity) and the 3D brain.
// Also keeps a throttled copy of region firing levels + a feed log for the overlay panels.
import { create } from "zustand";
import type { BrainAction, RegionId } from "./regions";

type Listener = (a: BrainAction) => void;
const listeners = new Set<Listener>();

export const brainBus = {
  emit(actions: BrainAction | BrainAction[]) {
    for (const a of Array.isArray(actions) ? actions : [actions]) listeners.forEach((l) => l(a));
  },
  on(l: Listener) {
    listeners.add(l);
    return () => listeners.delete(l);
  },
};

export interface FeedLine {
  id: number;
  at: number;
  region: RegionId;
  text: string;
  tone?: "warn" | "bad" | "ok";
}

/** What the reader shows: a clicked neuron (region + rank among its lit neurons), a wiki page, or a document. */
export type OpenItem = { region: RegionId; n: number; of: number } | { wiki: string } | { doc: string };

interface BrainUI {
  item: OpenItem | null;
  history: OpenItem[];
  openItem: (i: OpenItem | null, push?: boolean) => void;
  back: () => void;
  firing: Partial<Record<RegionId, number>>; // 0..1, sampled ~5×/s from the scene
  feed: FeedLine[];
  selected: RegionId | null;
  ready: boolean;
  setFiring: (f: Partial<Record<RegionId, number>>) => void;
  log: (region: RegionId, text: string, tone?: FeedLine["tone"]) => void;
  select: (r: RegionId | null) => void;
  setReady: (v: boolean) => void;
}

/** Which brain is on screen (M40): `all`, a project or a folder inside one. Every brain is built like the big one. */
export interface BrainNode {
  id: string; label: string; kind: string; parent: string | null; breadcrumbs: { id: string; label: string }[];
  items_here: number; total: number; more: number;
  children: { id: string; label: string; total: number; active_at?: string | null }[];
}
export const useBrainNav = create<{ id: string; node: BrainNode | null; rootTotal: number; go: (id: string) => void;
  setNode: (n: BrainNode) => void }>((set) => ({
  id: "all",
  node: null,
  rootTotal: 0,
  go: (id) => set({ id: id || "all", node: null }),
  setNode: (node) => set((s) => ({ node, rootTotal: node.id === "all" ? node.total : s.rootTotal })),
}));

/** Is a server event inside the brain on screen? (its scope is that brain or below it; unscoped = the whole brain) */
export function inBrain(scope: string | null | undefined, brain: string): boolean {
  return brain === "all" || (!!scope && (scope === brain || scope.startsWith(brain + "/")));
}

let seq = 0;
export const useBrainUI = create<BrainUI>((set) => ({
  item: null,
  history: [],
  openItem: (item, push = false) => set((s) => ({ item, history: item && push && s.item ? [...s.history, s.item].slice(-20) : item ? s.history : [] })),
  back: () => set((s) => ({ item: s.history[s.history.length - 1] ?? null, history: s.history.slice(0, -1) })),
  firing: {},
  feed: [],
  selected: null,
  ready: false,
  setFiring: (firing) => set({ firing }),
  log: (region, text, tone) => set((s) => ({ feed: [{ id: ++seq, at: Date.now(), region, text, tone }, ...s.feed].slice(0, 40) })),
  select: (selected) => set({ selected }),
  setReady: (ready) => set({ ready }),
}));
