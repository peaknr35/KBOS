"""Settings loader: factory/config/settings.toml (or the example) + KBOS_<SECTION>__<KEY> env overrides.

Secrets are never stored here. Providers name the env var holding their key; `secret()` reads it.
"""

from __future__ import annotations

import os
import tomllib
from functools import lru_cache
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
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


class PrivacyCfg(BaseModel):
    level: str = "hybrid"


class PathsCfg(BaseModel):
    data_dir: str = "data"


class ModelsCfg(BaseModel):
    default: str = "stub"
    # semantic memory (M11): "<provider>/<model>" using that provider's OpenAI-compatible /embeddings endpoint,
    # e.g. "ollama/nomic-embed-text" (free, local) or "openai/text-embedding-3-small". "" = keyword search only.
    embedding: str = ""
    embedding_dim: int = 256           # vectors are truncated + renormalized to this size (small and fast)


class ProviderCfg(BaseModel):
    kind: str
    base_url: str = ""
    api_key_env: str = ""
    model: str = ""
    models: list[str] = Field(default_factory=list)
    local: bool = False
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
    recall_budget_tokens: int = 600


class SyncSource(BaseModel):
    path: str
    collection: str | None = None    # None = auto (_archive/references folders → reference, the rest → main)


class KnowledgeCfg(BaseModel):
    chunk_chars: int = 1200
    evidence_budget_tokens: int = 2500
    min_coverage: float = 0.5        # share of the question's key terms the best passage must contain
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
    desktop: bool = False                # controls mouse/keyboard/apps: only with [computer] access = "full", every call approved
    description: str = ""
    sync_resources: list[str] = Field(default_factory=list)   # ["*"] or URI prefixes: read into knowledge on sync
    sync_tools: list[dict] = Field(default_factory=list)      # [{"tool": "open_deals", "args": {}, "title": "Open deals"}]

    @property
    def is_local(self) -> bool:
        return self.transport == "stdio" if self.local is None else self.local


class BudgetCfg(BaseModel):
    """Daily cap on background model use (budget.py): runs, board cards, wiki build, sleep. 0 = no cap."""
    daily_usd: float = 0.0
    daily_tokens: int = 0


class ComputerCfg(BaseModel):
    """What KBOS may do on this computer (computer/). Every level is approval-gated beyond reading."""
    access: str = "read"                 # read | commands | full
    command_timeout: int = 60
    max_output: int = 8000


class BoardCfg(BaseModel):
    """The shared board (board/): Inbox → Next → Doing → Waiting → Done for people and agents."""
    default_agent: str = "researcher"   # persona that works an agent-ready card with no agent assignee
    agents_may_dispatch: bool = False   # an agent's board_add lands in Inbox; true lets it go straight to Next
    budget_tokens: int = 0              # 0 = [runtime] default_budget_tokens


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
    computer: ComputerCfg = Field(default_factory=ComputerCfg)
    budget: BudgetCfg = Field(default_factory=BudgetCfg)
    connectors: list[ConnectorCfg] = Field(default_factory=list)   # hand-written ones; `kbos connect` keeps data/connectors.json
    roles: dict[str, RoleCfg] = Field(default_factory=dict)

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
    def plan_cache_dir(self) -> Path:
        return self.data_dir / "plan-cache"     # one JSON per sync folder: folder listings, so re-plans skip unchanged folders

    def provider_allowed(self, name: str) -> bool:
        cfg = self.providers.get(name)
        if cfg is None:
            return False
        return cfg.local or self.privacy.level != "local"

    @property
    def web_allowed(self) -> bool:
        return self.privacy.level != "local" and self.web_search.backend != "none"


def secret(env_name: str) -> str:
    """Read a secret by env-var name. Returns '' when unset. Never log the result."""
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
    if os.environ.get("KBOS_NO_DOTENV") != "1":  # tests set this so the owner's real keys are never loaded
        load_dotenv(ENV_FILE, override=False)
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
