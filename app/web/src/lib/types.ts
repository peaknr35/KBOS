// Mirrors contracts/*.schema.json and API responses. Change a contract → change it here too.

export type Stage = "planning" | "researching" | "writing" | "verifying" | "final_report";
export type RunStatus = "queued" | "running" | "blocked" | "awaiting_input" | "done" | "failed" | "canceled";

export interface ProviderInfo {
  name: string;
  kind: string;
  model: string;
  models: string[];
  local: boolean;
  allowed: boolean;
  configured: boolean;
  needs_key: boolean;
}

export interface AppConfig {
  mode: "personal" | "public";
  privacy: "local" | "hybrid" | "cloud";
  default_provider: string;
  providers: ProviderInfo[];
  web_search: boolean;
  require_spec_approval: boolean;
  privacy_notice?: string;          // what leaves this computer, in plain words (M60)
  brand?: { name: string; organization: string; accent: string; pitch?: string; standouts?: string[]; examples?: string[] };   // [assistant]: a client's name and colour ("" = KBOS)
}

export interface EvidenceItem {
  id: string;
  kind: "note" | "web" | "memory" | string;
  title: string;
  location: string;
  date: string;
  passage: string;
  heading?: string;
  flagged?: boolean;
  collection?: "main" | "reference" | "wiki";
  project?: string; // project folder label set at import
}

export interface MemoryDecision {
  action: "accept" | "propose" | "reject" | "duplicate" | "conflict";
  memory_id: string | null;
  kind: string;
  content: string;
  reason: string;
}

export interface Usage {
  provider: string;
  model: string;
  tokens_in: number;
  tokens_out: number;
  latency_ms: number;
  cost_usd: number;
}

export interface RunEvent {
  id?: number;
  run_id?: string;
  task_id?: string | null;
  type: string;
  stage?: Stage | null;
  message: string;
  data: Record<string, any>;
  created_at?: string;
}

export interface Task {
  id: string;
  run_id: string;
  role: "director" | "researcher" | "coder" | "analyst" | "writer" | "verifier" | "council" | "loop";
  title: string;
  status: string;
  question?: string | null;
  error?: string | null;
  attempt: number;
  heartbeat_at?: string | null;
  updated_at: string;
  goal?: string;
  persona?: string;
  kind?: string;
  specialist?: string;
  routed?: string | null;
  outputs?: string[];
  last_event?: { message: string; type: string; created_at: string } | null;
}

export interface Artifact {
  id: string;
  kind: string;
  title: string;
  mime: string;
  path: string;
  created_at: string;
}

export interface Run {
  id: string;
  goal: string;
  spec: string;
  status: RunStatus;
  stage: Stage;
  persona: string;
  provider: string;
  model: string;
  tokens_used: number;
  budget_tokens: number;
  cost_usd: number;
  repairs: number;
  error?: string | null;
  created_at: string;
  finished_at?: string | null;
  tasks?: Task[];
  artifacts?: Artifact[];
  approvals?: { id: string; kind: string; decision: string | null; request: any }[];
  report?: { title: string; markdown: string; html_artifact_id?: string | null } | null;
}

export interface Memory {
  id: string;
  kind: string;
  content: string;
  status: string;
  confidence: number;
  pinned: number;
  supersedes?: string | null;
  created_at: string;
  updated_at: string;
  trust?: "high" | "medium" | "low";   // who wrote it: you / KBOS & lessons / AI workers & documents
  tags?: string;                        // auto-tags from sleep
  sources?: { source_type: string; source_id: string; excerpt: string; created_at: string }[];
  lineage?: string[];
}

export interface Persona {
  name: string;
  role: string;
  description: string;
  provider: string;
  model: string;
  retrieval_profile: "answer" | "act";
  allowed_tools: string[];
  max_steps: number;
  instructions: string;
  builtin: boolean;
}

// ---- shared board (/api/board) ----
export interface BoardPerson { id: string; name: string; kind: "human" | "agent"; role: "owner" | "member" | "viewer"; persona: string }
export interface BoardComment { id: string; kind: "comment" | "status" | "result" | "system"; body: string; created_at: string; author: string | null; author_kind: string | null }
export interface BoardCard {
  id: string;
  title: string;
  brief: string;
  done_when: string;
  status: "inbox" | "next" | "doing" | "waiting" | "done";
  labels: string[];
  assignee_id: string | null;
  assignee: string | null;
  assignee_kind: string | null;
  run_id: string | null;
  run_status: string | null;
  deliverable: string;
  rubrics: string[];
  project: string;
  origin: string;
  decision_id: string | null;
  memory_id: string | null;
  comment_count: number;
  updated_at: string;
  depends_on: string[];          // M42: card ids this one waits for
  complexity: number | null;     // M42: 1-10 from the spec's task list
  spec_id: string | null;
  comments?: BoardComment[];
}
export interface BoardData { statuses: string[]; deliverables: string[]; rubrics: string[]; cards: BoardCard[]; people: BoardPerson[]; waiting_on_you: number }
export interface BoardContext {
  query: string; project: string;
  notes: { title: string; location: string; project: string; snippet: string; document_id: string }[];
  wiki: { title: string; document_id: string }[];
  memories: { id: string; kind: string; content: string }[];
  decisions: { id: string; title: string; conclusion: string; status: string; review_on: string | null }[];
  cards: { id: string; title: string; status: string }[];
  runs: { id: string; goal: string; status: string }[];
}
