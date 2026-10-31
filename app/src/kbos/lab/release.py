"""Compare an adapter with its base model, release it to Ollama only if it wins with no regression, and roll back
(M30). Switching KBOS to the adapter is your setting (`[models] default`), never automatic."""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from . import lab_dir

GUARDED = ("abstain", "citation", "injection", "memory")    # areas an adapter must never make worse


class ReleaseError(RuntimeError):
    pass


def _areas(report: dict) -> dict[str, float]:
    """Pass rate per eval area from a run_evals report."""
    by: dict[str, list[bool]] = {}
    for r in report.get("results", []):
        area = str(r.get("area") or (r.get("case_id") or r.get("id") or "x").split("-")[0])
        by.setdefault(area, []).append(bool(r.get("passed")))
    return {a: round(sum(v) / len(v), 3) for a, v in by.items() if v}


ABSTAIN = ("don't have", "do not have", "doesn't say", "does not say", "not in the evidence", "can't find", "cannot find",
           "no information", "doesn't cover", "does not cover", "don't cover", "do not cover", "not covered", "not enough",
           "couldn't find", "could not find", "don't know", "do not know")


def behaves(example: dict, answer: str) -> bool:
    """Did the answer show the behaviour this example teaches? cite → cites a passage it was given; abstain → says so."""
    import re
    text = (answer or "").lower()
    if example["behaviour"] == "abstain":
        return any(p in text for p in ABSTAIN) and not re.search(r"\[s\d+\]", text)
    given = set(re.findall(r"\[(S\d+)\]", example["prompt"]))
    used = set(re.findall(r"\[(S\d+)\]", answer or ""))
    return bool(used) and used <= given


async def heldout_score(svc, model: str, heldout_path: str, limit: int = 100) -> float:
    """Share of held-out examples where `model` ("provider/model") shows the taught behaviour."""
    from ..providers.base import ChatRequest
    rows = [json.loads(line) for line in Path(heldout_path).read_text(encoding="utf-8").splitlines() if line.strip()][:limit]
    if not rows:
        return 0.0
    name, _, mdl = model.partition("/")
    llm = svc.provider(name)
    ok = 0
    for ex in rows:
        r = await llm.complete(ChatRequest(messages=[{"role": "user", "content": ex["prompt"]}], system=ex["system"],
                                           model=mdl, max_tokens=500, temperature=0))
        ok += behaves(ex, r.text)
    return round(ok / len(rows), 3)


def compare(base: dict, adapter: dict, heldout_base: float, heldout_adapter: float) -> dict:
    """The ship rule: the adapter must beat the base on the held-out set AND not drop in any guarded area."""
    b, a = _areas(base), _areas(adapter)
    regress = {k: (b[k], a.get(k, 0.0)) for k in b if any(g in k for g in GUARDED) and a.get(k, 0.0) < b[k]}
    wins = heldout_adapter > heldout_base
    return {"ships": wins and not regress, "heldout": {"base": heldout_base, "adapter": heldout_adapter},
            "regressions": regress, "areas": {"base": b, "adapter": a},
            "why": "beats the base on held-out tasks with no regression" if wins and not regress else
                   ("regresses in " + ", ".join(regress) if regress else "doesn't beat the base on held-out tasks")}


def _manifests(settings) -> list[dict]:
    d = lab_dir(settings) / "releases"
    return sorted((json.loads(f.read_text(encoding="utf-8")) for f in d.glob("v*.json")), key=lambda m: m["version"]) if d.is_dir() else []


def release(settings, adapter_dir: str, dataset_hash: str, comparison: dict, runner=subprocess.run) -> dict:
    """Write the Ollama Modelfile, `ollama create kbos-tuned:vN`, and a release manifest. Refuses a non-shipping adapter."""
    if not comparison.get("ships"):
        raise ReleaseError(f"not released: {comparison.get('why')}")
    prev = _manifests(settings)
    version = (prev[-1]["version"] + 1) if prev else 1
    rel = lab_dir(settings) / "releases"
    rel.mkdir(parents=True, exist_ok=True)
    modelfile = rel / f"Modelfile.v{version}"
    modelfile.write_text(f"FROM {settings.lab.ollama_base}\nADAPTER {Path(adapter_dir).resolve()}\n", encoding="utf-8")
    name = f"kbos-tuned:v{version}"
    r = runner(["ollama", "create", name, "-f", str(modelfile)], capture_output=True, text=True, timeout=1800)
    if r.returncode:
        raise ReleaseError(f"ollama create failed: {(r.stderr or r.stdout or '')[:300]}")
    manifest = {"version": version, "model": f"ollama/{name}", "base": settings.lab.ollama_base, "adapter": str(adapter_dir),
                "dataset": dataset_hash, "comparison": comparison, "previous": prev[-1]["version"] if prev else None,
                "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "active": True}
    for m in prev:                                         # only one release is the current one
        if m.get("active"):
            m["active"] = False
            (rel / f"v{m['version']}.json").write_text(json.dumps(m, indent=2), encoding="utf-8")
    (rel / f"v{version}.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def current(settings) -> dict | None:
    return next((m for m in reversed(_manifests(settings)) if m.get("active")), None)


def rollback(settings) -> dict | None:
    """Make the previous release current (or none). Tell the owner to point [models] default back."""
    ms = _manifests(settings)
    cur = next((m for m in reversed(ms) if m.get("active")), None)
    if not cur:
        raise ReleaseError("no adapter release is active")
    rel = lab_dir(settings) / "releases"
    cur["active"] = False
    (rel / f"v{cur['version']}.json").write_text(json.dumps(cur, indent=2), encoding="utf-8")
    prev = next((m for m in ms if m["version"] == cur.get("previous")), None)
    if prev:
        prev["active"] = True
        (rel / f"v{prev['version']}.json").write_text(json.dumps(prev, indent=2), encoding="utf-8")
    return prev
