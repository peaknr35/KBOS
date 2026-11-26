"""One place that wires settings + database into services. API, CLI, worker, and evals all build one of these.

Keeps construction out of route handlers so every entry point gets identical behavior.
"""

from __future__ import annotations

from functools import cached_property
from pathlib import Path

import httpx

from .config import Settings, get_settings
from .storage import Database


class Services:
    def __init__(self, settings: Settings | None = None, db_path: Path | str | None = None,
                 transport: httpx.AsyncBaseTransport | None = None):
        self.settings = settings or get_settings()
        self._db_path = db_path
        self.transport = transport  # injected in tests so no network is touched
        from . import tokens        # real token counts once the encoding is cached here (M39; never downloads by itself)
        tokens.configure(Path(self.settings.data_dir) / "cache" / "tiktoken")

    @cached_property
    def db(self) -> Database:
        path = self._db_path or self.settings.db_path
        return Database(path)

    @cached_property
    def judge(self):
        from .judge import Judge
        # db is looked up lazily (and never in public mode) so creating the Judge can't create a database file
        return Judge(self.settings, db=None if self.settings.public else (lambda: self.db),
                     transport=self.transport, sync_transport=self.transport)

    @cached_property
    def memory(self):
        from .memory import Memory
        m = Memory(self.db, self.settings, judge=self.judge)
        m.embedder = self.embedder
        m.llm = lambda: self.provider(self.settings.wiki.provider or None)   # cheap model for non-English admission
        return m

    @cached_property
    def decisions(self):
        from .memory.semantic.decisions import Decisions
        return Decisions(self.memory)

    @cached_property
    def board(self):
        from .board import Board
        return Board(self)

    @cached_property
    def embedder(self):
        """Semantic memory (M11): `.available` only when [models] embedding is set and its provider is usable."""
        from .providers.embeddings import Embedder
        return Embedder(self.settings, self.transport)

    @cached_property
    def knowledge(self):
        from .knowledge import Knowledge
        k = Knowledge(self.db, self.settings)
        k.embedder = self.embedder
        return k

    @cached_property
    def wiki(self):
        from .wiki import Wiki
        return Wiki(self.settings.wiki_dir, self.knowledge, cache_file=self.settings.data_dir / "wiki-pages-cache.json")

    @cached_property
    def events(self):
        from .runtime.events import EventLog
        return EventLog(self.db)

    @cached_property
    def artifacts(self):
        from .runtime.artifacts import ArtifactStore
        return ArtifactStore(self.db, self.settings.data_dir)

    @cached_property
    def tools(self):
        from .tools import build_registry
        return build_registry(self)

    def provider(self, name: str | None = None, byok_key: str | None = None):
        from .providers import get_provider
        p = get_provider(self.settings, name, byok_key, self.transport)
        if not byok_key and not self.settings.public:   # your own keys: past [budget] hard_daily_usd no paid call goes out
            from .budget import over_hard
            p.spend_gate = lambda: over_hard(self)
        return p
