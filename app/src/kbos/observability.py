"""Observability: one request id per request (in logs and usage events: a trace), a rotating JSON log file, opt-in
prompt capture to debug a wrong answer, and Prometheus-style metrics computed from the events KBOS already records.

Prompt capture is OFF by default ([observability] keep_prompts_days = 0) because prompts contain your notes and
memories. When on, prompts are redacted like logs and kept under data/prompts/ for that many days (kbos maintenance)."""

from __future__ import annotations

import contextvars
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

request_id: contextvars.ContextVar[str] = contextvars.ContextVar("kbos_request_id", default="")


def current_request_id() -> str:
    return request_id.get()


def prompts_dir(settings) -> Path:
    return settings.data_dir / "prompts"


def capture_prompt(settings, kind: str, ref: str, system: str, messages: list[dict], model: str = "") -> str | None:
    """Save the exact prompt (redacted) when keep_prompts_days > 0. Returns the file name, or None."""
    if settings.observability.keep_prompts_days <= 0 or settings.public:
        return None
    from .logging_setup import redact
    from .storage.atomic import atomic_write_json
    name = f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}-{kind}-{ref or 'x'}.json"
    atomic_write_json(prompts_dir(settings) / name, {
        "kind": kind, "ref": ref, "request_id": current_request_id(), "model": model, "at": time.time(),
        "system": redact(system), "messages": [{"role": m.get("role"), "content": redact(str(m.get("content", "")))} for m in messages]})
    return name


def prune_prompts(settings) -> int:
    days = settings.observability.keep_prompts_days
    folder = prompts_dir(settings)
    if not folder.exists():
        return 0
    cutoff = time.time() - max(days, 0) * 86400
    n = 0
    for f in folder.glob("*.json"):
        if days <= 0 or f.stat().st_mtime < cutoff:
            f.unlink(missing_ok=True)
            n += 1
    return n


def _pct(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    values = sorted(values)
    return values[min(len(values) - 1, int(round(p * (len(values) - 1))))]


def metrics(conn, minutes: int = 60) -> str:
    """Prometheus text format over the last `minutes`: requests, errors, latency, model calls, tokens, cost, queue,
    cache and router. Built from events and the request log KBOS already keeps; no extra state."""
    since = (datetime.now(timezone.utc) - timedelta(minutes=minutes)).isoformat(timespec="seconds")
    out: list[str] = []

    def g(name: str, help_: str, value, labels: str = "") -> None:
        out.append(f"# HELP kbos_{name} {help_}")
        out.append(f"# TYPE kbos_{name} gauge")
        out.append(f"kbos_{name}{labels} {value}")
    reqs = REQUESTS.snapshot(since_s=minutes * 60)
    g("requests", f"HTTP requests in the last {minutes} min", reqs["count"])
    g("request_errors", "HTTP 5xx responses", reqs["errors"])
    g("request_rate_limited", "HTTP 429 responses", reqs["limited"])
    g("request_latency_p50_ms", "median request latency", round(_pct(reqs["latencies"], 0.5), 1))
    g("request_latency_p95_ms", "95th percentile request latency", round(_pct(reqs["latencies"], 0.95), 1))
    calls: dict[tuple[str, str], list] = {}
    for (data,) in conn.execute("SELECT data FROM events WHERE type='usage' AND created_at >= ?", (since,)):
        d = json.loads(data or "{}")
        k = (str(d.get("role") or "-"), str(d.get("provider") or "-"))
        c = calls.setdefault(k, [0, 0, 0.0, []])
        c[0] += 1
        c[1] += (d.get("tokens_in") or 0) + (d.get("tokens_out") or 0)
        c[2] += d.get("cost_usd") or 0.0
        if d.get("latency_ms"):
            c[3].append(d["latency_ms"])
    out += ["# HELP kbos_model_calls model calls by role and provider", "# TYPE kbos_model_calls gauge"]
    out += [f'kbos_model_calls{{role="{r}",provider="{p}"}} {c[0]}' for (r, p), c in sorted(calls.items())]
    out += ["# HELP kbos_model_tokens tokens in+out by role and provider", "# TYPE kbos_model_tokens gauge"]
    out += [f'kbos_model_tokens{{role="{r}",provider="{p}"}} {c[1]}' for (r, p), c in sorted(calls.items())]
    out += ["# HELP kbos_model_cost_usd cost by role and provider", "# TYPE kbos_model_cost_usd gauge"]
    out += [f'kbos_model_cost_usd{{role="{r}",provider="{p}"}} {round(c[2], 6)}' for (r, p), c in sorted(calls.items())]
    lat = [x for c in calls.values() for x in c[3]]
    g("model_latency_p95_ms", "95th percentile model latency", round(_pct(lat, 0.95), 1))
    q = dict(conn.execute("SELECT status, COUNT(*) FROM tasks WHERE status IN ('queued','running','awaiting_input') GROUP BY status").fetchall())
    out += ["# HELP kbos_tasks worker tasks by status", "# TYPE kbos_tasks gauge"]
    out += [f'kbos_tasks{{status="{s}"}} {q.get(s, 0)}' for s in ("queued", "running", "awaiting_input")]
    from .knowledge.cache import stats
    cs = stats(conn, hours=max(1, minutes // 60))
    g("answer_cache_hit_rate", "share of chat questions answered from the cache", cs["cache_hit_rate"])
    g("router_cheap_share", "share of model-answered chat questions sent to the cheap model", cs["cheap_share"])
    r = conn.execute("SELECT data FROM events WHERE type='sleep' ORDER BY id DESC LIMIT 1").fetchone()
    g("sleep_duration_s", "duration of the last sleep cycle", json.loads(r[0]).get("duration_s", 0) if r else 0)
    return "\n".join(out) + "\n"


class _Requests:
    """A small in-memory ring of recent requests (latency, status) for /metrics. Resets on restart, by design."""

    def __init__(self, keep: int = 5000) -> None:
        self.keep, self.items = keep, []

    def add(self, status: int, ms: float) -> None:
        self.items.append((time.time(), status, ms))
        if len(self.items) > self.keep:
            del self.items[: len(self.items) - self.keep]

    def snapshot(self, since_s: int) -> dict:
        cut = time.time() - since_s
        recent = [x for x in self.items if x[0] >= cut]
        return {"count": len(recent), "errors": sum(1 for _, s, _ in recent if s >= 500),
                "limited": sum(1 for _, s, _ in recent if s == 429), "latencies": [ms for _, _, ms in recent]}


REQUESTS = _Requests()
