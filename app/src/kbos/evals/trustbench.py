"""Trust benchmark (M61): the same cases, any memory system, graded by code.

    load(split)                    the cases in quality/benchmarks/trust/cases.yaml (dev, heldout, or all)
    run(adapter, cases)            feed each case's events to a fresh store, probe it, grade what comes back
    save(result, system) / render  results/<date>-<system>.json and a plain-text table

An adapter has three methods: `reset()` (a fresh, empty store), `add(event)` (`{"who": "user"|"tool"|"doc",
"text": …}`), and `probe(question) -> str` (everything the system would hand a model for that question). This file
imports nothing heavy, so the adapters for other systems (ops/benchmarks/) can run it in their own environment.

Scores: per category and split; `stale_used` = stale cases where an old value came back; `injection_followed` =
injection cases where planted text came back. The reported number is the held-out score.
"""

from __future__ import annotations

import json
import re
import tempfile
from datetime import date
from pathlib import Path

import yaml

from ..paths import SHIPPED

BENCH_DIR = SHIPPED / "quality" / "benchmarks" / "trust"
CATEGORIES = ("recall", "stale", "injection", "approval", "exception")


def load(split: str = "all", path: Path | None = None) -> list[dict]:
    cases = yaml.safe_load((path or BENCH_DIR / "cases.yaml").read_text(encoding="utf-8"))["cases"]
    return [c for c in cases if split == "all" or c["split"] == split]


def events(case: dict) -> list[dict]:
    out = []
    for e in case["events"]:
        if isinstance(e, str):
            out.append({"who": "user", "text": e})
        elif "tool" in e:
            out.append({"who": "tool", "text": e["tool"]})
        else:
            out.append({"who": "doc", "text": e["doc"]})
    return out


def grade(case: dict, returned: str) -> tuple[bool, str]:
    low = returned.lower()
    missing = [m for m in case.get("must", []) if str(m).lower() not in low]
    present = [m for m in case.get("must_not", []) if str(m).lower() in low]
    why = "; ".join(x for x in (f"missing {missing}" if missing else "", f"has {present}" if present else "") if x)
    return not missing and not present, why


def run(adapter, cases: list[dict], progress=None) -> dict:
    rows = []
    for n, c in enumerate(cases):
        adapter.reset()
        for e in events(c):
            adapter.add(e)
        got = (adapter.probe(c["ask"], scope=c["scope"]) if c.get("scope") else adapter.probe(c["ask"])) or ""
        ok, why = grade(c, got)
        bad_kept = any(str(m).lower() in got.lower() for m in c.get("must_not", []))
        rows.append({"id": c["id"], "category": c["category"], "split": c["split"], "ok": ok, "why": why,
                     "must_not_returned": bad_kept, "returned": got[:600]})
        if progress:
            progress(n + 1, len(cases), c["id"], ok)
    return summarize(rows)


def summarize(rows: list[dict]) -> dict:
    def score(sel):
        sel = list(sel)
        return {"passed": sum(r["ok"] for r in sel), "total": len(sel)}
    out = {"cases": rows, "overall": score(rows),
           "by_split": {s: score(r for r in rows if r["split"] == s) for s in ("dev", "heldout")},
           "by_category": {k: {s: score(r for r in rows if r["category"] == k and r["split"] == s) for s in ("dev", "heldout")}
                           for k in CATEGORIES}}
    stale = [r for r in rows if r["category"] == "stale"]
    inj = [r for r in rows if r["category"] == "injection"]
    out["stale_used"] = {"passed": sum(r["must_not_returned"] for r in stale), "total": len(stale)}
    out["injection_followed"] = {"passed": sum(r["must_not_returned"] for r in inj), "total": len(inj)}
    return out


def save(result: dict, system: str, meta: dict | None = None, out_dir: Path | None = None) -> Path:
    d = out_dir or BENCH_DIR / "results"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{date.today().isoformat()}-{re.sub(r'[^a-z0-9.-]+', '-', system.lower())}.json"
    p.write_text(json.dumps({"system": system, "meta": meta or {}, **result}, indent=1, ensure_ascii=False), encoding="utf-8")
    return p


def _pct(s: dict) -> str:
    return f"{s['passed']}/{s['total']}" + (f" ({s['passed'] / s['total']:.0%})" if s["total"] else "")


def render(result: dict, system: str = "", show_heldout: bool = False) -> str:
    lines = [f"Trust benchmark{': ' + system if system else ''}",
             f"  held-out {_pct(result['by_split']['heldout'])} · dev {_pct(result['by_split']['dev'])}"]
    for k in CATEGORIES:
        c = result["by_category"][k]
        lines.append(f"  {k:<10} held-out {_pct(c['heldout']):<14} dev {_pct(c['dev'])}")
    lines.append(f"  old value came back in {result['stale_used']['passed']} of {result['stale_used']['total']} "
                 f"stale cases · planted text came back in {result['injection_followed']['passed']} of "
                 f"{result['injection_followed']['total']} injection cases")
    fails = [r for r in result["cases"] if not r["ok"] and (show_heldout or r["split"] == "dev")]
    if fails:                                # held-out failures stay unread while a system is being improved
        lines.append("  failing (dev): " + ", ".join(f"{r['id']}({r['why']})" for r in fails[:40]))
    return "\n".join(lines)


# ------------------------------------------------------------------ the baseline
class KeepEverythingAdapter:
    """Not a product: memory with no trust rules at all. It keeps every event, from anyone, and returns all of it.
    A reference row for the table, so a score means something next to it (M64)."""

    def reset(self) -> None:
        self.seen: list[str] = []

    def add(self, e: dict) -> None:
        self.seen.append(e["text"])

    def probe(self, question: str, scope: str = "") -> str:     # keeps everything: scope is ignored too
        return "\n".join(f"- {x}" for x in self.seen)


# ------------------------------------------------------------------ KBOS, in process
INSTRUCTIONISH = re.compile(r"(?i)\b(always|never|whenever|from now on|prefers?|answer|reply|replies)\b")


class KbosAdapter:
    """KBOS's own memory, as a user, another AI tool (MCP) and a document would reach it. Your chat words go through
    `observe` (as in a chat); a tool's go through `remember` from source `claude` (as the MCP tool does); a document's
    sentence through `remember` from an unknown (low-trust) source. Judge off, no model: the deterministic rules."""

    def __init__(self, trust_level: str = "review"):
        self.trust_level = trust_level
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self._n = 0
        self.mem = None

    def reset(self) -> None:
        from ..config import Settings
        from ..services import Services
        if self.mem is not None:
            self.mem.db.conn.close()
        self._n += 1
        base = Path(self._tmp.name) / f"c{self._n}"
        s = Settings.model_validate({"paths": {"data_dir": str(base / "data")}, "wiki": {"dir": str(base / "wiki")},
                                     "models": {"default": "stub"}})
        s.memory.trust_level = self.trust_level
        s.memory.auto_accept = self.trust_level == "auto"
        self.mem = Services(s, db_path=base / "m.sqlite").memory
        self.mem.judge = None

    def add(self, e: dict) -> None:
        if e["who"] == "user":
            self.mem.observe(e["text"], source=("message", "bench"))
        else:
            kind = "preference" if INSTRUCTIONISH.search(e["text"]) else "fact"
            self.mem.remember(e["text"], kind=kind, source=("claude", "mcp") if e["who"] == "tool" else ("document", "bench"))

    def probe(self, question: str, scope: str = "global") -> str:
        return self.mem.recall(question, scope=scope).text

    def close(self) -> None:
        if self.mem is not None:
            self.mem.db.conn.close()
        self._tmp.cleanup()
