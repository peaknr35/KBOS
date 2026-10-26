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
  role: "director" | "researcher" | "writer" | "verifier";
  title: string;
  status: string;
  question?: string | null;
  error?: string | null;
  attempt: number;
  heartbeat_at?: string | null;
  updated_at: string;
  goal?: string;
  persona?: string;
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
