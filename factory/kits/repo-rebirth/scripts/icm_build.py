#!/usr/bin/env python3
"""
icm_build.py — turn any repo into a ready-to-run ICM workspace that rebuilds it.

Follows the workspace-builder in the ICM paper (§4.4), as five steps:
  1 discovery     read code facts from the repo (repo_facts.py; nothing executed)
  2 mapping       choose stages from what the code actually contains
                  (no data model → no data stage; no screens → no screens stage)
  3 scaffolding   write the router, routing, contracts, references, config
  4 questionnaire write setup/questionnaire.md for the person who'll run it
  5 validation    audit the result with icm_audit.py; refuse to finish if it fails

The workspace is model-agnostic and needs nothing from RRS to run: open it in
Claude Code (CLAUDE.md), Codex (AGENTS.md) or any agent and work stage by stage.

Usage:
    python icm_build.py <github-url | owner/repo | dir | archive.tar.gz> --name NewName
        [--out <dir>] [--subdir path] [--force]
Exit: 0 built and validated, 1 validation failed, 2 refused (RED safety findings).
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import icm  # noqa: E402
import icm_audit  # noqa: E402
import quick_prompt  # noqa: E402
import repo_facts  # noqa: E402

FACTORY = Path(__file__).resolve().parent.parent


def table(headers: list[str], rows: list[list[str]]) -> str:
    return "\n".join(["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers),
                      *["| " + " | ".join(str(c).replace("|", "\\|") for c in r) + " |" for r in rows]])


def contract(title, job, inputs, process, outputs, human, verify=None) -> str:
    L = [f"# {title}", "", job, "", "## Inputs", table(["Layer", "Path", "Sections", "Why"],
         [[l, f"`{p}`" + (" (optional)" if o else ""), s, w] for l, p, s, w, o in inputs]),
         "", "## Process", *[f"{i}. {x}" for i, x in enumerate(process, 1)], "",
         "## Outputs", table(["Path", "What"], [[f"`{p}`" + (" (optional)" if o else ""), w] for p, w, o in outputs])]
    if verify:
        L += ["", "## Verify", *[f"- {v}" for v in verify]]
    L += ["", "## Human check", *[f"- {h}" for h in human], ""]
    return "\n".join(L)


def I(layer, path, why, sections="all", optional=False):
    return (layer, path, sections, why, optional)


def O(path, what, optional=False):
    return (path, what, optional)


def plan(f: dict, name: str) -> list[dict]:
    """Step 2, mapping: one stage per milestone the code actually needs."""
    pages = [r for r in f.get("routes", []) if r["kind"] == "page"]
    apis = [r for r in f.get("routes", []) if r["kind"] == "api"]
    cmds = [c for c in f.get("cli", []) if c["kind"] != "flag"]
    models = f.get("models", [])
    integ = f.get("integrations", [])
    envs = f.get("env", {}).get("declared", []) + f.get("env", {}).get("used_in_code", [])
    behav = f.get("behaviours", [])
    route = lambda r: f"{','.join(r.get('methods') or []) + ' ' if r.get('methods') else ''}{r['path']}"
    stages: list[dict] = []

    def prev() -> str:
        return f"../{stages[-1]['dir']}/output/report.md" if stages else ""

    def add(slug: str, title: str, job: str, inputs: list, process: list, refs: dict[str, str], verify: list, human: list):
        n = len(stages) + 1
        d = f"{n:02d}_{slug}"
        ins = ([I(4, prev(), "what the previous stage built and decided", "all")] if stages else []) + inputs
        stages.append({"dir": d, "title": f"Stage {n:02d} — {title}", "job": job, "inputs": ins, "process": process,
                       "refs": refs, "verify": verify, "human": human})

    add("scaffold", "Scaffold the project", "One job: create an empty, runnable project in the chosen stack with a passing test command.",
        [I(3, "../../_config/product.md", "name and purpose"), I(3, "../../_config/stack.md", "the stack to use"),
         I(3, "../../_config/conventions.md", "naming and structure"), I(3, "../../shared/brief.md", "stack and constraints", "Stack, Constraints")],
        ["Create the project in `../../product/` using `_config/stack.md`.", "Add the test runner, a lint/format command, `.gitignore` and `.env.example`.",
         "Write `output/report.md`: commands to run, folders created, decisions made."],
        {}, ["`../../product/` exists and its test command runs (zero tests is fine)."],
        ["Direction-setting stage: check the stack and structure now. Changing it later is a rewrite."])
    if models:
        add("data", "Data layer", "One job: implement the data model and its storage, nothing else.",
            [I(3, "references/models.md", "every model and field the original has"), I(3, "../../shared/brief.md", "data model", "Data model"),
             I(4, "../../product/", "the project so far")],
            ["Implement each model in `references/models.md` with schema or migrations.", "Add create/read/update/delete tests for each model.",
             "Write `output/report.md`: models built, fields changed or dropped and why."],
            {"models.md": "# Data models\n\n" + table(["Model", "Fields", "Seen in"], [[m["name"], ", ".join(m.get("fields", [])[:20]) or "to design", m.get("source", "")] for m in models])},
            ["Every model in `references/models.md` exists in the product, or the report says why not."],
            ["Light review: confirm no field you need was dropped."])
    if apis or cmds:
        refs = {}
        if apis:
            refs["api.md"] = "# API surface\n\n" + table(["Endpoint", "Kind"], [[f"`{route(r)}`", r["kind"]] for r in apis])
        if cmds:
            refs["commands.md"] = "# Commands\n\n" + "\n".join(f"- `{c['name']}`" for c in cmds)
        add("core", "Core logic", "One job: implement the API endpoints and/or commands with tests, using the data layer.",
            [I(3, "references/api.md", "endpoints and methods", optional=not apis), I(3, "references/commands.md", "commands", optional=not cmds),
             I(3, "../../shared/acceptance.md", "behaviours to satisfy", "Behaviours"), I(4, "../../product/", "the project so far")],
            ["Implement every endpoint/command in the references, one test each.", "Keep business rules out of handlers so later stages can reuse them.",
             "Write `output/report.md`: what's implemented, what's stubbed, open questions."],
            refs, ["Each endpoint and command in the references has a passing test."],
            ["Light review."])
    if pages:
        add("screens", "Screens", "One job: build every screen on top of the core logic, in your own visual identity.",
            [I(3, "references/screens.md", "screens to build"), I(3, "../../_config/product.md", "name and voice"),
             I(4, "../../product/", "the project so far")],
            ["Build each screen in `references/screens.md`.", "Use your own copy, colours and logo; never the original's.",
             "Write `output/report.md` with a line per screen."],
            {"screens.md": "# Screens\n\n" + "\n".join(f"- `{r['path']}`" for r in pages)},
            ["Every screen in `references/screens.md` renders without errors."],
            ["Look at each screen before integrations go in."])
    if integ or envs:
        add("integrations", "Integrations", "One job: connect the external services behind interfaces that tests can stub.",
            [I(3, "references/integrations.md", "services and environment variables"), I(4, "../../product/", "the project so far")],
            ["Wrap each service behind an interface; add a stub for tests.", "Read configuration only from environment variables; list each in the README and `.env.example`.",
             "Write `output/report.md`: services connected, variables added."],
            {"integrations.md": "# Integrations\n\n" + "\n".join(f"- {i}" for i in integ) +
             ("\n\n## Environment variables\n" + "\n".join(f"- `{e}`" for e in envs) if envs else "")},
            ["No secret values are committed; every variable is documented."],
            ["Light review: check no real keys ended up in the code."])
    add("acceptance", "Acceptance", "One job: prove every behaviour in the acceptance checklist, and fix what fails.",
        [I(3, "../../shared/acceptance.md", "the checklist"), I(4, "../../product/", "the finished product")],
        ["Turn each unchecked item into a test; make it pass.", "Tick items in a copy at `output/acceptance.md`; never edit the shared original.",
         "Write `output/report.md`: pass/fail per item, with the test name."],
        {}, ["Every item in `output/acceptance.md` is ticked and backed by a named test."],
        ["Alignment stage: compare the product against the brief before shipping."])
    add("ship", "Ship", "One job: make the project runnable by a stranger from the README alone.",
        [I(4, "../../product/", "the finished product"), I(3, "../../shared/constraints.md", "clean-room and brand rules")],
        ["Write the README: setup, run, test, every environment variable.", "Search the product for the original's name, copy and assets; remove any you find.",
         "Write `output/report.md`: release notes and anything left undone."],
        {}, ["README covers setup, run, test and every variable; the original's name appears nowhere in the product."],
        ["Final review before anything is published. You decide what ships."])
    return stages


def build(facts: dict, name: str, out: Path) -> dict:
    stages = plan(facts, name)
    prompts = quick_prompt.render(facts, name, keep_name=False)
    orig = facts.get("name", "")
    kind = quick_prompt.kind_of(facts)
    out.mkdir(parents=True, exist_ok=True)

    def w(rel: str, text: str):
        p = out / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")

    # Layer 0 — small router, mirrored for agents that read AGENTS.md
    rows = [[f"`stages/{s['dir']}/`", s["job"].replace("One job: ", "")] for s in stages]
    router = "\n".join([f"# {name} build workspace (Layer 0)", "",
                        f"Rebuilds {('an' if kind[0] in 'aeiou' else 'a')} {kind} from scratch, stage by stage, as **{name}**.",
                        "Work the stages in number order. In each one, read its `CONTEXT.md`, load only the files its Inputs table lists,",
                        "write what its Outputs table says, then stop for the human check.", "",
                        table(["Where", "What"], [["`CONTEXT.md`", "which stage handles what"], ["`stages/`", "one folder per stage: contract, references, output"],
                                                  ["`_config/`", "product, stack and conventions (set once)"], ["`shared/`", "the brief, acceptance checklist and constraints"],
                                                  ["`product/`", "the code being built"], ["`setup/questionnaire.md`", "answer these before stage 01"]]),
                        "", "Never copy code, text or assets from any existing implementation."])
    w("CLAUDE.md", router)
    w("AGENTS.md", "Read CLAUDE.md. It is the router for this workspace.")
    # Layer 1
    w("CONTEXT.md", "\n".join(["# Routing (Layer 1)", "", table(["Stage", "One job"], rows), "",
                               "If a stage's output is wrong, check three things in order: its contract, the inputs it loaded, its human check.",
                               "Edit a stage's `output/` before the next stage runs and the next stage uses your version."]))
    # Layer 3 — factory
    stack = quick_prompt.stack_line(facts) or "your choice"
    w("_config/product.md", f"# Product\n\n- Name: {name}\n- Kind: {kind}\n- Purpose: {(facts.get('description') or 'see shared/brief.md').strip()}\n"
                            f"- Never use the name \"{orig}\" or its branding.\n")
    w("_config/stack.md", f"# Stack\n\nRecommended (from the original's code): {stack}.\n\nChange this before stage 01 if you prefer another stack; every later stage follows it.\n")
    conv = FACTORY / "_config" / "style.md"
    w("_config/conventions.md", conv.read_text(encoding="utf-8") if conv.exists() else "# Conventions\n\nYour naming, structure and comment rules.\n")
    w("shared/brief.md", prompts["prompt.full.md"])
    acc = [f"- [ ] {b}" for b in facts.get("behaviours", [])] or ["- [ ] Core flows work end to end and are tested"]
    w("shared/acceptance.md", "# Acceptance checklist\n\n## Behaviours\n" + "\n".join(acc) + "\n")
    w("shared/constraints.md", "# Constraints\n\n- Write all code from scratch. Never copy code, comments, text or assets from the original.\n"
                               f"- Use the name {name} and your own visual identity.\n- No telemetry or network calls beyond the listed integrations.\n"
                               "- Secrets only in environment variables; never commit them.\n")
    w("shared/facts.json", json.dumps({k: facts.get(k) for k in ("stack", "routes", "cli", "models", "integrations", "env", "behaviours", "languages")}, indent=2))
    # setup questionnaire (step 4)
    w("setup/questionnaire.md", "\n".join(["# Before stage 01", "", "Answer these by editing the files named. Every later stage reads them.", "",
                                            table(["Question", "Where the answer goes"], [
                                                ["Is the product name final?", "`_config/product.md`"],
                                                [f"Keep the recommended stack ({stack}) or change it?", "`_config/stack.md`"],
                                                ["Any naming or folder conventions of your own?", "`_config/conventions.md`"],
                                                ["Anything in the brief you don't want built?", "`shared/brief.md` (delete it there)"],
                                                ["Extra behaviours you need?", "`shared/acceptance.md`"]])]))
    # Layer 2 + per-stage Layer 3 + Layer 4 handoff folders
    for s in stages:
        w(f"stages/{s['dir']}/CONTEXT.md", contract(s["title"], s["job"], [i for i in s["inputs"] if i[1]], s["process"],
                                                    [O("output/report.md", "what was built and decided"),
                                                     *([O("output/acceptance.md", "the ticked checklist")] if s["dir"].endswith("acceptance") else [])],
                                                    s["human"], s["verify"]))
        for fn, text in s["refs"].items():
            w(f"stages/{s['dir']}/references/{fn}", text)
        (out / "stages" / s["dir"] / "output").mkdir(parents=True, exist_ok=True)
    (out / "product").mkdir(exist_ok=True)
    w("product/.gitkeep", "")
    meta = {"built_by": "repo-rebirth icm_build.py", "built_at": datetime.now(timezone.utc).isoformat(),
            "source": facts.get("source", {}).get("full_name") or facts.get("source", {}).get("label"),
            "stages": [s["dir"] for s in stages], "safety": facts.get("safety", {}).get("verdict")}
    w(".icm-build.json", json.dumps(meta, indent=2))
    return {"stages": [s["dir"] for s in stages], "meta": meta}


def main() -> int:
    ap = argparse.ArgumentParser(description="Repo → ICM build workspace")
    ap.add_argument("target")
    ap.add_argument("--name", required=True)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--subdir")
    ap.add_argument("--force", action="store_true", help="overwrite an existing output folder")
    ap.add_argument("--rights", choices=["own", "licence", "license"],
                    help="required: 'own' (you made it) or 'licence' (its open-source licence allows a rebuild)")
    a = ap.parse_args()

    print("1/5 discovery: reading code facts (nothing is cloned or executed)…", file=sys.stderr)
    src = repo_facts.open_source(a.target, a.subdir, "HEAD")
    facts = repo_facts.extract(src, 80)
    if facts["safety"]["verdict"] == "RED":
        print("Refused: the safety scan found RED findings. A workspace that rebuilds this would reproduce them.", file=sys.stderr)
        for x in facts["safety"]["findings"]:
            if x["severity"] == "RED":
                print(f"  - {x['rule']} in {x['path']}: {x['why']}", file=sys.stderr)
        return 2
    import guardrails
    gate = guardrails.rights_check({"license": "licence"}.get(a.rights, a.rights), facts.get("licence"), facts.get("game"),
                                   interactive=sys.stdin.isatty())
    print(gate["message"], file=sys.stderr)
    if not gate["ok"]:
        return 2
    slug = re.sub(r"[^a-z0-9]+", "-", a.name.lower()).strip("-") or "workspace"
    out = (a.out or Path.cwd() / f"{slug}-workspace").resolve()
    if out.exists() and any(out.iterdir()) and not a.force:
        print(f"{out} exists and isn't empty (use --force to overwrite).", file=sys.stderr)
        return 1
    if a.force and out.exists():
        shutil.rmtree(out)
    print("2/5 mapping and 3/5 scaffolding…", file=sys.stderr)
    res = build(facts, a.name, out)
    print("4/5 questionnaire written to setup/questionnaire.md", file=sys.stderr)
    print("5/5 validation: auditing the new workspace…", file=sys.stderr)
    rep = icm_audit.audit(out, {})
    report = icm_audit.to_md(rep)
    (out.parent / f"{out.name}.audit.md").write_text(report, encoding="utf-8")   # beside, never inside
    ok = all(rep["rules_passed"].values()) and rep["counts"]["partial"] == 0 and not rep["modified_during_audit"]
    print(f"\n{'Built' if ok else 'Built but FAILED validation'}: {out}", file=sys.stderr)
    print(f"Stages: {', '.join(res['stages'])}", file=sys.stderr)
    print(f"Audit: {sum(rep['rules_passed'].values())}/4 rules, {rep['counts']['complete']}/{len(rep['stages'])} stages complete "
          f"→ {out.parent / (out.name + '.audit.md')}", file=sys.stderr)
    print(f"Next: answer {out / 'setup/questionnaire.md'}, then open the folder in your agent and start at stage 01.", file=sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
