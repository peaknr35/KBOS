"""Settings loader: factory/config/settings.toml (or the example) + KBOS_<SECTION>__<KEY> env overrides.

Secrets are never stored here. Providers name the env var holding their key; `secret()` reads it.
"""

from __future__ import annotations

import os
import tomllib
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, PrivateAttr

# Every location lives in paths.py; ROOT is re-exported here for older imports (`from kbos.config import ROOT`).
from .paths import ENV_FILE, ROOT, SETTINGS_EXAMPLE, settings_file  # noqa: E402


class ServerCfg(BaseModel):
    mode: str = "personal"
    host: str = "127.0.0.1"
    port: int = 8787
    api_token_env: str = "KBOS_API_TOKEN"
    cors_origins: list[str] = Field(default_factory=list)
    allowed_hosts: list[str] = Field(default_factory=list)  # extra Host names (a tunnel domain); ["*"] turns the check off
    rate_per_min: int = 240          # requests per minute per caller (token or IP); 0 = no limit
    heavy_per_min: int = 20          # model-calling routes (chat, research, ask, grade, import) per caller per minute


class PrivacyCfg(BaseModel):
    level: str = "hybrid"
    mask_pii: str = "off"            # off | cloud | all: emails, phones, IBANs, cards, IDs become placeholders before a cloud (all: any) model
    # M54: route by kind of data. client and restricted data only ever reach a local model (unless the client opted in).
    default_class: str = "internal"  # what unlabeled data counts as: public | internal | client | restricted
    client_projects: list[str] = Field(default_factory=list)     # project names whose documents are client data
    client_connectors: list[str] = Field(default_factory=list)   # connector names whose data is client data
    cloud_ok_clients: list[str] = Field(default_factory=list)    # clients who signed the disclosure and opted in to cloud
    # M64: "local" means nothing leaves this computer. Name a connection here to keep it anyway (it's listed in the notice).
    local_allow: list[str] = Field(default_factory=list)        # telegram | whatsapp | google | calendar


class PathsCfg(BaseModel):
    data_dir: str = "data"


class ModelsCfg(BaseModel):
    default: str = "stub"
    # semantic memory (M11): "<provider>/<model>" using that provider's OpenAI-compatible /embeddings endpoint,
    # e.g. "ollama/nomic-embed-text" (free, local) or "openai/text-embedding-3-small". "" = keyword search only.
    embedding: str = ""
    embedding_dim: int = 256           # vectors are truncated + renormalized to this size (small and fast)
    cheap: str = ""                    # "<provider>/<model>" for easy questions (router), e.g. "anthropic/claude-haiku-5-5"
    router: str = "auto"               # auto = easy questions go to `cheap` (when set) · off = always the default
    fallback: str | list[str] = "auto"  # provider out of quota / missing a model / down → the next one (providers/health.py)
    # model context windows in tokens, keyed "provider/model" or "provider" (M67 context packs); unknown = 32k
    context_windows: dict[str, int] = Field(default_factory=dict)


class ProviderCfg(BaseModel):
    kind: str
    base_url: str = ""
    api_key_env: str = ""
    model: str = ""
    models: list[str] = Field(default_factory=list)
    local: bool = False
    context_window: int = 0            # tokens; 0 = unknown ([models] context_windows, then 32k)
    # USD per million tokens, keyed by model id. Missing = cost shown as unknown (0).
    prices: dict[str, list[float]] = Field(default_factory=dict)


class RoleCfg(BaseModel):
    """[roles.<role>] — which model a role uses, e.g. a strong director and cheap, fast researchers."""
    provider: str = ""                # "" = the run's provider → the persona's → models.default
    model: str = ""                   # "" = that provider's default model


class RuntimeCfg(BaseModel):
    max_parallel_tasks: int = 4
    max_workers: int = 4              # largest crew the director may plan for one run
    max_repairs: int = 1
    max_steps: int = 8
    lease_seconds: int = 60
    default_budget_tokens: int = 60000
    require_spec_approval: bool = True
    executor: str = "native"          # researcher tasks: native turn loop | "claude-code" (headless `claude -p`, see [claude_code])


class ClaudeCodeCfg(BaseModel):
    """Claude Code executor for researcher tasks (runtime/claude_code.py). Uses Claude Code's own login."""
    command: str = "claude"
    model: str = ""                   # "" = Claude Code's default model
    timeout_seconds: int = 900
    max_budget_usd: float = 0.0       # 0 = no per-task cap passed to Claude Code


class MemoryCfg(BaseModel):
    auto_accept: bool = True          # False = observed memories wait as "proposed" until you approve them
    trust_level: str = ""             # gated | review | auto (M57 trust ladder); "" = from auto_accept (true=auto, false=gated)
    observe: bool = True              # False = pause picking memories up from chat; "remember …" still works (M56)
    recency_decay: bool = False       # M59: rank recalled memories by relevance x freshness (half-life by kind) x helped/hurt
    confirm_after_days: int = 180     # M60: facts unconfirmed this long are asked about ("Still true?"); 0 = never ask
    recall_budget_tokens: int = 600
    recall_min_coverage: float = 0.34    # a keyword match must share this share of the request's key terms; none do → abstain
    llm_admission: str = "non_english"   # the rules only read English: other languages ask the cheap model ([wiki] provider) · "off"


class SyncSource(BaseModel):
    path: str
    collection: str | None = None    # None = auto (_archive/references folders → reference, the rest → main)


class KnowledgeCfg(BaseModel):
    chunk_chars: int = 1200
    evidence_budget_tokens: int = 2500
    min_coverage: float = 0.5        # share of the question's key terms the best passage must contain
    semantic_strong: float = 0.78    # cosine at which a semantic match alone counts as covering the question
    top_k: int = 6
    obsidian_vault: str = ""
    sync: list[SyncSource] = Field(default_factory=list)   # folders `kbos sync` re-imports (new/changed files only)
    sync_exclude: list[str] = Field(default_factory=list)  # folder names never entered during sync (games, apps…)
    project_containers: list[str] = Field(default_factory=list)  # extra folders that HOLD projects (labels = subfolder)
    # smart import (knowledge/planner.py): your docs always; code capped per project; other people's repos → reference docs
    code_budget_per_project: int = 300
    import_workers: int = 0           # processes that read files during big imports (0 = auto: up to 4)
    github_owners: list[str] = Field(default_factory=list)       # your GitHub user/orgs; other owners' clones = reference


class WebSearchCfg(BaseModel):
    backend: str = "none"
    searxng_url: str = ""
    tavily_key_env: str = "TAVILY_API_KEY"
    brave_key_env: str = "BRAVE_API_KEY"


class SandboxCfg(BaseModel):
    url: str = ""
    timeout_seconds: int = 20
    gateway_url: str = ""               # code mode (M51): how scripts in the sandbox reach KBOS, e.g. http://kbos:8787 in compose


class CalendarCfg(BaseModel):
    ics_feeds: list[str] = Field(default_factory=list)
    google_enabled: bool = False


class IntegrationsCfg(BaseModel):
    notion_token_env: str = "NOTION_TOKEN"
    notion_version: str = "2022-06-28"
    whatsapp_enabled: bool = False
    whatsapp_graph_version: str = "v23.0"
    whatsapp_token_env: str = "WHATSAPP_TOKEN"
    whatsapp_phone_number_id_env: str = "WHATSAPP_PHONE_NUMBER_ID"
    whatsapp_app_secret_env: str = "WHATSAPP_APP_SECRET"
    whatsapp_verify_token_env: str = "WHATSAPP_VERIFY_TOKEN"
    whatsapp_allowed_numbers: list[str] = Field(default_factory=list)
    google_client_id_env: str = "GOOGLE_CLIENT_ID"
    google_client_secret_env: str = "GOOGLE_CLIENT_SECRET"
    google_refresh_token_env: str = "GOOGLE_REFRESH_TOKEN"


class JudgeCfg(BaseModel):
    """Jev (TypeSafe) — the fast decision subagent. On only when its key is set and privacy allows."""
    enabled: bool = True
    base_url: str = "https://api.typesafe.ai/v1"
    model: str = "jev-latest"
    api_key_env: str = "TYPESAFE_API_KEY"
    timeout_seconds: float = 15.0
    price_per_mtok: float = 0.042      # input tokens only; output is free (docs.typesafe.ai/models)
    memory_gate: bool = True           # decide what's worth remembering
    evidence_filter: bool = True       # drop irrelevant / injected passages before the LLM sees them
    citation_check: bool = True        # verifier: does each cited passage support its claim?
    intent_routing: bool = True        # does this request need the web / a deep research run?
    interrupt: bool = True             # proactive: is a nudge worth saying now, or in the next digest?
    voice_ops: bool = True             # voice: what does this utterance do to the tasks in flight?


class WikiCfg(BaseModel):
    """The LLM-maintained wiki (Karpathy's "LLM Wiki" pattern): markdown pages compiled from your sources."""
    dir: str = "KB OS"                 # the vault folder the pages are written to (relative to the KBOS folder)
    provider: str = ""                 # "" = models.default
    model: str = ""                    # "" = that provider's default model
    source_budget_tokens: int = 6000   # how much of one source the compiler reads
    max_pages_per_ingest: int = 8      # entity/concept pages one source may create or update
    max_tokens: int = 16000            # output budget for one compile (a big source rewrites several pages)


class SleepCfg(BaseModel):
    """Sleep consolidation (neuro/sleep.py): synapses, tags, insights, claims while you're idle. Never edits memories."""
    enabled: bool = True
    idle_minutes: float = 10          # nothing happened for this long (and no job/task running)
    interval_minutes: float = 60      # at most once per hour, and only when memories changed
    use_llm: bool = True              # a cheap model writes up to 3 cited insights per cycle
    provider: str = ""                # "" = [wiki] provider → models.default
    model: str = ""                   # "" = [wiki] model


class ConnectorCfg(BaseModel):
    """Any MCP server as a KBOS connector (connectors/): its tools become `<name>_<tool>`, its data can sync into knowledge.
    Secrets are never written here: `headers` and `env_keys` name variables in .env."""
    name: str
    transport: str = "stdio"             # stdio | http
    command: str = ""                    # stdio
    args: list[str] = Field(default_factory=list)
    url: str = ""                        # http (streamable HTTP)
    headers: dict[str, str] = Field(default_factory=dict)   # {"Authorization": "Bearer ${NOTION_TOKEN}"}: ${NAME} from .env
    env_keys: list[str] = Field(default_factory=list)       # .env names handed to a stdio server
    enabled: bool = True
    local: bool | None = None            # None = stdio is local, http is not (privacy level 'local' turns non-local off)
    approval: str = "auto"               # auto = read-only tools run, others wait for you · all = every call waits
    desktop: bool = False
    needs_grant: bool = False            # M65: hidden unless you granted it for one job (money, banking, anything you'd regret)                # controls mouse/keyboard/apps: only with [computer] access = "full", every call approved
    description: str = ""
    sync_resources: list[str] = Field(default_factory=list)   # ["*"] or URI prefixes: read into knowledge on sync
    sync_tools: list[dict] = Field(default_factory=list)      # [{"tool": "open_deals", "args": {}, "title": "Open deals"}]
    tools: list[str] = Field(default_factory=list)            # allowlist: only these become worker tools (empty = all)
    read_only: list[str] = Field(default_factory=list)        # treat as read-only although the server doesn't say so (you vouch)
    preset: str = ""                     # "notebooklm" | "gmail" | "claude-code": synced by connectors/<preset>.py
    options: dict[str, Any] = Field(default_factory=dict)     # preset settings, e.g. gmail {"accounts": ["personal"]} (never a secret)

    @property
    def is_local(self) -> bool:
        if self.preset == "gmail":       # always on the network, whatever `local` says (privacy 'local' turns it off)
            return False
        return self.transport == "stdio" if self.local is None else self.local


class CacheCfg(BaseModel):
    answers_ttl_s: int = 900           # a repeated question within this window is answered from the cache; 0 = off
    preload_fts: bool = False          # read the whole full-text index into the OS cache at start (GBs; slow disks)


class AssistantCfg(BaseModel):
    """Who the assistant is when it speaks for an organisation (a company pilot). Empty = KBOS as itself."""
    name: str = ""                     # e.g. "Nova"
    organization: str = ""             # who it works for
    voice: str = ""                    # how it speaks, in one or two sentences
    topics: list[str] = Field(default_factory=list)            # stay on these; politely decline the rest
    never_recommend: list[str] = Field(default_factory=list)   # competitors: never recommend them (answers that do are flagged)
    extra_rules: list[str] = Field(default_factory=list)
    accent: str = ""                   # the dashboard's accent colour for this organisation, e.g. "#1d4ed8" ("" = KBOS blue)
    pitch: str = ""                    # one line the brain screen shows under the name ("" = none)
    standouts: list[str] = Field(default_factory=list)          # up to three short lines the brain screen lists under the pitch
    examples: list[str] = Field(default_factory=list)           # up to four try-it questions on the home screen ([] = KBOS's own)

    @property
    def active(self) -> bool:
        return bool(self.name or self.organization or self.voice or self.topics or self.never_recommend or self.extra_rules)


class ObservabilityCfg(BaseModel):
    log_file: bool = True              # data/logs/kbos.log: rotating JSON lines, redacted like the console
    keep_prompts_days: int = 0         # > 0: save the exact (redacted) prompt of every answer/run step for this many days


class BudgetCfg(BaseModel):
    """Daily cap on background model use (budget.py): runs, board cards, wiki build, sleep. 0 = no cap."""
    daily_usd: float = 0.0
    daily_tokens: int = 0
    hard_daily_usd: float = 0.0      # M54: past this, paid calls stop for chat too (they fall back to a local model). 0 = off


class ReviewCfg(BaseModel):
    """`kbos review` (review/, M54): an AI review of your diff that fails closed. Local by default: free and private."""
    provider: str = "ollama"
    model: str = ""                  # "" = the provider's default model
    max_diff_chars: int = 60000      # bigger diffs block: split them (big AI-written changes are where debt hides)
    timeout_s: int = 600


class ComputerCfg(BaseModel):
    """What KBOS may do on this computer (computer/). Every level is approval-gated beyond reading."""
    access: str = "read"                 # read | commands | full
    command_timeout: int = 60
    max_output: int = 8000


class PhoneCfg(BaseModel):
    """What KBOS may take from your iPhone and suggest back (phone/, M63). Shortcuts send it over your tailnet."""
    access: str = "capture"              # off | capture | sync | act


class BoardCfg(BaseModel):
    """The shared board (board/): Inbox → Next → Doing → Waiting → Done for people and agents."""
    default_agent: str = "researcher"   # persona that works an agent-ready card with no agent assignee
    agents_may_dispatch: bool = False   # an agent's board_add lands in Inbox; true lets it go straight to Next
    budget_tokens: int = 0              # 0 = [runtime] default_budget_tokens
    auto_draft: bool = True             # Next on a card missing questions / constraints / done-when: KBOS drafts them and starts


class CouncilCfg(BaseModel):
    """The council (runtime/council.py): seats argue a decision over three rounds; the Chair scores the verdict."""
    budget_tokens: int = 250000        # a full council: 5-7 seats x 3 rounds, plus the Chair
    quick_budget_tokens: int = 100000  # --quick: 4 seats x 2 rounds


class TeamsCfg(BaseModel):
    """Team templates (runtime/teams.py): saved swarms you launch by name or on a schedule."""
    max_workers: int = 8               # the largest crew a team may run (one-off runs keep [runtime] max_workers)
    schedules: bool = True             # false = scheduled teams never fire (the schedules stay saved)


class UpdatesCfg(BaseModel):
    """`kbos update` (cli/update.py). check = look for a newer version at most once a day (off: nothing leaves)."""
    check: bool = False
    source: str = ""                   # "" = this repo's git remote; or a folder / .zip of a newer KBOS


class LabCfg(BaseModel):
    """The adapter lab (lab/, M30): the ladder's last rung. Off until every eligibility check passes and you approve."""
    min_episodes: int = 200            # labelled answer episodes (👍 / 👎) before a dataset is worth building
    min_failures: int = 20             # behaviour failures (reasoning / retrieved_not_used) in the window that lessons haven't fixed
    window_days: int = 60
    base_model: str = "Qwen/Qwen2.5-3B-Instruct"   # Hugging Face id the adapter is trained on (fits 6 GB with QLoRA)
    ollama_base: str = "qwen2.5:3b"    # the same model in Ollama, which serves base + adapter
    train_python: str = ""             # python of a separate training env you install (Unsloth / Axolotl); KBOS never installs CUDA
    max_hours: float = 3.0
    lora_r: int = 16
    seq_len: int = 1024
    holdout_share: float = 0.15
    val_share: float = 0.1


class NotebookLMCfg(BaseModel):
    """NotebookLM as a connector (connectors/notebooklm.py, M28). You install notebooklm-mcp-cli and run `nlm login`."""
    max_sources: int = 200             # per sync, across all notebooks (NotebookLM rate-limits)
    pace_s: float = 0.5                # pause between source reads
    studio_timeout_s: int = 900        # how long a Studio item may take to generate
    studio_poll_s: float = 10.0


class LoopCfg(BaseModel):
    """The KBOS Loop (runtime/loop.py): a builder drafts, a different model judges it out of 100, repeat until it passes."""
    builder: str = "cheap"             # cheap | default | provider/model
    judge: str = "default"             # never the same model as the builder
    pass_score: int = 85
    max_rounds: int = 4
    budget_tokens: int = 150000


class LessonsCfg(BaseModel):
    """Saved lessons (memory/lessons.py): your corrections become standing rules for the agents they apply to."""
    enabled: bool = True
    max_in_prompt: int = 12            # active lessons per call (best match first)
    max_chars: int = 1500
    propose_after: int = 3             # the same issue in this many runs → KBOS proposes a lesson (you approve it)


class SmallModelsCfg(BaseModel):
    """Narrow decisions moved to a small local model (M52), only after `kbos lab promote` proved it beats the rules on
    your own labelled decisions. "" = the rules (knowledge/intent.py)."""
    intent: str = ""                    # "provider/model", e.g. "ollama/qwen2.5:3b"


class BrainsCfg(BaseModel):
    """A brain of brains (brains/, M40–M41). Every folder is a brain built like the big one; this is its one option:
    background thinking. Off by default: brains then react only to real events and the nightly sleep."""
    reflect: bool = False               # each interval, the most active brain writes one sourced "thought" (insight)
    reflect_every_min: int = 60
    daily_cap: int = 12                 # thoughts per day at most
    provider: str = ""                  # a LOCAL provider (ollama, stub); "" = the default model if it's local. Never cloud


class VocabularyCfg(BaseModel):
    """The business vocabulary (vocab/, M31): official terms with synonyms, per scope; imports get tagged with them."""
    enabled: bool = True
    tag_on_import: bool = True         # tag each imported document with the active terms it names (code only, no model)
    propose_terms: bool = True         # names KBOS meets often but can't place go to the review queue as proposed terms
    max_proposals_per_doc: int = 5
    infer_budget_tokens: int = 700     # `kbos vocab tag --infer`: the glossary subset shown to the model, never all of it
    search_synonyms: bool = True       # a question that uses a synonym also searches for the official term


class DailyLogCfg(BaseModel):
    """The Agent Daily Log (memory/daily_log.py): one note per day in your vault, built from what happened."""
    enabled: bool = True
    at: str = "23:30"                  # local time it's written to the vault's daily/ (again on demand: kbos log today)


class RemoteCfg(BaseModel):
    """Pocket Mission Control (cli/remote.py): reach KBOS from your phone over your private Tailscale network."""
    trust_tailnet: bool = False        # set by `kbos remote tailscale`; only the remote listener trusts it
    tailnet_host: str = ""             # e.g. my-pc.tail1234.ts.net
    owner_login: str = ""              # your Tailscale login; only it counts as you
    port: int = 8789                   # the local listener `tailscale serve` points at (127.0.0.1 only)


class NotifyCfg(BaseModel):
    """Alerts on your phone (notify/): the Inbox, finished runs and failures, through your Telegram bot."""
    telegram: str = "auto"             # auto = on when the bot token + chat are in .env · on · off
    chat: str = ""                     # "" = TELEGRAM_CHANNEL_ID
    quiet: str = ""                    # e.g. "23:00-07:00": hold alerts (they're sent when quiet hours end)
    finished: bool = True              # also tell me when a team, loop or run finishes


class ObserverCfg(BaseModel):
    """The session observer (observer/, M67): watches a Claude Code session for a change of topic or a loop and prepares
    one short offer. Starts log-only: it prints nothing until `kbos observer speak` (50 labelled offers, 70% useful)."""
    on: bool = False
    interval_s: int = 10                # how often the background loop reads new turns
    idle_minutes: int = 30              # a session with no prompt for this long is no longer watched
    drift: float = 0.55                 # cosine to the session's topic below this = a new topic
    stall: float = 0.90                 # the last `stall_turns` prompts this alike = going in circles
    stall_turns: int = 3
    cooldown_turns: int = 3             # turns between two prepared offers
    floor: float = 0.45                 # an offer below this confidence is never shown
    max_offers: int = 5                 # per session
    min_gap: int = 4                    # turns between two shown offers
    ttl_turns: int = 2                  # an offer older than this (turns or seconds) is dropped, never shown late
    ttl_s: int = 600
    max_tokens: int = 120               # the whole offer block


class ProactiveCfg(BaseModel):
    """KBOS speaks up on its own (proactive/, M47): promises coming due, work waiting on you, meeting prep, patterns."""
    on: bool = True
    mode: str = "few"                   # few = at most max_per_day between digests · digests = only urgent ones between · all
    max_per_day: int = 5
    morning: str = "08:00"              # digests: what waited, bundled; "" = no digest at that time
    evening: str = "18:00"
    lead_min: int = 30                  # meeting prep this many minutes before an event
    act: str = "local"                  # local = free local work (meeting prep) runs by itself; ask = everything waits for a tap
    route: str = "urgent_out"           # urgent_out = home always, urgent also Telegram + browser · everywhere · per_kind
    channels: dict[str, list[str]] = Field(default_factory=dict)   # per_kind: {"promise": ["home", "telegram"], ...}
    expire_days: int = 7                # an unanswered nudge goes quiet after this


class VoiceCfg(BaseModel):
    """Talk to KBOS (voice/, M48): local speech by default, the task ledger, Telegram voice notes and a wake word."""
    on: bool = True
    engine: str = "local"               # local = faster-whisper + Kokoro on this PC · gemini_live = cloud realtime (voice/live.py)
    stt_model: str = "small"            # faster-whisper size: tiny | base | small | medium (bigger = better, slower)
    tts_voice: str = "af_heart"         # a Kokoro voice id (an original voice, never a copied one)
    language: str = "en"
    keep_audio: bool = False            # store what you said as audio files (off: only the transcript is kept)
    speak_max_chars: int = 700          # longer answers are spoken up to here; the screen shows all of it
    telegram: bool = True               # accept voice notes from your own Telegram chat
    nudges_aloud: bool = False          # also send urgent nudges (M47) as voice notes
    wake_phrase: str = "hey_jarvis"     # kbos listen: an openWakeWord model name or a path to your own .onnx
    live_model: str = "gemini-3.8-live" # gemini_live: the Live API model (ai.google.dev/gemini-api/docs/models)
    live_key_env: str = "GEMINI_API_KEY"  # gemini_live: the .env name of your key (never stored anywhere else)
    live_voice: str = ""                # gemini_live: a prebuilt voice name; "" = the model's default
    live_max_minutes: int = 10          # gemini_live: one session ends after this (or sooner when the budget runs low)


class Settings(BaseModel):
    _source: Path | None = PrivateAttr(default=None)   # the settings.toml these came from (None: example, tests, demos)
    server: ServerCfg = Field(default_factory=ServerCfg)
    privacy: PrivacyCfg = Field(default_factory=PrivacyCfg)
    paths: PathsCfg = Field(default_factory=PathsCfg)
    models: ModelsCfg = Field(default_factory=ModelsCfg)
    providers: dict[str, ProviderCfg] = Field(default_factory=lambda: {"stub": ProviderCfg(kind="stub", model="stub-1", local=True)})
    runtime: RuntimeCfg = Field(default_factory=RuntimeCfg)
    claude_code: ClaudeCodeCfg = Field(default_factory=ClaudeCodeCfg)
    memory: MemoryCfg = Field(default_factory=MemoryCfg)
    knowledge: KnowledgeCfg = Field(default_factory=KnowledgeCfg)
    web_search: WebSearchCfg = Field(default_factory=WebSearchCfg)
    sandbox: SandboxCfg = Field(default_factory=SandboxCfg)
    calendar: CalendarCfg = Field(default_factory=CalendarCfg)
    integrations: IntegrationsCfg = Field(default_factory=IntegrationsCfg)
    judge: JudgeCfg = Field(default_factory=JudgeCfg)
    wiki: WikiCfg = Field(default_factory=WikiCfg)
    sleep: SleepCfg = Field(default_factory=SleepCfg)
    board: BoardCfg = Field(default_factory=BoardCfg)
    council: CouncilCfg = Field(default_factory=CouncilCfg)
    teams: TeamsCfg = Field(default_factory=TeamsCfg)
    updates: UpdatesCfg = Field(default_factory=UpdatesCfg)
    loop: LoopCfg = Field(default_factory=LoopCfg)
    notebooklm: NotebookLMCfg = Field(default_factory=NotebookLMCfg)
    lab: LabCfg = Field(default_factory=LabCfg)
    lessons: LessonsCfg = Field(default_factory=LessonsCfg)
    vocabulary: VocabularyCfg = Field(default_factory=VocabularyCfg)
    brains: BrainsCfg = Field(default_factory=BrainsCfg)
    small_models: SmallModelsCfg = Field(default_factory=SmallModelsCfg)
    daily_log: DailyLogCfg = Field(default_factory=DailyLogCfg)
    remote: RemoteCfg = Field(default_factory=RemoteCfg)
    notify: NotifyCfg = Field(default_factory=NotifyCfg)
    proactive: ProactiveCfg = Field(default_factory=ProactiveCfg)
    observer: ObserverCfg = Field(default_factory=ObserverCfg)
    voice: VoiceCfg = Field(default_factory=VoiceCfg)
    computer: ComputerCfg = Field(default_factory=ComputerCfg)
    phone: PhoneCfg = Field(default_factory=PhoneCfg)
    budget: BudgetCfg = Field(default_factory=BudgetCfg)
    review: ReviewCfg = Field(default_factory=ReviewCfg)
    cache: CacheCfg = Field(default_factory=CacheCfg)
    assistant: AssistantCfg = Field(default_factory=AssistantCfg)
    observability: ObservabilityCfg = Field(default_factory=ObservabilityCfg)
    connectors: list[ConnectorCfg] = Field(default_factory=list)   # hand-written ones; `kbos connect` keeps data/connectors.json
    roles: dict[str, RoleCfg] = Field(default_factory=dict)
    # [routes] shape = "provider/model": which model owns a task shape (a team seat's `shape:`), M67. A seat's own model
    # still wins; a route beats [roles.<role>].
    routes: dict[str, str] = Field(default_factory=dict)

    # ---- derived helpers -------------------------------------------------
    @property
    def public(self) -> bool:
        return self.server.mode == "public"

    @property
    def data_dir(self) -> Path:
        p = Path(self.paths.data_dir)
        return p if p.is_absolute() else ROOT / p

    @property
    def wiki_dir(self) -> Path:
        p = Path(self.wiki.dir)
        return p if p.is_absolute() else ROOT / p

    @property
    def db_path(self) -> Path:
        return self.data_dir / "kbos.sqlite"

    @property
    def observer_dir(self) -> Path:
        return self.data_dir / "observer"       # offer cache, session state, soak.jsonl, KILL / SPEAK switches (M67)

    @property
    def plan_cache_dir(self) -> Path:
        return self.data_dir / "plan-cache"     # one JSON per sync folder: folder listings, so re-plans skip unchanged folders

    @property
    def specialists_dir(self) -> Path:
        return self.data_dir / "specialists"    # specialists you imported (kbos agents import); private, never committed

    @property
    def council_dir(self) -> Path:
        return self.data_dir / "council"        # your council roster and private named lenses

    @property
    def setup_dir(self) -> Path:
        return self.data_dir / "setup"          # answers.yaml from the setup interview (M55, kbos install)

    @property
    def next_yes_dir(self) -> Path:
        return self.data_dir / "next-yes"       # your proof folder: claims, evidence, pitches (M55, kbos pitch)

    @property
    def playbooks_dir(self) -> Path:
        return self.data_dir / "playbooks"      # your troubleshooting playbooks (M58, kbos troubleshoot)

    @property
    def icm_dir(self) -> Path:
        return self.data_dir / "icm"              # the ICM map of each ingested folder, and its move plans (M75)

    @property
    def workspaces_file(self) -> Path:
        return self.data_dir / "workspaces.json"   # project folders registered with KBOS (M73 part 7, kbos workspace)

    @property
    def inbox_sessions_dir(self) -> Path:
        return self.data_dir / "inbox" / "sessions"   # saved session excerpts waiting to be processed (M73 part 4)

    @property
    def email_rules_file(self) -> Path:
        return self.data_dir / "email-rules.json"   # how you sort senders, learned from your corrections (M73 part 6)

    @property
    def drafts_dir(self) -> Path:
        return self.data_dir / "drafts"           # reply drafts KBOS wrote; never sent, you copy them (M73 part 6)

    @property
    def summary_dir(self) -> Path:
        return self.data_dir / "summary"          # the owner summary, its snapshots and held edits (M73 part 5)

    @property
    def teams_dir(self) -> Path:
        return self.data_dir / "teams"          # your own team templates and schedules (override shipped ones by key)

    def provider_allowed(self, name: str, data_class: str = "internal") -> bool:
        """Privacy level first, then the kind of data (M54): client and restricted data reach local models only."""
        cfg = self.providers.get(name)
        if cfg is None:
            return False
        if cfg.local:
            return True
        return self.privacy.level != "local" and data_class not in ("client", "restricted")

    @property
    def web_allowed(self) -> bool:
        return self.privacy.level != "local" and self.web_search.backend != "none"


def save_section(path, section: str, values: dict, comment: str = "") -> None:
    """Set keys in one [section] of settings.toml (adds the section, or replaces just those keys), keeping the rest."""
    import json as _json
    import re as _re
    from pathlib import Path as _Path
    path = _Path(path)
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    m = _re.search(rf"(?ms)^\[{_re.escape(section)}\]\s*$(.*?)(?=^\[|\Z)", text)
    body = m.group(1) if m else "\n"
    for k, v in values.items():
        line = f"{k} = {_json.dumps(v)}"
        if _re.search(rf"(?m)^{k}\s*=", body):
            body = _re.sub(rf"(?m)^{k}\s*=.*$", lambda _m, line=line: line, body, count=1)
        else:
            body = body.rstrip("\n") + f"\n{line}\n"
    if m:
        text = text[:m.start(1)] + body + ("" if body.endswith("\n") else "\n") + text[m.end(1):]
    else:
        text = text.rstrip("\n") + f"\n\n[{section}]\n" + (f"# {comment}\n" if comment else "") + body.lstrip("\n")
    path.write_text(text, encoding="utf-8")


_env_file = {"mtime": None, "keys": set()}    # .env as last applied: its modified time and the keys it set


def refresh_env() -> None:
    """Apply .env to the environment again whenever the file changed, so a key you add (a plugin's, a provider's,
    Telegram's) works without restarting KBOS. A variable set in the shell still wins, as it does at startup; a key
    removed from .env is removed again."""
    if os.environ.get("KBOS_NO_DOTENV") == "1":   # tests set this so the owner's real keys are never loaded
        return
    try:
        mtime = ENV_FILE.stat().st_mtime
    except OSError:
        return
    if mtime == _env_file["mtime"]:
        return
    from dotenv import dotenv_values
    values = {k: v for k, v in dotenv_values(ENV_FILE).items() if v is not None}
    for key, value in values.items():
        if key in os.environ and key not in _env_file["keys"]:
            continue                                  # set by the shell, not by .env
        os.environ[key] = value
        _env_file["keys"].add(key)
    for key in _env_file["keys"] - set(values):
        os.environ.pop(key, None)
    _env_file["keys"] &= set(values)
    _env_file["mtime"] = mtime


def secret(env_name: str) -> str:
    """Read a secret by env-var name. Returns '' when unset. Never log the result."""
    refresh_env()
    return os.environ.get(env_name, "").strip() if env_name else ""


def _apply_env_overrides(data: dict[str, Any]) -> None:
    for key, value in os.environ.items():
        if not key.startswith("KBOS_") or "__" not in key:
            continue
        *path, field = key[5:].lower().split("__")
        target = data
        for part in path:  # KBOS_PROVIDERS__OLLAMA__BASE_URL -> data["providers"]["ollama"]["base_url"]
            target = target.setdefault(part, {})
            if not isinstance(target, dict):
                break
        else:
            target[field] = _coerce(value)


def _coerce(value: str) -> Any:
    low = value.lower()
    if low in ("true", "false"):
        return low == "true"
    try:
        return int(value)
    except ValueError:
        pass
    if value.startswith("["):
        return [v.strip().strip('"') for v in value.strip("[]").split(",") if v.strip()]
    return value


def load_settings(path: Path | None = None) -> Settings:
    refresh_env()                                 # .env into the environment (skipped under KBOS_NO_DOTENV=1)
    if path is None:
        env_path = os.environ.get("KBOS_SETTINGS")
        candidates = [Path(env_path)] if env_path else [settings_file(), SETTINGS_EXAMPLE]
        path = next((p for p in candidates if p.exists()), None)
    data: dict[str, Any] = {}
    if path is not None:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    _apply_env_overrides(data)
    s = Settings.model_validate(data)
    if path is not None and path != SETTINGS_EXAMPLE:
        s._source = path
    return s


@lru_cache
def get_settings() -> Settings:
    return load_settings()
