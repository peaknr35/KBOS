#!/usr/bin/env python3
"""
icm_audit.py — inventory-only ICM audit of any folder.

Follows the "simple audit" in the ICM method: pick one workflow, change
nothing, classify what is complete / partial / empty, and show what the
workflow would need. This tool never moves, renames, deletes or writes a
file inside the target. It fingerprints every file before and after and
reports the result, so "read-only" is checked, not promised.

Checks (each maps to a rule of the method):
  R1 numbered stages      stage folders exist, numbered, no gaps or duplicates
  R2 small router         one Layer-0 file (CLAUDE.md/AGENTS.md/SKILL.md) within ~800 tokens;
                          a Layer-1 CONTEXT.md within ~300 tokens (soft limit 2x)
  R3 contracts            every stage has CONTEXT.md with Inputs, Process, Outputs and a Human check;
                          Inputs say which layer each file is; every referenced path exists;
                          contract within ~500 tokens (soft 2x)
  R4 factory vs product   reference material (_config/, shared/, references/) holds no run artifacts;
                          output/ holds no rules or templates; secrets are not inside the workspace

Usage:
    python icm_audit.py <folder> [--out report_dir] [--vars key=value ...] [--json]
Exit: 0 when every rule passes, 1 otherwise, 2 if the target was modified (should never happen).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import icm  # noqa: E402

PRODUCT_HINT = re.compile(r"(?:draft|final|v\d+|\d{4}-\d{2}-\d{2}|report|output|result|export|run[-_]\d+)", re.I)
FACTORY_HINT = re.compile(r"(?:template|rules?|guide|conventions?|style|voice|rubric|checklist|schema|prompt)s?\b", re.I)
LAYER3_DIRS = {"_config", "config", "shared", "references", "reference", "templates", "skills"}


RUNTIME_FILES = {"state.json", "ledger.jsonl", "run.json"}   # created when a run starts (template mode only)


def produced_paths(stages: list[icm.Stage], variables: dict[str, str]) -> set[str]:
    """Every path some stage promises to write. An input pointing at one of these is 'produced later', not broken."""
    out = set()
    for s in stages:
        for o in (s.contract.outputs if s.contract else []):
            out.add(str(icm.resolve(s.path, o.path, variables).resolve()).rstrip("/"))
    return out


def status_of(stage: icm.Stage, variables: dict[str, str], produced: set[str] | None = None,
              template: bool = False, runtime_seen: set[str] | None = None) -> tuple[str, list[str]]:
    """complete / partial / empty, with the reasons."""
    notes: list[str] = []
    files = [p for p in stage.path.rglob("*") if p.is_file()]
    if not files:
        return "empty", ["folder has no files"]
    c = stage.contract
    if not c:
        return "partial", ["no CONTEXT.md contract"]
    for k, label in (("inputs", "Inputs"), ("process", "Process"), ("outputs", "Outputs"), ("human", "Human check")):
        if not c.has[k]:
            notes.append(f"contract missing {label}")
    if c.has["inputs"] and not c.inputs:
        notes.append("Inputs section lists no files")
    if c.inputs and any(not re.fullmatch(r"[0-4]", i.layer) for i in c.inputs):
        notes.append("Inputs don't say which layer (3 = reference, 4 = working) each file belongs to")
    unresolved = [i.path for i in c.inputs if re.search(r"\{\w+\}", i.path) and not all(k in variables for k in re.findall(r"\{(\w+)\}", i.path))]
    broken = []
    for i in c.inputs:
        if i.optional or i.path in unresolved:
            continue
        p = icm.resolve(stage.path, i.path, variables)
        if p.exists() or "/output" in i.path or i.path.startswith("output"):
            continue
        rp = str(p.resolve()).rstrip("/")
        if produced and (rp in produced or any(rp.startswith(x + "/") for x in produced)):
            continue                                   # another stage writes it
        if template and p.name in RUNTIME_FILES:
            if runtime_seen is not None:
                runtime_seen.add(p.name)
            continue
        broken.append(i.path)
    if broken:
        notes.append(f"inputs point to paths that don't exist: {', '.join(broken[:5])}")
    if c.has["outputs"] and not c.outputs:
        notes.append("Outputs section names no files")
    t = icm.tokens(c.raw)
    if t > icm.BUDGETS["L2"] * 2:
        notes.append(f"contract is ~{t} tokens (budget ~{icm.BUDGETS['L2']}); move detail into references/")
    return ("complete" if not notes else "partial"), notes


def audit(root: Path, variables: dict[str, str], template: bool = False) -> dict:
    root = root.resolve()
    before = icm.tree_fingerprint(root)
    findings: dict[str, list[dict]] = {"R1": [], "R2": [], "R3": [], "R4": []}

    def add(rule: str, level: str, msg: str):
        findings[rule].append({"level": level, "msg": msg})

    # ---- R2 router
    routers = [root / n for n in icm.ROUTER_NAMES if (root / n).is_file()]
    l1 = root / "CONTEXT.md"
    router_info = []
    if not routers:
        add("R2", "fail", "No Layer-0 router (CLAUDE.md, AGENTS.md or SKILL.md) at the root.")
    for r in routers:
        t = icm.tokens(r.read_text(encoding="utf-8", errors="replace"))
        router_info.append({"file": r.name, "tokens": t})
        if t > icm.BUDGETS["L0"] * 2:
            add("R2", "fail", f"{r.name} is ~{t} tokens; a router should be ~{icm.BUDGETS['L0']}. It reads like an encyclopedia, not a map.")
        elif t > icm.BUDGETS["L0"]:
            add("R2", "warn", f"{r.name} is ~{t} tokens (budget ~{icm.BUDGETS['L0']}).")
    def is_pointer(r: Path) -> bool:   # e.g. AGENTS.md: "Read CLAUDE.md." for tools that look for a different filename
        txt = r.read_text(encoding="utf-8", errors="replace")
        return icm.tokens(txt) < 60 and any(n in txt for n in icm.ROUTER_NAMES if n != r.name)
    competing = [r for r in routers if not is_pointer(r)]
    if len(competing) > 1:
        add("R2", "warn", f"{len(competing)} root files compete as the entry point ({', '.join(r.name for r in competing)}). Keep one router; others should point to it.")
    if l1.is_file():
        t = icm.tokens(l1.read_text(encoding="utf-8", errors="replace"))
        router_info.append({"file": "CONTEXT.md", "tokens": t})
        if t > icm.BUDGETS["L1"] * 2:
            add("R2", "warn", f"CONTEXT.md is ~{t} tokens (Layer 1 budget ~{icm.BUDGETS['L1']}).")
    else:
        add("R2", "warn", "No Layer-1 CONTEXT.md at the root to route tasks to stages.")
    for r in routers:
        text = r.read_text(encoding="utf-8", errors="replace")
        for ref in sorted(set(re.findall(r"`([\w./-]+/[\w./-]*|[\w-]+\.(?:md|py|json))`", text))):
            if "<" in ref or ref.startswith(("http", "$", "~", "/")) or re.search(r"\bNN\b|\*", ref) or ref.rstrip("/") == "output":
                continue
            if not (root / ref).exists() and not any(root.glob(f"**/{ref}")):
                add("R2", "warn", f"{r.name} mentions `{ref}`, which doesn't exist.")

    # ---- R1 stages
    stages = icm.find_stages(root)
    nums = [s.number for s in stages]
    if not stages:
        add("R1", "fail", "No numbered stage folders (e.g. stages/01_intake/). The workflow's order isn't visible from the directory listing.")
    else:
        dup = sorted({n for n in nums if nums.count(n) > 1})
        if dup:
            add("R1", "fail", f"Duplicate stage numbers: {dup}.")
        gaps = [n for n in range(min(nums), max(nums) + 1) if n not in nums]
        if gaps:
            add("R1", "warn", f"Gaps in stage numbering: {gaps}.")

    # ---- R3 contracts
    rows = []
    produced = produced_paths(stages, variables)
    runtime_seen: set[str] = set()
    for s in stages:
        st, notes = status_of(s, variables, produced, template, runtime_seen)
        rows.append({"stage": s.name, "status": st, "notes": notes,
                     "tokens": icm.tokens(s.contract.raw) if s.contract else 0,
                     "inputs": len(s.contract.inputs) if s.contract else 0,
                     "outputs": len(s.contract.outputs) if s.contract else 0,
                     "has_verify": bool(s.contract and s.contract.has["verify"])})
        for n in notes:
            add("R3", "fail" if ("missing" in n or "no CONTEXT" in n or "don't exist" in n) else "warn", f"{s.name}: {n}")
        if st == "empty":
            add("R3", "fail", f"{s.name}: empty folder")

    # ---- R4 factory vs product
    for d in [p for p in root.rglob("*") if p.is_dir() and p.name in LAYER3_DIRS]:
        for f in d.rglob("*"):
            if f.is_file() and PRODUCT_HINT.search(f.stem) and not FACTORY_HINT.search(f.stem):
                add("R4", "warn", f"`{f.relative_to(root).as_posix()}` looks like a run artifact inside reference material ({d.name}/).")
    for d in [p for p in root.rglob("output") if p.is_dir()]:
        for f in d.rglob("*"):
            if f.is_file() and FACTORY_HINT.search(f.stem) and not PRODUCT_HINT.search(f.stem):
                add("R4", "warn", f"`{f.relative_to(root).as_posix()}` looks like a rule or template inside output/ (the product).")
    for f in root.rglob("*"):
        if f.is_file() and icm.SECRET_NAMES.search(f.relative_to(root).as_posix()):
            add("R4", "fail", f"`{f.relative_to(root).as_posix()}` looks like a secret stored inside the workspace.")
    has_factory = any((root / d).is_dir() for d in ("_config", "shared")) or any((s.path / "references").is_dir() for s in stages)
    if stages and not has_factory:
        add("R4", "warn", "No reference material (_config/, shared/ or stage references/): rules and conventions are probably mixed into prompts.")

    # ---- what ICM would need (for folders that aren't workspaces yet)
    proposal = []
    if not stages:
        md = sorted(p.relative_to(root).as_posix() for p in root.rglob("*.md") if p.is_file())[:40]
        proposal = [
            "Pick ONE repeatable workflow and name its steps (e.g. intake → draft → review).",
            "Create stages/01_<step>/ … with a CONTEXT.md each: Inputs (with layer), Process, Outputs, Human check.",
            "Write a small CLAUDE.md that only lists the stages and where reference material lives.",
            "Move stable rules/templates to _config/ or references/ (factory); keep per-run files in output/ (product).",
        ]
        if md:
            proposal.append(f"Existing markdown that may become contracts or references: {', '.join(md[:12])}{' …' if len(md) > 12 else ''}")

    after = icm.tree_fingerprint(root)
    modified = sorted(set(before) ^ set(after) | {k for k in before if k in after and before[k] != after[k]})
    rule_pass = {r: not any(f["level"] == "fail" for f in fs) for r, fs in findings.items()}
    counts = {k: sum(1 for r in rows if r["status"] == k) for k in ("complete", "partial", "empty")}
    return {"target": str(root), "files": len(before), "modified_during_audit": modified,
            "routers": router_info, "stages": rows, "counts": counts, "findings": findings,
            "rules_passed": rule_pass, "score": round(100 * sum(rule_pass.values()) / 4), "proposal": proposal,
            "template": template, "runtime_files": sorted(runtime_seen)}


RULE_NAMES = {"R1": "Numbered stages", "R2": "Small root router", "R3": "A contract in every stage", "R4": "Factory separate from product"}


def to_md(rep: dict) -> str:
    L = [f"# ICM audit — `{Path(rep['target']).name}`", "",
         f"**{sum(rep['rules_passed'].values())}/4 rules pass.** {rep['counts']['complete']} stages complete, "
         f"{rep['counts']['partial']} partial, {rep['counts']['empty']} empty. {rep['files']} files inventoried.", "",
         *([f"Audited as a template: {', '.join(rep['runtime_files'])} are created when a run starts, so they aren't expected here.", ""] if rep.get("template") and rep.get("runtime_files") else []),
         f"Read-only check: {'0 files changed during the audit (verified by SHA-256 before and after).' if not rep['modified_during_audit'] else 'FILES CHANGED: ' + ', '.join(rep['modified_during_audit'])}", "",
         "| Rule | Result | Issues |", "|---|---|---|"]
    for r, name in RULE_NAMES.items():
        fs = rep["findings"][r]
        L.append(f"| {name} | {'pass' if rep['rules_passed'][r] else 'FAIL'} | {sum(1 for f in fs if f['level'] == 'fail')} fail, {sum(1 for f in fs if f['level'] == 'warn')} warn |")
    if rep["routers"]:
        L += ["", "## Root files", "| File | ~Tokens |", "|---|---|", *[f"| {r['file']} | {r['tokens']} |" for r in rep["routers"]]]
    if rep["stages"]:
        L += ["", "## Stages", "| Stage | Status | ~Tokens | Inputs | Outputs | Verify | Notes |", "|---|---|---|---|---|---|---|"]
        for s in rep["stages"]:
            L.append(f"| {s['stage']} | {s['status']} | {s['tokens']} | {s['inputs']} | {s['outputs']} | {'yes' if s['has_verify'] else '—'} | {'; '.join(s['notes']) or '—'} |")
    for r, name in RULE_NAMES.items():
        fs = rep["findings"][r]
        if fs:
            L += ["", f"## {name}", *[f"- **{f['level']}**: {f['msg']}" for f in fs]]
    if rep["proposal"]:
        L += ["", "## What this folder would need under ICM", *[f"{i}. {p}" for i, p in enumerate(rep["proposal"], 1)]]
    L += ["", "_Inventory only: nothing was moved, renamed, deleted or created in the audited folder. Decide what to change after reading this._"]
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser(description="Inventory-only ICM audit")
    ap.add_argument("target", type=Path)
    ap.add_argument("--out", type=Path, help="write icm-audit.md/.json here (must be outside the target)")
    ap.add_argument("--vars", nargs="*", default=[], help="placeholder values for contract paths, e.g. project=/path")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--template", action="store_true", help="the folder is a factory/template: files a run creates (state.json, ledger.jsonl) aren't expected")
    a = ap.parse_args()
    if not a.target.is_dir():
        print(f"not a folder: {a.target}", file=sys.stderr)
        return 1
    if a.out and (a.out.resolve() == a.target.resolve() or a.target.resolve() in a.out.resolve().parents):
        print("--out must be outside the audited folder (the audit never writes into it)", file=sys.stderr)
        return 1
    variables = dict(v.split("=", 1) for v in a.vars if "=" in v)
    rep = audit(a.target, variables, a.template)
    md = to_md(rep)
    if a.out:
        a.out.mkdir(parents=True, exist_ok=True)
        (a.out / "icm-audit.md").write_text(md, encoding="utf-8")
        (a.out / "icm-audit.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")
    print(json.dumps(rep, indent=2) if a.json else md)
    if rep["modified_during_audit"]:
        return 2
    return 0 if all(rep["rules_passed"].values()) else 1


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
