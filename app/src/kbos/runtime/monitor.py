"""`kbos monitor <run-id>`: tail a run's events in the terminal (same data as the dashboard)."""

from __future__ import annotations

import time

from .scheduler import get_run

ICON = {"stage": "▶", "status": "·", "step": "…", "tool": "⚙", "source": "📄", "question": "❓", "artifact": "📦",
        "error": "✖", "done": "✔", "usage": "Σ"}


def monitor(svc, run_id: str, follow: bool = True, poll: float = 1.0) -> None:
    run = get_run(svc, run_id)
    if not run:
        raise SystemExit(f"no run {run_id}")
    print(f"{run['id']}  {run['goal']}\n")
    last = 0
    while True:
        for ev in svc.events.since(run_id, last):
            last = ev["id"]
            if ev["type"] == "usage":
                continue
            who = ev["data"].get("persona") or ""
            print(f"{ev['created_at'][11:19]} {ICON.get(ev['type'], ' ')} [{ev['stage'] or '-':<12}] {who:<12} {ev['message']}")
        run = get_run(svc, run_id)
        if not follow or run["status"] in ("done", "failed", "canceled"):
            print(f"\nstatus: {run['status']}  tokens: {run['tokens_used']}  cost: ${run['cost_usd']:.4f}")
            if run["status"] in ("awaiting_input", "blocked"):
                print(f"answer with: kbos answer {run_id} \"...\"")
            return
        if run["status"] in ("awaiting_input", "blocked"):
            print(f"\n⏸  waiting for you — kbos answer {run_id} \"approve\"  (or your edits/feedback)")
            return
        time.sleep(poll)
