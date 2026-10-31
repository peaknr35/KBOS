"""Provider health and fallback: when a provider is out of quota, missing a model, unreachable or refuses the key,
work moves to the next working provider instead of failing the same way three times.

`classify` reads a ProviderError. Anything but a transient hiccup marks that provider unhealthy for a cooldown (quota:
until its stated reset, else 1 h; missing model and bad key: 1 h; unreachable: 5 min). `fallback_order` is
[models] fallback ("auto" = the default provider, then every other configured, allowed provider with a key). The marks
live in memory: a restart retries everything, which is what you want after fixing a key or pulling a model."""

from __future__ import annotations

import re
import threading
import time

COOLDOWN_S = {"quota": 3600, "missing_model": 3600, "auth": 3600, "unreachable": 300}
_RESET = re.compile(r"resets? in (?:(\d+)h)?(?:(\d+)m)?(?:(\d+(?:\.\d+)?)s)?", re.I)
_lock = threading.Lock()
_down: dict[str, dict] = {}       # provider → {"kind", "reason", "until"}


def classify(exc: Exception) -> str:
    """quota | missing_model | unreachable | auth | transient."""
    msg, status = str(exc).lower(), getattr(exc, "status", None)
    if "quota" in msg or "per day" in msg or "insufficient_quota" in msg or "billing" in msg or "credit balance" in msg:
        return "quota"
    if re.search(r"model ['\"]?[\w./:-]+['\"]? (not found|does not exist)|model_not_found|unknown model|no such model", msg):
        return "missing_model"
    if status == 503 and "can't reach" in msg:
        return "unreachable"
    if status in (401, 403) or "no api key" in msg or "invalid api key" in msg or "invalid x-api-key" in msg:
        return "auth"
    return "transient"


def _cooldown(kind: str, msg: str) -> float:
    if kind == "quota":
        m = _RESET.search(msg)
        if m and any(m.groups()):
            h, mi, s = (float(g) if g else 0.0 for g in m.groups())
            return max(60.0, h * 3600 + mi * 60 + s)
    return COOLDOWN_S.get(kind, 0)


def mark(provider: str, exc: Exception) -> str | None:
    """Record a failure. Returns the kind when the provider is now unhealthy, None for a transient error."""
    kind = classify(exc)
    if kind == "transient":
        return None
    with _lock:
        _down[provider] = {"kind": kind, "reason": str(exc)[:200], "until": time.time() + _cooldown(kind, str(exc))}
    return kind


def healthy(provider: str) -> bool:
    with _lock:
        d = _down.get(provider)
        if d and d["until"] <= time.time():
            del _down[provider]
            d = None
    return d is None


def unhealthy() -> dict[str, dict]:
    """provider → {kind, reason, until} for every provider currently cooling down."""
    with _lock:
        now = time.time()
        return {p: dict(d) for p, d in _down.items() if d["until"] > now}


def reset() -> None:
    with _lock:
        _down.clear()


def usable(settings, name: str) -> bool:
    """Configured, allowed by privacy, and has its key (or needs none)."""
    from ..config import secret
    cfg = settings.providers.get(name)
    if cfg is None or not settings.provider_allowed(name):
        return False
    return cfg.kind == "stub" or not cfg.api_key_env or (not settings.public and bool(secret(cfg.api_key_env)))


def fallback_order(settings, first: str | None = None) -> list[str]:
    """The providers to try, in order, starting with `first` (or the default)."""
    first = first or settings.models.default
    raw = settings.models.fallback
    if raw == "auto" or not raw:
        rest = [n for n, c in settings.providers.items() if c.kind != "stub"]   # the stub is a test fake, never a fallback
    else:
        rest = [x.strip() for x in (raw if isinstance(raw, list) else str(raw).split(",")) if x.strip()]
    order = [first] + [n for n in rest if n != first]
    return [n for n in dict.fromkeys(order) if n == first or usable(settings, n)]


def pick(settings, wanted: str | None) -> tuple[str | None, str | None]:
    """(provider to use, why it isn't `wanted`). The wanted one when healthy; else the next healthy in fallback_order;
    (None, reason) when every provider is cooling down."""
    wanted = wanted or settings.models.default
    if healthy(wanted):
        return wanted, None
    why = _down.get(wanted, {})
    for name in fallback_order(settings, wanted)[1:]:
        if healthy(name):
            return name, f"{wanted} {why.get('kind', 'unavailable').replace('_', ' ')} → {name}"
    return None, "every provider is unavailable: " + "; ".join(f"{p} ({d['kind']})" for p, d in unhealthy().items())
