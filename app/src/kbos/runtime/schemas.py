"""Validate stage outputs against contracts/*.schema.json, and coerce near-misses from weaker models."""

from __future__ import annotations

import json
import re
from functools import lru_cache

import jsonschema

from ..paths import CONTRACTS_DIR

ROLE_SCHEMA = {"director": "spec", "researcher": "evidence", "coder": "evidence", "analyst": "evidence", "writer": "report",
               "verifier": "verification"}
WORKER_ROLES = ("researcher", "coder", "analyst")
# verifier issue types: the first four are about evidence, the next three about reasoning ("assumption" never fails a report),
# then work nobody asked for (M67) and a team seat's declared file that was never written (the scheduler adds it)
ISSUE_TYPES = ("missing_evidence", "unsupported_claim", "citation", "requirement", "logic", "causal", "assumption", "scope",
               "missing_output")
RESIDUAL_BINS = ("verification", "irreducible")
CREW_LINE = re.compile(r"^(?P<label>[\w\-]+)\s*\[(?P<role>\w+)(?:\s+@(?P<specialist>[\w\-]+))?\](?:\s*\(after:\s*(?P<after>[^)]*)\))?\s*:\s*(?P<brief>.+)$")


def coerce_crew(crew) -> list[dict]:
    """Sanitize a planned crew: kebab labels, known roles (writer → analyst), `after` only on earlier labels."""
    out, seen = [], set()
    for i, w in enumerate(crew or []):
        if not isinstance(w, dict) or not str(w.get("brief", "")).strip():
            continue
        label = re.sub(r"[^a-z0-9\-]+", "-", str(w.get("label") or f"worker-{i + 1}").lower()).strip("-")[:40] or f"worker-{i + 1}"
        while label in seen:
            label += "-2"
        role = str(w.get("role", "researcher")).lower()
        role = role if role in WORKER_ROLES else "analyst" if role == "writer" else "researcher"
        after = [str(a).strip() for a in (w.get("after") or w.get("depends_on") or []) if str(a).strip() in seen]
        item = {"label": label, "role": role, "brief": str(w["brief"]).strip()[:600], "after": after}
        sp = re.sub(r"[^a-z0-9\-]", "", str(w.get("specialist") or "").lstrip("@").lower())[:60]
        if sp:
            item["specialist"] = sp                       # a lens from the specialist catalog (runtime/specialists.py)
        out.append(item)
        seen.add(label)
    return out[:12]      # the hard ceiling; a run takes [runtime] max_workers of them, a team its own cap ([teams])


@lru_cache
def load_schema(name: str) -> dict:
    return json.loads((CONTRACTS_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))


def validate(role: str, output: dict) -> str | None:
    """Returns an error message, or None when valid."""
    try:
        jsonschema.validate(output, load_schema(ROLE_SCHEMA[role]))
        return None
    except jsonschema.ValidationError as exc:
        return f"{exc.message} at {'/'.join(str(p) for p in exc.path) or 'root'}"


def coerce(role: str, out, goal: str = "") -> dict:
    """Best-effort repair so a small local model's almost-right answer doesn't fail the whole run."""
    if isinstance(out, str):
        out = {"summary": out, "markdown": out}
    out = dict(out or {})
    if role == "director":
        qs = out.get("questions") or out.get("research_questions") or []
        if isinstance(qs, str):
            qs = [q.strip("-• ").strip() for q in qs.splitlines() if q.strip()]
        qs = [str(q)[:300] for q in qs if str(q).strip()][:4] or [goal[:300] or "What is known about this topic?"]
        spec = {"title": str(out.get("title") or goal[:80] or "Research"), "objective": str(out.get("objective") or goal),
                "questions": qs, "deliverable": str(out.get("deliverable") or "report"),
                "constraints": list(out.get("constraints") or []), "out_of_scope": list(out.get("out_of_scope") or []),
                "done_when": str(out.get("done_when") or "")}
        rubrics = [str(r).strip().lower() for r in (out.get("rubrics") or []) if str(r).strip()]
        if rubrics:
            spec["rubrics"] = rubrics
        if out.get("scope"):
            spec["scope"] = str(out["scope"])
        crew = coerce_crew(out.get("crew"))
        if crew:
            spec["crew"] = crew
        return spec
    if role in ("coder", "analyst"):
        role = "researcher"                     # same evidence shape
    if role == "researcher":
        findings = []
        for f in out.get("findings") or []:
            if isinstance(f, dict) and f.get("claim"):
                srcs = [s for s in (f.get("sources") or []) if re.fullmatch(r"S\d+", str(s))]
                findings.append({"claim": str(f["claim"]), "sources": srcs})
        return {"summary": str(out.get("summary") or ""), "findings": findings, "gaps": [str(g) for g in out.get("gaps") or []]}
    if role == "writer":
        md = out.get("markdown") or out.get("report") or out.get("summary") or ""
        return {"title": str(out.get("title") or goal[:80] or "Report"), "markdown": str(md) or "(empty report)",
                "html_artifact_id": out.get("html_artifact_id")}
    if role == "verifier":
        issues = [{"type": i["type"], "detail": str(i.get("detail") or "")} for i in out.get("issues") or []
                  if isinstance(i, dict) and i.get("type") in ISSUE_TYPES]
        passed = out.get("passed")
        flips = out.get("flips_if") or []
        ver = {"passed": bool(passed) if passed is not None else not issues, "issues": issues, "notes": str(out.get("notes") or ""),
               "conclusion": str(out.get("conclusion") or ""), "hold": str(out.get("hold") or ""),
               "flips_if": [str(f) for f in (flips if isinstance(flips, list) else [flips]) if str(f).strip()][:3]}
        close = coerce_close(out.get("close"))
        if close:
            ver["close"] = close
        return ver
    return out


def coerce_close(close) -> dict:
    """The honest close (M67): observed, inferred, and residuals binned `verification` (a check wasn't run) or `irreducible`
    (the capability to check is missing). An unknown bin counts as `verification`: not yet checked either way."""
    if not isinstance(close, dict):
        return {}
    out = {k: [str(x) for x in close.get(k) or [] if str(x).strip()][:12] for k in ("observed", "inferred")}
    res = []
    for r in close.get("residual") or []:
        item = r.get("item") if isinstance(r, dict) else r
        if str(item or "").strip():
            b = r.get("bin") if isinstance(r, dict) else ""
            res.append({"item": str(item)[:300], "bin": b if b in RESIDUAL_BINS else "verification"})
    out["residual"] = res[:12]
    return {k: v for k, v in out.items() if v}


def render_spec(spec: dict) -> str:
    lines = [f"# {spec['title']}", "", f"**Objective:** {spec.get('objective', '')}", "",
             f"**Deliverable:** {spec.get('deliverable', 'report')}", ""]
    if spec.get("done_when"):
        lines += [f"**Done when:** {spec['done_when']}", ""]
    if spec.get("rubrics"):
        lines += [f"**Rubrics:** {', '.join(spec['rubrics'])}", ""]
    lines.append("## Research questions")
    lines += [f"- {q}" for q in spec["questions"]]
    if spec.get("crew"):
        lines += ["", "## Crew"] + [f"- {w['label']} [{w['role']}" + (f" @{w['specialist']}" if w.get("specialist") else "") + "]"
                                   + (f" (after: {', '.join(w['after'])})" if w.get("after") else "")
                                   + f": {w['brief']}" for w in spec["crew"]]
    if spec.get("constraints"):
        lines += ["", "## Constraints"] + [f"- {c}" for c in spec["constraints"]]
    if spec.get("out_of_scope"):
        lines += ["", "## Out of scope"] + [f"- {c}" for c in spec["out_of_scope"]]
    return "\n".join(lines) + "\n"


def parse_spec(markdown: str) -> dict:
    """Read a (possibly human-edited) spec markdown back into a dict."""
    title = re.search(r"^#\s+(.+)$", markdown, re.M)
    obj = re.search(r"\*\*Objective:\*\*\s*(.+)", markdown)
    deliv = re.search(r"\*\*Deliverable:\*\*\s*(.+)", markdown)
    done = re.search(r"\*\*Done when:\*\*\s*(.+)", markdown)
    rubrics = re.search(r"\*\*Rubrics:\*\*\s*(.+)", markdown)
    scope = re.search(r"\*\*Scope:\*\*\s*(\S+)", markdown)

    def section(name):
        m = re.search(rf"^##\s+{name}\s*$(.*?)(?=^##\s|\Z)", markdown, re.M | re.S | re.I)
        return [l.strip()[1:].strip() for l in m.group(1).splitlines() if l.strip().startswith(("-", "*"))] if m else []

    qs = section("Research questions") or section("Questions")
    crew = []
    for line in section("Crew"):
        m = CREW_LINE.match(line)
        if m:
            crew.append({"label": m["label"], "role": m["role"], "brief": m["brief"], "specialist": m["specialist"] or "",
                         "after": [a.strip() for a in (m["after"] or "").split(",") if a.strip()]})
    return coerce("director", {"title": title.group(1).strip() if title else "Research", "objective": obj.group(1).strip() if obj else "",
                               "questions": qs, "deliverable": deliv.group(1).strip() if deliv else "report",
                               "constraints": section("Constraints"), "out_of_scope": section("Out of scope"), "crew": crew,
                               "done_when": done.group(1).strip() if done else "",
                               "rubrics": re.split(r"[,\s]+", rubrics.group(1).strip()) if rubrics else [],
                               "scope": scope.group(1).strip() if scope else ""},
                  goal=title.group(1) if title else "")


def delegatable(markdown: str) -> list[str]:
    """Is this spec ready to hand to workers? What it still needs, empty when ready (the task-definition check, run at
    dispatch: a testable done-state, stated constraints, named questions, small enough for one run)."""
    spec = parse_spec(markdown)
    missing = []
    if not spec["done_when"]:
        missing.append("a testable done-state: add `**Done when:** <what the finished deliverable contains>`")
    if not spec["constraints"]:
        missing.append("constraints: add `## Constraints` (what must not change, limits on length, format, sources, tools)")
    if not re.search(r"^##\s+(Research questions|Questions|Crew)\s*$", markdown, re.M | re.I):
        missing.append("named inputs: add `## Research questions` (or `## Crew`) so workers don't guess what to look at")
    q = re.search(r"^##\s+(?:Research questions|Questions)\s*$(.*?)(?=^##\s|\Z)", markdown, re.M | re.S | re.I)
    n_q = sum(1 for l in (q.group(1).splitlines() if q else []) if l.strip().startswith(("-", "*")))
    if n_q > 4 or len(spec.get("crew") or []) > 6:
        missing.append("a smaller scope: at most 4 questions (or 6 crew workers) per run; split the rest into another spec")
    return missing
