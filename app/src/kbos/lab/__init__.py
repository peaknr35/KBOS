"""The adapter lab (M30): the last rung of the learning ladder, gated by proof.

KBOS learns first through memory and lessons (docs/concepts/learning.md). Only when a *behaviour* keeps failing after
that (citing the evidence, abstaining, following a format) on a local model, with enough labelled episodes, does the
lab build a dataset, prepare a QLoRA run for a separate training environment you install, compare the adapter with
the base model on held-out tasks, and release it to Ollama only if it wins with no regression. Facts are never
trained: they stay in memory. Nothing here runs on its own; every step is a command you give.

    status()      eligibility, each check with its reason          lab/dataset.py   build the dataset
    lab/train.py  write the training config + command, run it      lab/release.py   compare, release, rollback
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

BEHAVIOUR_LAYERS = ("reasoning", "retrieved_not_used")


def lab_dir(settings) -> Path:
    d = Path(settings.data_dir) / "lab"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _local_default(settings) -> tuple[bool, str]:
    name = settings.models.default.split("/", 1)[0]
    prov = settings.providers.get(name)
    if prov is None:
        return False, f"the default model's provider '{name}' isn't configured"
    if prov.kind != "ollama" and not prov.local:
        return False, f"the default model is {settings.models.default} (cloud): adapters only apply to local Ollama models"
    return True, f"{settings.models.default} runs locally"


def approved(settings) -> dict | None:
    f = lab_dir(settings) / "approved.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def approve(settings, dataset_hash: str) -> dict:
    """You approve training on one specific dataset (by hash). A new dataset needs a new approval."""
    rec = {"dataset": dataset_hash, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    (lab_dir(settings) / "approved.json").write_text(json.dumps(rec, indent=2), encoding="utf-8")
    return rec


def status(svc) -> dict:
    """Every eligibility check, true or false with its reason. Training is allowed only when all pass."""
    s, conn = svc.settings, svc.db.conn
    since = (datetime.now(timezone.utc) - timedelta(days=s.lab.window_days)).isoformat(timespec="seconds")
    try:
        labelled = conn.execute("SELECT COUNT(*) FROM episodes WHERE kind='answer' AND outcome IN ('good','bad')").fetchone()[0]
        failures = conn.execute(f"SELECT COUNT(*) FROM episodes WHERE outcome IN ('bad','failed') AND created_at >= ? "
                                f"AND attribution IN ({','.join('?' * len(BEHAVIOUR_LAYERS))})",
                                (since, *BEHAVIOUR_LAYERS)).fetchone()[0]
        unfixed = conn.execute("SELECT COUNT(*) FROM lessons WHERE kind='lesson' AND status='active' AND bad_streak >= 3").fetchone()[0]
    except Exception:  # noqa: BLE001 - before migration 0019
        labelled = failures = unfixed = 0
    local_ok, local_why = _local_default(s)
    from .dataset import latest
    ds = latest(s)
    ok = approved(s)
    checks = [
        {"check": "behaviour failures", "ok": failures >= s.lab.min_failures,
         "detail": f"{failures} reasoning / evidence-use failures in {s.lab.window_days} days (need {s.lab.min_failures})"},
        {"check": "lessons tried first", "ok": unfixed > 0 or failures >= 2 * s.lab.min_failures,
         "detail": f"{unfixed} approved lesson(s) still failing 3× in a row" if unfixed else
                   "no lesson has been tried and kept failing yet: approve or write one first"},
        {"check": "labelled episodes", "ok": labelled >= s.lab.min_episodes,
         "detail": f"{labelled} answers with 👍 / 👎 (need {s.lab.min_episodes})"},
        {"check": "held-out split", "ok": bool(ds and ds["counts"].get("heldout", 0) >= 10),
         "detail": f"dataset {ds['hash'][:10]}: {ds['counts']}" if ds else "no dataset yet: kbos lab dataset"},
        {"check": "local model", "ok": local_ok, "detail": local_why},
        {"check": "your approval", "ok": bool(ok and ds and ok["dataset"] == ds["hash"]),
         "detail": f"approved dataset {ok['dataset'][:10]} on {ok['at'][:10]}" if ok else "not approved: kbos lab approve"},
    ]
    return {"eligible": all(c["ok"] for c in checks), "checks": checks, "dataset": ds}
