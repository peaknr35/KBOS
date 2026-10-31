"""Import a business-blueprint run (factory/config/teams/business-blueprint.yaml, M36) into KBOS.

decisions.md sections ("## D1: <title>" + Choice / Why / Trade-off / Revisit when) become draft decisions that wait
for your confirmation, never decided ones: a team proposes, you decide. Its "## Open questions" bullets
("- <question> (affects D<n>)") become unknowns tied to those drafts (M35). Importing twice adds nothing new.
"""

from __future__ import annotations

import re

from ..memory.semantic import unknowns as U
from ..memory.semantic.decisions import Decisions

SECTION = re.compile(r"^##\s+(D\d+)\s*[:.\-–]\s*(.+?)\s*$", re.M)
FIELD = re.compile(r"^\s*[-*]?\s*\**(Choice|Why|Trade-?off|Revisit when)\**\s*:\s*\**\s*(.+?)\s*$", re.M | re.I)
QUESTION = re.compile(r"^\s*[-*]\s+(.+?)\s*\(affects\s+(D\d+)\)\s*\.?\s*$", re.M | re.I)


class BlueprintError(ValueError):
    pass


def parse(md: str) -> dict:
    """{decisions: [{key, title, choice, why, tradeoff, revisit}], questions: [{question, affects}]}"""
    open_at = re.search(r"^##\s+Open questions\s*$", md, re.M | re.I)
    body = md[:open_at.start()] if open_at else md
    heads = list(SECTION.finditer(body))
    decisions = []
    for i, h in enumerate(heads):
        chunk = body[h.end(): heads[i + 1].start() if i + 1 < len(heads) else len(body)]
        f = {m.group(1).lower().replace("-", "").replace(" ", "_"): m.group(2) for m in FIELD.finditer(chunk)}
        decisions.append({"key": h.group(1).upper(), "title": h.group(2), "choice": f.get("choice", ""),
                          "why": f.get("why", ""), "tradeoff": f.get("tradeoff", ""), "revisit": f.get("revisit_when", "")})
    questions = [{"question": m.group(1), "affects": m.group(2).upper()}
                 for m in QUESTION.finditer(md[open_at.end():])] if open_at else []
    return {"decisions": decisions, "questions": questions}


def import_run(svc, run_id: str) -> dict:
    """Draft decisions + unknowns from a blueprint run's decisions.md. Returns what was made and what was skipped."""
    from pathlib import Path
    if not re.fullmatch(r"[A-Za-z0-9_\-]+", run_id or ""):
        raise BlueprintError("that isn't a run id")
    f = Path(svc.settings.data_dir) / "runs" / run_id / "files" / "decisions.md"
    if not f.is_file():
        raise BlueprintError(f"run {run_id} has no decisions.md (is it a business-blueprint run, and finished?)")
    parsed = parse(f.read_text(encoding="utf-8"))
    if not parsed["decisions"]:
        raise BlueprintError("decisions.md has no '## D1: <title>' sections to import")
    dec = Decisions(svc.memory)
    existing = {d["title"]: d for d in dec.list(limit=500) if d.get("run_id") == run_id}
    made, by_key = [], {}
    for d in parsed["decisions"]:
        title = f"{d['title']}"[:200]
        if title in existing:
            by_key[d["key"]] = existing[title]
            continue
        rec = dec.record(title, d["choice"], question=d["why"], options=[d["choice"]] if d["choice"] else [],
                         assumptions=[d["tradeoff"]] if d["tradeoff"] else [], flips_if=[d["revisit"]] if d["revisit"] else [],
                         decided_by="kbos", run_id=run_id)
        by_key[d["key"]] = rec
        made.append(rec)
    asked = {u["question"] for u in U.listing(svc.db.conn, limit=500)}
    unknowns, skipped = [], []
    for q in parsed["questions"]:
        target = by_key.get(q["affects"])
        if q["question"] in asked:
            continue
        if not target:
            skipped.append(f"{q['question']} (no {q['affects']} in decisions.md)")
            continue
        unknowns.append(U.add(svc.memory, q["question"], decision=target["id"]))
    return {"decisions": made, "unknowns": unknowns, "skipped": skipped, "total_decisions": len(parsed["decisions"])}
