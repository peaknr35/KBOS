"""Pick a provider by name and resolve its key.

personal mode: key from the env var named in settings.
public mode:   key ONLY from the request (BYOK) — server env keys are never read.
"""

from __future__ import annotations

import httpx

from ..config import Settings, secret
from .anthropic import AnthropicProvider
from .base import Provider, ProviderError
from .openai_compat import OpenAICompatProvider
from .stub import StubProvider

KINDS = {"anthropic": AnthropicProvider, "openai_compat": OpenAICompatProvider, "stub": StubProvider}


def get_provider(
    settings: Settings,
    name: str | None = None,
    byok_key: str | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> Provider:
    name = name or settings.models.default
    cfg = settings.providers.get(name)
    if cfg is None:
        raise ProviderError(name, "unknown provider; add it under [providers] in factory/config/settings.toml")
    if not settings.provider_allowed(name):
        raise ProviderError(name, f"blocked by privacy level '{settings.privacy.level}' (local providers only)")
    if settings.public:
        key = byok_key or ""
    else:
        key = byok_key or secret(cfg.api_key_env)
    if cfg.kind not in ("stub",) and cfg.api_key_env and not key:
        where = "send it in the X-Provider-Key header" if settings.public else f"set {cfg.api_key_env} in .env"
        raise ProviderError(name, f"no API key — {where}", 401)
    return KINDS[cfg.kind](name, cfg, key, transport)


def list_providers(settings: Settings) -> list[dict]:
    out = []
    for name, cfg in settings.providers.items():
        has_key = cfg.kind == "stub" or not cfg.api_key_env or (not settings.public and bool(secret(cfg.api_key_env)))
        out.append({
            "name": name, "kind": cfg.kind, "model": cfg.model, "models": cfg.models or [cfg.model],
            "local": cfg.local, "allowed": settings.provider_allowed(name),
            "configured": has_key, "needs_key": bool(cfg.api_key_env),
        })
    return out
