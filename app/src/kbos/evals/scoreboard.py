"""The model value scoreboard (M50): how much intelligence you get per dollar, and how many words it takes.

Two sources, both your own:
- **Evals**: the newest run of each provider/model on the offline suite: pass rate, cost per task, pass rate per
  dollar, output tokens per task, latency. `kbos eval compare --models a,b` makes those runs.
- **Real use, last 30 days**: per role (chat, writer, coder, …) and model: calls, output tokens per call, cost, and
  for chat your 👍/👎 on its answers.

`recommend` names, per role, the cheapest model whose eval pass rate is within MARGIN of the best one you measured.
Nothing switches by itself: `kbos models use <role> <provider/model>` writes it to settings.toml.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

MARGIN = 0.05            # "as good": within 5 points of the best pass rate you measured
SETTABLE = ("director", "researcher", "coder", "analyst", "writer", "verifier", "cheap")


def from_evals(conn, area: str | None = None, settings=None) -> list[dict]:
    """The newest eval run per provider/model (stub excluded: it measures KBOS, not a model). With settings, a cloud
    model with no price set is marked `unpriced` instead of looking free."""
    rows = conn.execute("SELECT id, provider, model, summary, created_at FROM eval_runs WHERE provider != 'stub' "
                        "ORDER BY created_at DESC").fetchall()
    seen, out = set(), []
    for rid, prov, model, summary, at in rows:
        key = f"{prov}/{model}"
        if key in seen:
            continue
        seen.add(key)
        s = json.loads(summary or "{}")
        q = "SELECT COUNT(*), SUM(passed), SUM(cost_usd), SUM(tokens_out), AVG(latency_ms) FROM eval_results WHERE eval_run_id=?"
        args = [rid]
        if area:
            q += " AND area=?"
            args.append(area)
        try:
            n, passed, cost, tout, lat = conn.execute(q, args).fetchone()
        except Exception:  # noqa: BLE001 - before migration 0027 (no tokens_out yet)
            n, passed, cost, tout, lat = s.get("cases", 0), s.get("passed", 0), s.get("cost_usd", 0.0), 0, s.get("avg_latency_ms", 0)
        if not n:
            continue
        rate, per_task = (passed or 0) / n, (cost or 0.0) / n
        cfg = settings.providers.get(prov) if settings is not None else None
        local = bool(cfg and cfg.local)
        unpriced = per_task == 0 and cfg is not None and not local and not cfg.prices.get(model)
        out.append({"model": key, "run": rid, "at": at, "cases": n, "pass_rate": round(rate, 3),
                    "cost_per_task": round(per_task, 6), "pass_per_dollar": round(rate / per_task, 1) if per_task > 0 else None,
                    "output_tokens_per_task": int((tout or 0) / n) if tout else None, "latency_ms": int(lat or 0),
                    "free": per_task == 0 and not unpriced, "unpriced": unpriced})
    return sorted(out, key=lambda r: (-r["pass_rate"], r["cost_per_task"], r["output_tokens_per_task"]))


def from_usage(conn, days: int = 30) -> list[dict]:
    """Real calls per role and model, with 👍/👎 for chat answers."""
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
    agg: dict[tuple[str, str], dict] = {}
    for (data,) in conn.execute("SELECT data FROM events WHERE type='usage' AND created_at >= ?", (since,)):
        d = json.loads(data or "{}")
        if not d.get("provider"):
            continue
        role = "chat" if d.get("persona") == "chat" else (d.get("role") or d.get("persona") or "other")
        key = (role, f"{d.get('provider')}/{d.get('model', '')}")
        a = agg.setdefault(key, {"role": key[0], "model": key[1], "calls": 0, "tokens_out": 0, "cost_usd": 0.0, "good": 0, "bad": 0})
        a["calls"] += 1
        a["tokens_out"] += int(d.get("tokens_out") or 0)
        a["cost_usd"] += float(d.get("cost_usd") or 0.0)
    try:
        for actions, outcome in conn.execute("SELECT actions, outcome FROM episodes WHERE kind='answer' AND created_at >= ? "
                                             "AND outcome IN ('good','bad')", (since,)):
            a_ = json.loads(actions or "{}")
            model = f"{a_.get('provider', '')}/{a_.get('model', '')}"
            if ("chat", model) in agg:
                agg[("chat", model)][outcome] += 1
    except Exception:  # noqa: BLE001 - before migration 0019
        pass
    out = []
    for a in agg.values():
        a["output_tokens_per_call"] = int(a["tokens_out"] / a["calls"]) if a["calls"] else 0
        a["cost_usd"] = round(a["cost_usd"], 4)
        rated = a["good"] + a["bad"]
        a["thumbs_up"] = round(a["good"] / rated, 2) if rated else None
        out.append(a)
    return sorted(out, key=lambda a: (a["role"], -a["calls"]))


def recommend(evals: list[dict]) -> dict | None:
    """The cheapest model whose pass rate is within MARGIN of the best measured; fewer output tokens breaks ties."""
    known = [r for r in evals if not r.get("unpriced")]        # an unknown price can't win on value
    if not known:
        return None
    best = max(r["pass_rate"] for r in known)
    good = [r for r in known if r["pass_rate"] >= best - MARGIN]
    pick = min(good, key=lambda r: (r["cost_per_task"], r["output_tokens_per_task"] or 0, -r["pass_rate"]))
    tok = f", {pick['output_tokens_per_task']} output tokens per task" if pick["output_tokens_per_task"] else ""
    return {**pick, "why": (f"passes {pick['pass_rate']:.0%} (best priced or local {best:.0%}) at "
                            + ("no cost (runs on this computer)" if pick["free"] else f"${pick['cost_per_task']:.4f} per task") + tok)}


def use_model(settings_path: Path, role: str, ref: str) -> str:
    """Write the choice into settings.toml: [roles.<role>] provider/model, or [models] cheap = "provider/model"."""
    if role not in SETTABLE:
        raise ValueError(f"role is one of {', '.join(SETTABLE)} (the chat model is [models] default in settings.toml)")
    if "/" not in ref:
        raise ValueError('give it as provider/model, e.g. "ollama/qwen2.5:7b-instruct"')
    from ..config import save_section
    prov, _, model = ref.partition("/")
    if role == "cheap":
        section, values = "models", {"cheap": ref}
    else:
        section, values = f"roles.{role}", {"provider": prov, "model": model}
    save_section(settings_path, section, values, "set by `kbos models use` from the model scoreboard")
    return f"[{section}] " + ", ".join(f"{k} = {v}" for k, v in values.items())
