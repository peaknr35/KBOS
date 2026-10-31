// The KBOS brain: each anatomical region IS a KBOS subsystem. Real events fire real regions.
// Coordinates: x = left/right, y = up, z = front(+)/back(−). The cerebrum fits in roughly x ±0.95, y −0.45..0.85, z ±1.1.
import type { RunEvent } from "../lib/types";

export type RegionId =
  | "occipital" | "thalamus" | "hippocampus" | "temporal" | "parietal" | "prefrontal"
  | "broca" | "cingulate" | "motor" | "cerebellum" | "brainstem" | "basal_ganglia";

export interface Region {
  id: RegionId;
  name: string; // anatomical
  role: string; // what it is in KBOS
  does: string;
  color: string;
  center: [number, number, number];
  mirrored?: boolean; // exists in both hemispheres
  route: string; // screen it opens
}

export const REGIONS: Region[] = [
  { id: "prefrontal", name: "Prefrontal cortex", role: "Director", does: "Turns goals into specs, plans the work on the shared board, waits for your approval.", color: "#a78bfa", center: [0, 0.32, 0.92], route: "/research" },
  { id: "motor", name: "Motor cortex", role: "Tools", does: "Acts in the world: calendar, code sandbox, HTML artifacts, exports.", color: "#f472b6", center: [0, 0.78, 0.18], route: "/agents" },
  { id: "parietal", name: "Parietal lobe", role: "Researchers", does: "Gathers evidence — searches your notes and the web, reads pages.", color: "#fb923c", center: [0, 0.62, -0.55], route: "/workers" },
  { id: "occipital", name: "Occipital lobe", role: "Input", does: "Perceives: your questions, uploads, Obsidian, Notion, WhatsApp.", color: "#22d3ee", center: [0, 0.18, -1.0], route: "/knowledge" },
  { id: "temporal", name: "Temporal lobes", role: "Knowledge", does: "Your documents and notes — searched with BM25 + RRF, cited as [S#].", color: "#facc15", center: [0.72, -0.12, 0.05], mirrored: true, route: "/knowledge" },
  { id: "hippocampus", name: "Hippocampus", role: "Memory", does: "Decides what's worth keeping, recalls it, keeps provenance.", color: "#34d399", center: [0.32, -0.2, -0.12], mirrored: true, route: "/memory" },
  { id: "broca", name: "Broca's area", role: "Writer", does: "Language: streams answers and writes reports from admitted evidence.", color: "#e879f9", center: [-0.62, 0.06, 0.55], route: "/" },
  { id: "cingulate", name: "Anterior cingulate", role: "Verifier", does: "Error detection: checks every citation and requirement.", color: "#f87171", center: [0, 0.4, 0.3], route: "/evals" },
  { id: "basal_ganglia", name: "Basal ganglia", role: "Judge (Jev)", does: "Go / no-go decisions in milliseconds: what to remember, which passages to keep, whether a citation holds, what a request needs. Calibrated probabilities; code acts on thresholds.", color: "#2dd4bf", center: [0.24, 0.06, 0.12], mirrored: true, route: "/agents" },
  { id: "thalamus", name: "Thalamus", role: "Context compiler", does: "Relays only what each step needs — bounded manifests, no shared chat.", color: "#60a5fa", center: [0, 0.04, -0.08], route: "/compare" },
  { id: "cerebellum", name: "Cerebellum", role: "Workers", does: "Coordination & timing: task leases, heartbeats, retries, recovery.", color: "#a3e635", center: [0, -0.52, -0.78], route: "/workers" },
  { id: "brainstem", name: "Brainstem", role: "Models", does: "Life support: model providers, tokens, the server itself.", color: "#fbbf24", center: [0, -0.78, -0.3], route: "/settings" },
];

export const REGION = Object.fromEntries(REGIONS.map((r) => [r.id, r])) as Record<RegionId, Region>;

// Nerve pathways the signals travel along.
export const PATHWAYS: [RegionId, RegionId][] = [
  ["occipital", "thalamus"], ["thalamus", "hippocampus"], ["thalamus", "temporal"], ["thalamus", "prefrontal"],
  ["thalamus", "broca"], ["hippocampus", "temporal"], ["hippocampus", "prefrontal"], ["temporal", "broca"],
  ["prefrontal", "parietal"], ["parietal", "temporal"], ["parietal", "occipital"], ["broca", "cingulate"],
  ["cingulate", "prefrontal"], ["prefrontal", "motor"], ["motor", "cerebellum"], ["cerebellum", "brainstem"],
  ["brainstem", "thalamus"], ["cerebellum", "parietal"],
  ["thalamus", "basal_ganglia"], ["basal_ganglia", "hippocampus"], ["basal_ganglia", "temporal"], ["basal_ganglia", "cingulate"],
  ["basal_ganglia", "prefrontal"],
];

/** One thing the brain should do. Every action is caused by a real event — nothing moves on its own. */
export type BrainAction =
  | { kind: "fire"; region: RegionId; amount: number }
  | { kind: "signal"; from: RegionId; to: RegionId; count?: number; color?: string }
  | { kind: "tokens"; region: RegionId; tokensIn: number; tokensOut: number } // a model call: context in, generation out
  | { kind: "pulse"; color?: string }
  | { kind: "alert"; region: RegionId }
  | { kind: "seed"; id: string }                                             // a child brain did something (M40)
  | { kind: "nerve"; a: string; b: string };                                // one piece of work touched two child brains (M41)

export const TOKEN_IN_COLOR = "#7dd3fc"; // context fed into a model
export const TOKEN_OUT_COLOR = "#f0abfc"; // tokens the model generated

/** What one lit neuron stands for in each region (1 neuron = 1 of these). */
export const UNITS: Record<RegionId, string> = {
  temporal: "wiki pages & docs", hippocampus: "memories", occipital: "inputs", prefrontal: "runs", parietal: "sources gathered",
  broca: "answers & reports", cingulate: "checks", motor: "tool actions", cerebellum: "tasks & jobs done", thalamus: "context packets",
  brainstem: "model calls (24h)", basal_ganglia: "judge decisions",
};

export function regionCounts(s: {
  passages: number; memories: number; documents: number; wiki_pages?: number; conversations: number; runs: number; cards?: number; sources_gathered: number;
  messages: number; artifacts: number; verifications: number; eval_results: number; tool_calls: number; tasks_done: number;
  manifests: number; model_calls_24h: number; judge_calls: number;
}): Record<RegionId, number> {
  return {
    temporal: (s.wiki_pages ?? 0) + s.documents, hippocampus: s.memories, occipital: s.documents + s.conversations, prefrontal: s.runs + (s.cards ?? 0),
    parietal: s.sources_gathered, broca: Math.ceil(s.messages / 2) + s.artifacts, cingulate: s.verifications + s.eval_results,
    motor: s.tool_calls, cerebellum: s.tasks_done, thalamus: s.manifests, brainstem: s.model_calls_24h, basal_ganglia: s.judge_calls,
  };
}

const ROLE_REGION: Record<string, RegionId> = { director: "prefrontal", researcher: "parietal", writer: "broca", verifier: "cingulate", judge: "basal_ganglia", tools: "motor" };

const fire = (region: RegionId, amount = 0.35): BrainAction => ({ kind: "fire", region, amount });
const sig = (from: RegionId, to: RegionId, count = 3, color?: string): BrainAction => ({ kind: "signal", from, to, count, color });

/** Map a server event (run or system) to brain activity. */
export function eventToActions(e: RunEvent): BrainAction[] {
  const role = (e.data?.role as string) || "";
  const home = ROLE_REGION[role] || "prefrontal";
  const msg = (e.message || "").toLowerCase();
  switch (e.type) {
    case "memory":
      return [sig("thalamus", "hippocampus", 5), fire("hippocampus", 0.7)];
    case "sleep":       // consolidation replays memories through the hippocampus and wires them together
      return [sig("hippocampus", "temporal", 6), sig("temporal", "hippocampus", 6), fire("hippocampus", 0.8), { kind: "pulse", color: "#34d399" }];
    case "insight":
      return [sig("hippocampus", "prefrontal", 3), fire("prefrontal", 0.4)];
    case "claims":
      return [sig("hippocampus", "cingulate", 3), fire("cingulate", 0.4), fire("hippocampus", 0.3)];
    case "job": {
      // the cerebellum keeps time: job slots, heartbeats, taking turns
      const st = e.data?.status, beat = st === "progress" ? fire("cerebellum", 0.15) : fire("cerebellum", 0.6);
      if (e.data?.kind === "wiki") return [sig("cerebellum", "broca", 1), sig("temporal", "broca", 2), fire("broca", 0.3), fire("temporal", 0.25), beat];
      return [sig("cerebellum", "occipital", 1), sig("occipital", "thalamus", 2), sig("thalamus", "temporal", 3), fire("occipital", 0.3), fire("temporal", 0.3), beat];
    }
    case "wiki":
      return [sig("temporal", "broca", 4), sig("broca", "temporal", 6), fire("temporal", 0.7), fire("broca", 0.4)];
    case "ingest":
      return [sig("occipital", "thalamus", 4), sig("thalamus", "temporal", 6), fire("temporal", 0.6), fire("occipital", 0.4)];
    case "stage":
      return [sig("thalamus", home, 4), fire(home, 0.6), fire("cerebellum", 0.3)];
    case "step":
      return [fire(home, 0.25), fire("thalamus", 0.1)];
    case "usage":
      if (role === "judge") return [sig("thalamus", "basal_ganglia", 2, TOKEN_IN_COLOR), fire("basal_ganglia", 0.7)];
      {
        const out: BrainAction[] = [{ kind: "tokens", region: home, tokensIn: e.data?.tokens_in ?? e.data?.tokens ?? 0, tokensOut: e.data?.tokens_out ?? 0 }, fire("brainstem", 0.35)];
        const ctx = e.data?.context; // the bounded context packet this answer was given
        if (ctx) out.push(sig("thalamus", home, 4), fire("thalamus", 0.5));
        if (ctx?.evidence_sent) out.push(sig("parietal", "thalamus", Math.min(8, ctx.evidence_sent)), fire("parietal", Math.min(0.8, 0.2 + ctx.evidence_sent * 0.05)));
        return out;
      }
    case "context":
      return [fire("thalamus", 0.4), sig(home, "thalamus", 2)];
    case "board":       // the shared board: planning a card (prefrontal); an agent taking one starts motor work
      return e.data?.agent ? [sig("prefrontal", "motor", 4), fire("prefrontal", 0.5), fire("motor", 0.4), fire("cerebellum", 0.2)]
        : [sig("thalamus", "prefrontal", 3), fire("prefrontal", 0.45)];
    case "tool": {
      if (msg.startsWith("mcp:")) { // an outside AI (Claude Code, Cursor…) using KBOS over MCP
        const t = msg.slice(4);
        if (role !== "researcher") return [sig("thalamus", "motor", 5), fire("motor", 0.6)];
        const to: RegionId = /recall|today|handoff|questions/.test(t) ? "hippocampus" : /search|ask|wiki|answer/.test(t) ? "temporal" : "parietal";
        return [sig("occipital", "parietal", 3), sig("parietal", to, 4), fire("parietal", 0.55), fire(to, 0.35)];
      }
      if (msg.startsWith("kb_search")) return [sig(home, "temporal", 5), fire("temporal", 0.55)];
      if (msg.startsWith("web_search") || msg.startsWith("fetch_url")) return [sig(home, "occipital", 5), fire("occipital", 0.5), fire("parietal", 0.4)];
      if (msg.startsWith("recall_memory")) return [sig(home, "hippocampus", 4), fire("hippocampus", 0.5)];
      return [sig(home, "motor", 5), fire("motor", 0.6)];
    }
    case "source":
      return [sig(e.data?.kind === "web" ? "occipital" : "temporal", home, 2), fire(home, 0.2)];
    case "artifact":
      return [sig(home, "hippocampus", 3), fire("motor", 0.3), fire(home, 0.3)];
    case "question":
      return [{ kind: "alert", region: "prefrontal" }, fire("prefrontal", 0.8)];
    case "error":
      return [{ kind: "alert", region: "cingulate" }, fire("cingulate", 0.9)];
    case "done":
      return [{ kind: "pulse" }, sig("cingulate", "prefrontal", 6)];
    case "status":
      if (msg.includes("verification")) return [fire("cingulate", 0.5)];
      if (msg.includes("lease") || msg.includes("requeued")) return [fire("cerebellum", 0.6)];
      return [fire("cerebellum", 0.15)];
    default:
      return [fire("thalamus", 0.1)];
  }
}

/** Map a local chat status line (from /api/chat) to brain activity. */
export function chatStatusToActions(message: string): BrainAction[] {
  const m = message.toLowerCase();
  if (m.startsWith("judge")) return [sig("thalamus", "basal_ganglia", 3), fire("basal_ganglia", 0.6)];
  if (m.startsWith("recalling")) return [sig("occipital", "thalamus", 4), sig("thalamus", "hippocampus", 5), fire("hippocampus", 0.6)];
  if (m.startsWith("searching your notes")) return [sig("parietal", "temporal", 6), fire("temporal", 0.7), fire("parietal", 0.5)];
  if (m.startsWith("found")) return [sig("temporal", "parietal", 4), sig("parietal", "thalamus", 4), fire("parietal", 0.4), fire("thalamus", 0.4)];
  if (m.includes("searching the web")) return [sig("thalamus", "occipital", 5), fire("occipital", 0.6), fire("parietal", 0.4)];
  if (m.startsWith("writing answer")) return [sig("thalamus", "broca", 6), sig("brainstem", "broca", 3), fire("broca", 0.6), fire("brainstem", 0.4)];
  return [fire("thalamus", 0.2)];
}

/** Brain maturity from how much it knows — the NeuroLinked "stage" idea, driven by real data. */
export function stageOf(passages: number, memories: number, runs: number, learned = 0): { label: string; level: number } {
  const score = passages + memories * 5 + runs * 10 + learned * 2;   // learned = synapses + 2×insights + 3×lessons
  if (score < 25) return { label: "EMBRYONIC", level: 0.15 };
  if (score < 250) return { label: "JUVENILE", level: 0.4 };
  if (score < 1500) return { label: "ADOLESCENT", level: 0.7 };
  return { label: "MATURE", level: 1 };
}
