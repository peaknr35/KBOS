"""The daily spend cap: one limit across everything that calls a model in the background (research runs, board cards,
the wiki build, sleep's synthesis). Counted from the `usage` events every model call already records, over the last
24 hours, in dollars and in tokens (a provider without `prices` in settings costs $0 on paper, so tokens still count).

When the cap is reached, background work pauses: workers stop claiming tasks, the wiki build stops, sleep skips its
model step. Chat and `kbos ask` keep working. It lifts by itself as the 24-hour window moves on. Off when both are 0."""

from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone

_cache: dict[str, tuple[float, dict]] = {}
CACHE_S = 30


def spent(conn, hours: int = 24) -> dict:
    since = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat(timespec="seconds")
    cost, tokens = 0.0, 0
    for (data,) in conn.execute("SELECT data FROM events WHERE type='usage' AND created_at >= ?", (since,)):
        d = json.loads(data or "{}")
        cost += d.get("cost_usd") or 0.0
        tokens += (d.get("tokens_in") or 0) + (d.get("tokens_out") or 0)
    return {"cost_usd": round(cost, 4), "tokens": tokens}


def status(svc) -> dict:
    """{cost_usd, tokens, daily_usd, daily_tokens, over: reason | None}, cached for half a minute."""
    b = svc.settings.budget
    key = str(svc.settings.db_path)
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < CACHE_S:
        s = hit[1]
    else:
        s = spent(svc.db.conn)
        _cache[key] = (time.time(), s)
    over = None
    if b.daily_usd and s["cost_usd"] >= b.daily_usd:
        over = f"daily spend cap reached: ${s['cost_usd']:.2f} of ${b.daily_usd:.2f} in the last 24 h"
    elif b.daily_tokens and s["tokens"] >= b.daily_tokens:
        over = f"daily token cap reached: {s['tokens']:,} of {b.daily_tokens:,} in the last 24 h"
    return {**s, "daily_usd": b.daily_usd, "daily_tokens": b.daily_tokens, "over": over}


def _blind(which: str, exc: Exception) -> str:
    """Spend can't be counted: say so in the log and treat the cap as reached (it lifts when counting works again)."""
    import logging
    logging.getLogger("kbos.budget").warning("spend count failed (%s treated as reached): %s", which, exc)
    return f"spend can't be counted right now ({type(exc).__name__}), so paid work is paused until it can"


def over(svc) -> str | None:
    """Why background work must pause now, or None. Never raises. A broken count pauses paid background work (fail
    closed) instead of switching the cap off: chat keeps working on a local model."""
    b = svc.settings.budget
    if not (b.daily_usd or b.daily_tokens) or svc.settings.public:
        return None
    try:
        return status(svc)["over"]
    except Exception as exc:  # noqa: BLE001 - fail closed: pause paid background work rather than spend blind
        return _blind("daily cap", exc)


def over_hard(svc) -> str | None:
    """M54: past [budget] hard_daily_usd, paid calls stop everywhere, chat included (they fall back to a local model)."""
    cap = svc.settings.budget.hard_daily_usd
    if not cap or svc.settings.public:
        return None
    try:
        s = status(svc)
    except Exception as exc:  # noqa: BLE001 - fail closed: paid calls fall back to a local model, chat keeps working
        return _blind("hard cap", exc)
    return f"hard daily cap reached: ${s['cost_usd']:.2f} of ${cap:.2f} in the last 24 h" if s["cost_usd"] >= cap else None


def forget_cache() -> None:
    _cache.clear()
