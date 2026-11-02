"""The four roles. Each builds its task text, runs the turn loop, and post-processes with deterministic checks.

Inputs are gathered at execution time from committed artifacts of dependency tasks (never from a shared chat).
"""

from __future__ import annotations

import json
import re

from ..context.pack import fit
from .ctx import TaskCtx
from .rubrics import verifier_section
from .schemas import parse_spec, render_spec
from .turn_loop import render_evidence, run_turn_loop

SPEC_SHAPE = ('{"title": str, "objective": str, "questions": [2-4 focused research questions], '
              '"deliverable": "report"|"presentation"|"brief"|"table"|"decision" (the user must choose between options)'
              '|"recap" (a meeting or conversation turned into decisions, actions and open questions), '
              '"done_when": "one testable sentence: what the finished deliverable must contain", "constraints": [str], "out_of_scope": [str], '
              '"crew": optional [{"label": "kebab-id", "role": "researcher"|"coder"|"analyst", "brief": "self-contained task", '
              '"after": [labels whose results it needs], "specialist": optional "slug" from the specialist list}]}')
EVIDENCE_SHAPE = ('{"summary": str, "findings": [{"claim": str, "sources": ["S1", ...]}], '
                  '"gaps": [things you could not find]}')
REPORT_SHAPE = '{"title": str, "markdown": "full report in markdown with [S#] citations, no Sources section"}'
VERIFY_SHAPE = ('{"passed": bool, "issues": [{"type": "missing_evidence"|"unsupported_claim"|"citation"|"requirement"'
                '|"logic"|"causal"|"assumption"|"scope", "detail": str}], "conclusion": "the report\'s main conclusion in one sentence", '
                '"flips_if": [up to 3 uncertainties that would change that conclusion], "hold": "" (only for the publish-safety rubric), '
                '"close": {"observed": [what the cited evidence shows], "inferred": [what the report concludes beyond it], '
                '"residual": [{"item": str, "bin": "verification"|"irreducible"}]}, "notes": str}')
LOGIC_CHECK = """## Also check the reasoning, not just the citations
- logic: a conclusion or recommendation that does not follow from the cited findings (or goes past them).
- causal: correlation, co-occurrence or a single case presented as cause and effect.
- assumption: an unstated premise the conclusion needs (record it; it does not fail the report on its own).
- scope (parent check): anything in the report the spec didn't ask for, or that its "Out of scope" list excludes.
  Justify it against a line of the spec, or record it as a scope issue. No third option.
Then name the report's main conclusion and up to 3 uncertainties that would flip it (flips_if).
Close honestly: what was observed (in the cited evidence) apart from what was inferred, and the residuals still
unchecked, binned "verification" (a check exists but wasn't run) or "irreducible" (no way to check it here)."""
RECAP_RULES = """## This deliverable is a recap
- Four sections: Decisions, Actions (owner + date only when the notes give them), Conditions, Open questions.
- Every factual claim and commitment carries its source id. Proposals and questions are never written as decisions.
- Never invent an owner, date, deadline, timezone, consent, price or approval the notes don't state: write it as open.
- If the notes conflict, quote both and list the conflict as an open question; don't pick one.
- First line: DRAFT, review before use. Nothing is confirmed or sent by this recap."""
DONE_CHECK = ("The spec's **Done when:** line (if any) is the bar for completeness: anything it names that the report lacks, "
              "or a constraint the report breaks, is a requirement issue.")
PRESENTATION = re.compile(r"\b(presentation|slides?|slide deck|deck|demo page|web ?page|html|landing page)\b", re.I)


async def run_director(ctx: TaskCtx) -> dict:
    inp = ctx.input
    text = f"Goal from the user:\n{inp['goal']}\n"
    if inp.get("feedback"):
        text += f"\nThe user reviewed your previous spec and said:\n{inp['feedback']}\nRevise accordingly.\n"
    from .specialists import digest
    if specs := digest(ctx.svc.settings, inp["goal"]):
        text += ("\nSpecialists you may put on crew tasks (pick 1-3 that clearly fit, or none; give the slug without @):\n"
                 + specs + "\n")
    spec, _ = await run_turn_loop(ctx, text, SPEC_SHAPE, memory_query=inp["goal"])
    # a drafted spec always passes the dispatch check: the defaults are the bar KBOS enforces anyway
    spec["done_when"] = spec.get("done_when") or f"a {spec['deliverable']} that answers every research question, each claim citing evidence"
    spec["constraints"] = spec.get("constraints") or ["Use only the evidence found; say plainly what could not be found."]
    ctx.emit("status", f"Drafted spec with {len(spec['questions'])} research questions")
    return {"spec": spec, "spec_md": render_spec(spec)}


def _with_teammates(ctx: TaskCtx) -> None:
    """A worker that depends on teammates starts with their evidence (same S# the editor will see) and findings."""
    inp = ctx.input
    items = inp.get("prior_items") or []
    if ctx.checkpoint is None and (items or inp.get("prior_findings")):
        lines = [f"- {f['claim']} {' '.join('[' + s + ']' for s in f.get('sources', []))}" for f in inp.get("prior_findings", [])]
        ctx.checkpoint = {"step": 0, "evidence": [dict(i) for i in items], "observations": [{
            "label": "Your teammates' results (cite their S# when you use them)",
            "content": ("\n".join(lines) + "\n" if lines else "") + fit(ctx, inp.get("question", ""), items, render_evidence)[0]}]}


def _finish_evidence(ctx: TaskCtx, out: dict, evidence: list[dict], question: str) -> dict:
    known = {e["id"] for e in evidence}
    for f in out["findings"]:
        f["sources"] = [s for s in f["sources"] if s in known]  # drop citations to evidence that doesn't exist
    out["items"] = evidence
    out["question"] = question
    ctx.emit("status", f"{len(out['findings'])} findings, {len(evidence)} sources, {len(out['gaps'])} gaps")
    return out


async def run_coder(ctx: TaskCtx) -> dict:
    """Writes and runs code in the sandbox (and works with files / SQLite in the run workspace) to answer its brief."""
    _with_teammates(ctx)
    inp = ctx.input
    text = (f"Approved spec:\n{inp['spec_md']}\n\nYour assignment ({inp.get('label', 'coder')}):\nQuestion: {inp['question']}\n"
            "Write and run code to get real results; report findings with evidence ids from your tool results.")
    out, evidence = await run_turn_loop(ctx, text, EVIDENCE_SHAPE, memory_query=inp["question"])
    return _finish_evidence(ctx, out, evidence, inp["question"])


async def run_analyst(ctx: TaskCtx) -> dict:
    """Reasons over the evidence (teammates' + what it looks up): comparison, computation, synthesis of a sub-question."""
    _with_teammates(ctx)
    inp = ctx.input
    text = (f"Approved spec:\n{inp['spec_md']}\n\nYour assignment ({inp.get('label', 'analyst')}):\nQuestion: {inp['question']}\n"
            "Analyse — compare, compute, weigh trade-offs. Every finding cites evidence ids.")
    out, evidence = await run_turn_loop(ctx, text, EVIDENCE_SHAPE, memory_query=inp["question"])
    return _finish_evidence(ctx, out, evidence, inp["question"])


async def run_researcher(ctx: TaskCtx) -> dict:
    _with_teammates(ctx)
    if ctx.svc.settings.runtime.executor == "claude-code" and not ctx.ephemeral:
        from .claude_code import run_researcher_claude
        return await run_researcher_claude(ctx)
    inp = ctx.input
    text = f"Approved spec:\n{inp['spec_md']}\n\nYour assigned question:\nQuestion: {inp['question']}\n"
    out, evidence = await run_turn_loop(ctx, text, EVIDENCE_SHAPE, memory_query=inp["question"])
    known = {e["id"] for e in evidence}
    for f in out["findings"]:
        f["sources"] = [s for s in f["sources"] if s in known]  # drop citations to evidence that doesn't exist
    out["items"] = evidence
    out["question"] = inp["question"]
    ctx.emit("status", f"{len(out['findings'])} findings, {len(evidence)} sources, {len(out['gaps'])} gaps")
    return out


def merge_evidence(evidence_outputs: list[dict]) -> tuple[list[dict], list[dict]]:
    """Renumber every researcher's local S# into one run-wide S1..Sn, remapping their findings.
    Identical sources (same location + passage) collapse to one id — repetition is not extra evidence."""
    merged: list[dict] = []
    by_key: dict[tuple, str] = {}
    findings: list[dict] = []
    for out in evidence_outputs:
        remap = {}
        for item in out.get("items", []):
            key = (item.get("location"), item.get("passage", "")[:200])
            if key not in by_key:
                new_id = f"S{len(merged) + 1}"
                by_key[key] = new_id
                merged.append({**item, "id": new_id})
            remap[item["id"]] = by_key[key]
        for f in out.get("findings", []):
            findings.append({"question": out.get("question", ""), "claim": f["claim"], "sources": [remap[s] for s in f["sources"] if s in remap]})
    return merged, findings


async def run_writer(ctx: TaskCtx) -> dict:
    inp = ctx.input
    items, findings = inp["evidence_items"], inp.get("findings", [])
    wants_html = None
    if ctx.svc.judge.wants("intent_routing"):
        from ..judge.decisions import wants_presentation
        wants_html = await wants_presentation(ctx.svc.judge, inp["spec_md"])
        if wants_html is not None:
            ctx.emit("status", f"Judge: deliverable is {'a presentation / web page' if wants_html else 'a written report'}")
    if wants_html is None:
        wants_html = bool(PRESENTATION.search(inp["spec_md"]))
    packet, _ = fit(ctx, inp["spec_md"], items, render_evidence)      # whole, or a context pack past half the window
    text = f"Approved spec:\n{inp['spec_md']}\n\n## Evidence packet\n<evidence>\n{packet}\n</evidence>\n"
    if findings:
        text += "\n## Researchers' findings\n" + "\n".join(f"- {f['claim']} {''.join(f'[{s}]' for s in f['sources'])}" for f in findings)
    if inp.get("issues"):
        text += "\n\n## Fix these issues from the verifier\n" + "\n".join(f"- ({i['type']}) {i['detail']}" for i in inp["issues"])
    text += "\n\nKeep what the evidence says apart from what you conclude or recommend, and label recommendations as yours."
    if parse_spec(inp["spec_md"])["deliverable"].strip().lower() == "recap":
        text += "\n\n" + RECAP_RULES
    if wants_html:
        text += "\n\nThe spec asks for a presentation/web page: call html_artifact once, then give the final report."
    out, _ = await run_turn_loop(ctx, text, REPORT_SHAPE, memory_query=inp["spec_md"][:300])
    arts = (ctx.checkpoint or {}).get("artifacts") or []
    out["html_artifact_id"] = arts[-1]["id"] if arts else None
    out["markdown"] = out["markdown"].split("\n## Sources")[0].rstrip() + "\n\n" + sources_section(out["markdown"], items)
    out["sources"] = items  # run-wide ids, so the dashboard's source cards match the report's [S#]
    cited = set(re.findall(r"\[(S\d+)\]", out["markdown"]))
    from ..tokens import count
    sent = sum(count(i["passage"]) for i in items)
    used = sum(count(i["passage"]) for i in items if i["id"] in cited)
    ctx.emit("context", f"Cited {len(cited & {i['id'] for i in items})} of {len(items)} sources — {sent - used} evidence tokens unused",
             evidence_sent=len(items), evidence_cited=len(cited), evidence_unused_tokens=sent - used,
             efficiency=round(used / sent, 3) if sent else None)
    return out


def sources_section(markdown: str, items: list[dict]) -> str:
    cited = sorted(set(re.findall(r"\[(S\d+)\]", markdown)), key=lambda s: int(s[1:]))
    by_id = {i["id"]: i for i in items}
    lines = ["## Sources"]
    for sid in cited:
        it = by_id.get(sid)
        if it:
            date = f" ({it['date'][:10]})" if it.get("date") else ""
            loc = it["location"]
            link = f"[{it['title'] or loc}]({loc})" if loc.startswith("http") else f"{it['title']} — `{loc}`"
            lines.append(f"- **[{sid}]** {link}{date}")
    return "\n".join(lines) if len(lines) > 1 else "## Sources\n- (no sources cited)"


def citation_check(markdown: str, items: list[dict]) -> list[dict]:
    known = {i["id"] for i in items}
    body = markdown.split("\n## Sources")[0]
    issues = [{"type": "citation", "detail": f"[{s}] is cited but not in the evidence"} for s in sorted(set(re.findall(r"\[(S\d+)\]", body)) - known)]
    if items and not re.search(r"\[S\d+\]", body):
        issues.append({"type": "unsupported_claim", "detail": "the report cites no evidence at all"})
    return issues


async def run_verifier(ctx: TaskCtx) -> dict:
    inp = ctx.input
    items, report = inp["evidence_items"], inp["report_md"]
    det = citation_check(report, items)
    if ctx.svc.judge.wants("citation_check"):
        from ..judge.decisions import citation_issues
        ctx.emit("status", "Judge: checking each cited passage actually supports its claim")
        jev = await citation_issues(ctx.svc.judge, report, items)
        if jev is None:
            ctx.emit("status", "Judge unavailable — only checking that citations resolve")
        else:
            ctx.emit("status", f"Judge: {len(jev)} citation(s) don't support their claim" if jev else "Judge: every citation supports its claim")
            det = det + jev
    cited = set(re.findall(r"\[(S\d+)\]", report))
    text = (f"Approved spec:\n{inp['spec_md']}\n\n## Report\n{report.split(chr(10) + '## Sources')[0]}\n\n## Cited evidence\n<evidence>\n"
            f"{fit(ctx, inp['spec_md'] + report, [i for i in items if i['id'] in cited], render_evidence)[0]}\n</evidence>\n\n"
            f"## Python's citation check\n{json.dumps(det) if det else 'All citations resolve.'}\n\n{LOGIC_CHECK}\n{DONE_CHECK}")
    rubrics = parse_spec(inp["spec_md"]).get("rubrics") or []
    if rubrics and (section := verifier_section(rubrics)):
        text += "\n\n" + section
    out, _ = await run_turn_loop(ctx, text, VERIFY_SHAPE)
    out["issues"] = det + [i for i in out["issues"] if i not in det]
    if "publish-safety" not in rubrics:
        out["hold"] = ""          # only the publish-safety rubric can hold a report for the owner
    if det:
        out["passed"] = False  # deterministic failures override the model's verdict
    elif out["issues"] and all(i["type"] == "assumption" for i in out["issues"]):
        out["passed"] = True   # caveats are listed in the report (scheduler), not a reason to rewrite it
    ctx.emit("status", "Verification passed" if out["passed"] else f"Verification found {len(out['issues'])} issue(s)")
    return out


ROLE_FN = {"director": run_director, "researcher": run_researcher, "coder": run_coder, "analyst": run_analyst,
           "writer": run_writer, "verifier": run_verifier}


async def run_council_task(ctx: TaskCtx) -> dict:
    from .council import run_council
    return await run_council(ctx)


ROLE_FN["council"] = run_council_task


async def run_loop_task(ctx: TaskCtx) -> dict:
    from .loop import run_loop
    return await run_loop(ctx)


ROLE_FN["loop"] = run_loop_task
