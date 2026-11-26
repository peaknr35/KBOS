#!/usr/bin/env python3
"""
rrs.py — the Repo-Rebirth orchestrator. One command drives all 13 stages.

v2 needed a human at every one of 13 review gates. v3 runs the stages
itself and stops only where a stop is actually needed.

Modes (set at init, change any time with `rrs.py mode <m>`):
  manual    stop after every stage for `rrs.py approve <stage>`
  guarded   (default) auto-advance whenever a stage's objective gate passes;
            human touchpoints: scan YELLOW, spec review, signature, deploy
  auto      only hard stops + the two things software must never do for you:
            sign the clean-room certificate, and run the deploy

Hard stops in every mode: scan RED, copy-detection FAIL, ledger tampering,
broken clean-room window, NOT CERTIFIABLE certificate.

Stages that need writing (spec, architecture, the rebuild itself, test
outputs, launch copy) are AGENT tasks: rrs.py writes a task card telling
the agent exactly what to read and write, then validates the result when
`run` is called again. The agent (Claude) loops: run → do task → run.

Commands:
    rrs.py init <url|owner/repo> --name NEW_NAME [--mode guarded] [--original-name NAME]
           [--project DIR] [--author NAME] [--license MIT] [--online] [--commercial]
    rrs.py run [--slug S] [--until 04]
    rrs.py status [--slug S]
    rrs.py approve <stage> --note "why" [--ack copy|ip|license] [--override-red]
    rrs.py done <stage>                     # agent signals a task is finished
    rrs.py sign --name "Full Name"          # human signs the certificate
    rrs.py mode <manual|guarded|auto>
    rrs.py quick <url|owner/repo|.../tree/ref/subdir|dir|archive> --name NEW [--llm auto] [--subdir path]
    rrs.py library [search]

Exit codes for `run`: 0 complete, 10 waiting on agent, 11 waiting on human, 2 hard stop.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
WS = HERE.parent
sys.path.insert(0, str(HERE))
import icm  # noqa: E402
import ledger  # noqa: E402

CONFIG_KEYS = {   # every key here is read by the code; setup/questionnaire.md asks exactly these
    "author": ("Your name for licenses and certificate signatures", "Your Name"),
    "license": ("Default license for rebuilds (SPDX id)", "MIT"),
    "mode": ("Default autonomy: manual, guarded or auto", "guarded"),
    "projects_root": ("Folder where rebuilds are created", "~/projects"),
    "deploy_target": ("Deploy target written into deploy.sh: vercel, cloudflare, fly or vps", "vercel"),
    "online": ("Use online lookups (OSV malware DB, registry licenses): true/false", False),
    "commercial": ("Rebuilds are for commercial use by default: true/false", False),
    "skip_reviews": ("Skip stage 10 review mining: true/false", False),
}

STAGES = ["01_fetch", "02_scan", "03_recon", "04_understand", "05_design", "06_architect", "07_rebuild",
          "08_verify", "09_parity", "10_improve", "11_brand", "12_launch", "13_deploy"]
PASS, SKIP, WAIT_AGENT, WAIT_HUMAN, STOP = "PASS", "SKIP", "WAIT_AGENT", "WAIT_HUMAN", "STOP"
SPEC_MIN_COVERAGE = 70
REVIEW_STAGES = {"guarded": {"04_understand"}, "manual": set(STAGES), "auto": set()}


# ------------------------------------------------------------------ helpers

def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def slugify(target: str) -> str:
    t = re.sub(r"^https?://", "", target.strip().rstrip("/"))
    t = t.replace("github.com/", "")
    return re.sub(r"[^A-Za-z0-9]+", "-", t).strip("-").lower()[:60]


RIGHTS_ARG_HELP = ("required for a whole-product rebuild: 'own' (you made it) or 'licence' (its open-source "
                   "licence allows it). Games: 'own' only. Not sure? Use `investigate` on one feature instead.")


def runs_dir() -> Path:
    """Run data lives OUTSIDE the skill folder (plugin installs can be read-only).
    Override with RRS_HOME."""
    return Path(os.environ.get("RRS_HOME", Path.home() / "repo-rebirth-workspace")).expanduser() / "runs"


def load(slug: str | None) -> tuple[dict, Path]:
    if not slug:
        cands = sorted(runs_dir().glob("*/state.json"), key=lambda p: p.stat().st_mtime)
        if not cands:
            raise SystemExit("No run found. Start one with: rrs.py init <target> --name <NewName>")
        p = cands[-1]
    else:
        p = runs_dir() / slug / "state.json"
        if not p.exists():
            raise SystemExit(f"No run '{slug}'")
    return json.loads(p.read_text(encoding="utf-8")), p.parent


def save(st: dict, R: Path) -> None:
    (R / "state.json").write_text(json.dumps(st, indent=2), encoding="utf-8")


def out(R: Path, stage: str) -> Path:
    d = R / "stages" / stage / "output"
    d.mkdir(parents=True, exist_ok=True)
    return d


def sh(script: str, *args, isolated: bool = False) -> subprocess.CompletedProcess:
    cmd = [sys.executable] + (["-I"] if isolated else []) + [str(HERE / script), *[str(x) for x in args]]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.stderr.strip():
        print("   " + r.stderr.strip().splitlines()[-1])
    return r


def variables(st: dict) -> dict[str, str]:
    return {"project": st["project"], "slug": st["slug"]}


def stage_obj(R: Path, stage: str) -> icm.Stage:
    d = R / "stages" / stage
    c = d / "CONTEXT.md"
    return icm.Stage(int(stage[:2]), stage, d, icm.parse_contract(c.read_text(encoding="utf-8"), str(d)) if c.exists() else None)


def card(st: dict, R: Path, stage: str, extra: str = "") -> str:
    """The agent's task card IS the stage contract, with paths resolved for this run.
    Edit the run's stages/<stage>/CONTEXT.md and the next card changes with it."""
    s = stage_obj(R, stage)
    c = s.contract
    v = variables(st)
    Lc = [f"# Agent task: {c.title}", "", c.job, "", f"Contract: {s.path / 'CONTEXT.md'}", "",
          "## Load exactly these (nothing else in the workspace)", "| Layer | File | Sections | Why |", "|---|---|---|---|"]
    for i in c.inputs:
        p = Path(os.path.normpath(icm.resolve(s.path, i.path, v)))
        Lc.append(f"| {i.layer} | `{p}`{'' if p.exists() else ' (not present)' if i.optional else ' (MISSING)'} | {i.sections} | {i.why} |")
    Lc += ["", "## Do", *[f"{n}. {x}" for n, x in enumerate(c.process, 1)], "", "## Produce",
           *[f"- `{os.path.normpath(icm.resolve(s.path, o.path, v))}`{' (optional)' if o.optional else ''}: {o.what}" for o in c.outputs]]
    if c.verify:
        Lc += ["", "## Checked automatically when you run `rrs.py run` again", *[f"- {x}" for x in c.verify]]
    if c.human:
        Lc += ["", "## Human check (not yours to do)", *[f"- {x}" for x in c.human]]
    if extra:
        Lc += ["", "## For this run", extra.strip()]
    d = R / "tasks"
    d.mkdir(exist_ok=True)
    p = d / f"{stage}.md"
    p.write_text("\n".join(Lc) + "\n", encoding="utf-8")
    return str(p)


def L(R: Path) -> Path:
    return R / "ledger.jsonl"


def has_event(R: Path, name: str) -> bool:
    return any(e["event"] == name for e in ledger.read(L(R)))


# ------------------------------------------------------------------ stages

def s01_fetch(st, R):
    if st.get("quarantine") and (Path(st["quarantine"]).exists() or st.get("sealed")):
        return PASS, "already fetched"
    q = R / "quarantine"
    o = out(R, "01_fetch")
    if st["kind"] in ("repo", "tarball"):
        extra = ["--from-tarball", st["target"]] if st["kind"] == "tarball" else []
        label = st["original_name"] if st["kind"] == "tarball" else st["target"]
        r = sh("fetch_repo.py", label, *extra, "--out", q, "--manifest-out", o, "--ledger", L(R))
        if r.returncode != 0:
            return STOP, f"fetch failed: {r.stderr.strip()[-300:]}"
        st["quarantine"] = str(next(q.glob("*-source")))
    else:
        dest = q / (slugify(st["target"]) + "-source")
        r = sh("fetch_app.py", st["target"], "--out", dest)
        if r.returncode != 0:
            return STOP, f"fetch failed: {r.stderr.strip()[-300:]}"
        for f in (dest / "manifest").glob("*"):
            shutil.copy(f, o / f.name)
        st["quarantine"] = str(dest)
        ledger.append(L(R), "fetch", {"source": st["target"], "quarantine": str(dest), "mode": "app"})
    return PASS, f"quarantined at {st['quarantine']}"


def s02_scan(st, R):
    o = out(R, "02_scan")
    args = [st["quarantine"], "--out", o]
    meta = out(R, "01_fetch") / "repo-meta.json"
    if meta.exists():
        args += ["--repo-meta", meta]
    allow = WS / "_config" / "scan-allow.json"
    if allow.exists():
        args += ["--allow", allow]
    if st.get("online"):
        args.append("--online")
    r = sh("scan_repo.py", *args, isolated=True)
    verdict = {0: "CLEAR", 1: "YELLOW", 2: "RED"}.get(r.returncode, "ERROR")
    ledger.append(L(R), "scan", {"verdict": verdict, "report_sha256": ledger.sha256_file(o / "scan-raw.json") if (o / "scan-raw.json").exists() else None})
    st["scan_verdict"] = verdict
    if verdict == "RED":
        if st["approvals"].get("02_scan", {}).get("override_red"):
            return PASS, "RED overridden by human (reason in ledger)"
        return STOP, f"scan RED — read {o / 'scan-report.md'}. Abort, or `rrs.py approve 02_scan --override-red --note \"why\"`"
    if verdict == "YELLOW" and st["mode"] != "auto" and "02_scan" not in st["approvals"]:
        return WAIT_HUMAN, f"scan YELLOW — review {o / 'scan-report.md'}, then `rrs.py approve 02_scan --note \"...\"`"
    if verdict == "ERROR":
        return STOP, "scanner error"
    return PASS, f"scan {verdict}" + (" (auto mode: YELLOW accepted — the pipeline never executes the source)" if verdict == "YELLOW" else "")


def rights_gate_stage(st, R):
    """Fetch and scan are safety checks and need no rights. Studying and rebuilding the product does.
    The source is in quarantine by now (read, never run), so its licence and engine are known."""
    import guardrails
    q = Path(st["quarantine"])
    meta = out(R, "01_fetch") / "repo-meta.json"
    lic = (json.loads(meta.read_text(encoding="utf-8")).get("license_spdx") if meta.exists() else None) or guardrails.licence_in(q)
    game = guardrails.detect_game(guardrails.list_paths(q), guardrails.deps_in(q))
    if not st.get("rights") and sys.stdin.isatty():
        st["rights"] = guardrails.ask_rights(context=f"Detected licence: {lic or 'none'}." + (f" Game detected: {game['engine']}." if game else ""))
    r = guardrails.rights_check(st.get("rights"), lic, game)
    ledger.append(L(R), "rights-check", {"rights": st.get("rights"), "licence": lic, "game": game, "ok": r["ok"]})
    if not r["ok"]:
        hint = "" if st.get("rights") else f" Then: rrs.py rights own|licence --slug {st['slug']} and rrs.py run again."
        return r["message"] + hint
    print(r["message"])
    return None


def s03_recon(st, R):
    stop = rights_gate_stage(st, R)
    if stop:
        return STOP, stop
    o = out(R, "03_recon")
    sh("recon_map.py", st["quarantine"], "--out", o)
    sh("repo_facts.py", st["quarantine"], "--out", o / "facts.json")
    return PASS, "recon map + code facts written"


def s04_understand(st, R):
    o = out(R, "04_understand")
    need = ["ARCHITECTURE.md", "SPEC.md", "DEPENDENCIES.md", "PROMPTS.md"]
    missing = [n for n in need if not (o / n).exists()]
    if missing:
        card_path = card(st, R, "04_understand", f"Still missing: {', '.join(missing)}.\n"
                     f"The spec must cover at least {SPEC_MIN_COVERAGE}% of the code facts.")
        return WAIT_AGENT, f"write the spec — task card: {card_path}"
    frozen = [e for e in ledger.read(L(R)) if e["event"] == "spec-frozen"]
    current = ledger.spec_hash(o)
    if frozen and frozen[-1]["data"]["spec_sha256"] == current:
        return PASS, f"spec frozen ({current[:12]})"
    if frozen and st.get("sealed"):
        return STOP, "spec changed after the source was sealed — revert it, or start a new run (the frozen spec is what the certificate attests)"
    facts = out(R, "03_recon") / "facts.json"
    if facts.exists():
        import prompt_score
        spec_text = "\n".join((o / n).read_text(encoding="utf-8") for n in ledger.SPEC_FILES if (o / n).exists())
        res = prompt_score.score(json.loads(facts.read_text(encoding="utf-8")), spec_text)
        (o / "spec-coverage.md").write_text(prompt_score.to_md(res, "Spec coverage vs code facts"), encoding="utf-8")
        if res["coverage"] is not None and res["coverage"] < SPEC_MIN_COVERAGE:
            return WAIT_AGENT, (f"spec covers {res['coverage']}% of the detected code facts (need {SPEC_MIN_COVERAGE}%). "
                                f"Missing: {', '.join(res['missing_top'][:6])} — see {o / 'spec-coverage.md'}")
    r = sh("spec_lint.py", "--spec", o, "--source", st["quarantine"], "--out", o, "--ledger", L(R), "--freeze")
    if r.returncode != 0:
        return WAIT_AGENT, f"spec lint failed — fix per {o / 'spec-lint.md'}, then run again"
    return PASS, f"spec passes lint and is frozen ({current[:12]})"


def s05_design(st, R):
    q = Path(st["quarantine"])
    if not (any(q.rglob("*.css")) or any(q.rglob("*.html"))):
        return SKIP, "no CSS/HTML in source"
    sh("tokens_extract.py", q, "--out", out(R, "05_design"))
    return PASS, "tokens extracted"


def s06_architect(st, R):
    o = out(R, "06_architect")
    if not (o / "architecture.md").exists():
        card_path = card(st, R, "06_architect", "Do not read the quarantine in this stage.")
        return WAIT_AGENT, f"write the rebuild plan — task card: {card_path}"
    return PASS, "architecture plan present"


def s07_rebuild(st, R):
    o = out(R, "07_rebuild")
    proj = Path(st["project"])
    if not st.get("sealed"):
        e = ledger.seal(L(R), Path(st["quarantine"]), R / "vault")
        st["sealed"] = e["data"]["archive"]
        save(st, R)
    if not has_event(R, "rebuild-start"):
        ledger.append(L(R), "rebuild-start", {"project": str(proj)})
    if "07_rebuild" not in st.get("agent_done", []):
        card_path = card(st, R, "07_rebuild", f"The source is sealed at {st['sealed']} and is not on disk. Never unseal it.\n"
                     f"Build at {proj}. License: {st['license']} ({st['author']}). When finished: `rrs.py done 07_rebuild`, then `rrs.py run`.")
        return WAIT_AGENT, f"build the rebuild — task card: {card_path}"
    sh("sbom.py", proj, "--out", o / "sbom.json", *(["--online"] if st.get("online") else []))
    lic = sh("license_compat.py", "--sbom", o / "sbom.json", "--license", st["license"], "--out", o / "license-compat.md")
    cp = sh("copy_detect.py", "--source", st["sealed"], "--rebuild", proj, "--out", o / "copy")
    verdict = {0: "PASS", 1: "REVIEW", 2: "FAIL"}[cp.returncode]
    ledger.append(L(R), "copy-detect", {"verdict": verdict, "report_sha256": ledger.sha256_file(o / "copy" / "copy-report.json")})
    if verdict == "FAIL":
        st["agent_done"] = [s for s in st["agent_done"] if s != "07_rebuild"]
        return WAIT_AGENT, f"copy-detection FAIL — rewrite the files in {o / 'copy/copy-report.md'} from the spec, then `rrs.py done 07_rebuild`"
    if lic.returncode != 0:
        st["agent_done"] = [s for s in st["agent_done"] if s != "07_rebuild"]
        return WAIT_AGENT, f"license conflicts — swap the deps listed in {o / 'license-compat.md'}"
    if verdict == "REVIEW" and st["mode"] != "auto" and "copy" not in st.get("acks", {}):
        return WAIT_HUMAN, f"copy-detection REVIEW — read {o / 'copy/copy-report.md'}; `rrs.py approve 07_rebuild --ack copy --note \"why it's fine\"`"
    return PASS, f"rebuild done; copy {verdict}; licenses OK"


def s08_verify(st, R):
    o = out(R, "08_verify")
    exp, act = o / "expected", o / "actual"
    if "08_verify" not in st.get("agent_done", []) or not any(exp.rglob("*")):
        card_path = card(st, R, "08_verify", f"Feature slug = the SPEC.md heading lowercased with dashes, e.g. add-note__basic.json.\n"
                     f"Run the rebuild at {st['project']}. Then `rrs.py done 08_verify` and `rrs.py run`.")
        return WAIT_AGENT, f"produce verify cases — task card: {card_path}"
    r = sh("verify_diff.py", "--expected", exp, "--actual", act, "--out", o)
    if r.returncode != 0:
        st["agent_done"] = [s for s in st["agent_done"] if s != "08_verify"]
        return WAIT_AGENT, f"behaviour mismatches — fix the rebuild per {o / 'verify-report.md'}"
    return PASS, "all verify cases match"


def s09_parity(st, R):
    sh("parity_score.py", "--spec", out(R, "04_understand") / "SPEC.md",
       "--verify", out(R, "08_verify") / "verify-report.md", "--out", out(R, "09_parity"))
    return PASS, "parity scored"


def s10_improve(st, R):
    if st.get("skip_reviews"):
        return SKIP, "review mining disabled"
    args = ["--product-name", st["original_name"], "--hn-query", st["original_name"],
            "--reddit-query", st["original_name"], "--out", out(R, "10_improve")]
    if st["kind"] == "repo":
        args += ["--github", st["target"].split("github.com/")[-1].strip("/")]
    sh("reviews_mine.py", *args)
    return PASS, "reviews mined (sources without network/tokens are skipped and noted)"


def s11_brand(st, R):
    o = out(R, "11_brand")
    proj = Path(st["project"])
    r = sh("rebrand_sweep.py", "--project", proj, "--original-name", st["original_name"],
           "--new-name", st["new_name"], "--apply", "--out", o)
    if r.returncode != 0:
        return WAIT_AGENT, f"leftover references to the original — resolve {o / 'sweep-manual.md'}, then run again"
    sh("ip_risk.py", "--source", st["sealed"], "--original-name", st["original_name"], "--new-name", st["new_name"],
       "--copy-report", out(R, "07_rebuild") / "copy" / "copy-report.json", "--ledger", L(R),
       "--repo-meta", out(R, "01_fetch") / "repo-meta.json", *(["--commercial"] if st.get("commercial") else []),
       "--out", o)
    cert = o / "clean-room-cert.md"
    signed = [e for e in ledger.read(L(R)) if e["event"] == "sign"]
    if not (cert.exists() and signed and signed[-1]["data"]["cert_sha256"] == ledger.sha256_file(cert)):
        c = sh("clean_room_cert.py", "--project", proj, "--manifest", out(R, "01_fetch") / "fetch-manifest.md",
               "--scan", out(R, "02_scan") / "scan-raw.json", "--ledger", L(R),
               "--copy-report", out(R, "07_rebuild") / "copy" / "copy-report.json",
               "--ip-risk", o / "ip-risk.md", "--spec-lint", out(R, "04_understand") / "spec-lint.md",
               "--sbom", out(R, "07_rebuild") / "sbom.json", "--license-compat", out(R, "07_rebuild") / "license-compat.md",
               "--author", st["author"], "--license", st["license"], "--project-name", st["new_name"], "--out", cert)
        if c.returncode != 0:
            return STOP, f"certificate NOT CERTIFIABLE — see blockers at the top of {cert}"
        tier = (re.search(r"## Tier:\s*(\w+)", (o / "ip-risk.md").read_text(encoding="utf-8")) or [None, "?"])[1]
        return WAIT_HUMAN, (f"certificate ready (IP tier {tier}; read {o / 'ip-risk.md'} and {o / 'counsel-brief.md'}). "
                            f"Sign it yourself: `rrs.py sign --name \"Your Full Name\"`")
    return PASS, f"signed by {signed[-1]['data']['name']}"


def s12_launch(st, R):
    o = out(R, "12_launch")
    if not ((o / "landing.html").exists() and (o / "listing.json").exists()):
        card_path = card(st, R, "12_launch")
        return WAIT_AGENT, f"write launch assets — task card: {card_path}"
    c = sh("contrast_check.py", o / "landing.html", "--out", o / "contrast-report.md")
    l = sh("listing_lint.py", o / "listing.json", "--out", o / "listing-lint.md")
    if c.returncode != 0 or l.returncode != 0:
        return WAIT_AGENT, f"launch checks failed — see {o / 'contrast-report.md'} and {o / 'listing-lint.md'}"
    return PASS, "contrast + listing pass"


def s13_deploy(st, R):
    acks = [f"{k}={v}" for k, v in st.get("acks", {}).items()]
    r = sh("preflight.py", "--run", R, "--project", st["project"], "--ledger", L(R),
           *sum((["--ack", x] for x in acks), []), "--deploy-target", st.get("deploy_target", "vercel"))
    o = out(R, "13_deploy")
    if r.returncode != 0:
        return WAIT_HUMAN, f"preflight BLOCKED — see {o / 'preflight.md'}"
    return WAIT_HUMAN, f"preflight PASS. Review and run it yourself: {o / 'deploy.sh'}"


STEP = dict(zip(STAGES, [s01_fetch, s02_scan, s03_recon, s04_understand, s05_design, s06_architect,
                         s07_rebuild, s08_verify, s09_parity, s10_improve, s11_brand, s12_launch, s13_deploy]))


# ------------------------------------------------------------------ commands

def config_dir() -> Path:
    return runs_dir().parent / "config"


def load_config() -> dict:
    """Your settings ($RRS_HOME/config/config.json) over the factory defaults."""
    cfg = {k: v[1] for k, v in CONFIG_KEYS.items()}
    for p in (WS / "_config" / "config.json", config_dir() / "config.json"):
        if p.exists():
            cfg.update({k: v for k, v in json.loads(p.read_text(encoding="utf-8")).items() if k in CONFIG_KEYS})
    return cfg


RUN_ROUTER = """# Run: {slug} (Layer 0)

Rebuilding **{original}** as **{new}** · mode `{mode}` · project `{project}`

This folder is a complete ICM workspace. Stages run in number order; each
`stages/NN_name/CONTEXT.md` says what it reads, does and writes. Outputs land
in that stage's `output/`. Edit any output before the next stage runs and the
next stage uses your version (`rrs.py status` shows what that made stale).

| Where | What |
|---|---|
| `CONTEXT.md` | which stage handles what |
| `stages/` | the 13 stage contracts, references and outputs |
| `_config/` | your settings, frozen for this run |
| `shared/rules.md` | hard rules for every stage |
| `run.json` | what this run is (fixed at start) |
| `ledger.jsonl` | tamper-evident record of everything that happened |
| `tasks/` | agent task cards, generated from the contracts |

Drive it with rrs.py from the Repo-Rebirth skill: `rrs.py run --slug {slug}`.
"""

RUN_ROUTING = """# Routing (Layer 1)

| Stage | One job | Who |
|---|---|---|
{rows}

Next step: `rrs.py run --slug {slug}`. What's stale after edits: `rrs.py status --slug {slug}`.
"""

WHO = {"04_understand": "agent", "06_architect": "agent", "07_rebuild": "agent + scripts", "08_verify": "agent + script",
       "11_brand": "scripts + you sign", "12_launch": "agent + scripts", "13_deploy": "script + you deploy"}


def instantiate(R: Path, st: dict) -> None:
    """Configure the factory, not the product: copy contracts, references, rules and a frozen
    config snapshot into the run, so every run is a self-contained, portable ICM workspace."""
    for s in STAGES:
        src, dst = WS / "stages" / s, R / "stages" / s
        dst.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src / "CONTEXT.md", dst / "CONTEXT.md")
        if (src / "references").is_dir():
            shutil.copytree(src / "references", dst / "references", dirs_exist_ok=True)
        (dst / "output").mkdir(exist_ok=True)
    shutil.copytree(WS / "shared", R / "shared", dirs_exist_ok=True)
    (R / "tasks").mkdir(exist_ok=True)
    cfg_src = config_dir() if (config_dir() / "config.json").exists() else WS / "_config"
    shutil.copytree(cfg_src, R / "_config", dirs_exist_ok=True)
    for f in ("stack.md", "style.md", "license.md", "brand.md", "sources.md"):   # fill gaps from factory defaults
        if not (R / "_config" / f).exists() and (WS / "_config" / f).exists():
            shutil.copy2(WS / "_config" / f, R / "_config" / f)
    rows = []
    for s in STAGES:
        c = icm.parse_contract((R / "stages" / s / "CONTEXT.md").read_text(encoding="utf-8"))
        rows.append(f"| `{s}` | {c.job.replace('One job: ', '')[:90]} | {WHO.get(s, 'script')} |")
    (R / "CLAUDE.md").write_text(RUN_ROUTER.format(slug=st["slug"], original=st["original_name"], new=st["new_name"],
                                                   mode=st["mode"], project=st["project"]), encoding="utf-8")
    (R / "CONTEXT.md").write_text(RUN_ROUTING.format(rows="\n".join(rows), slug=st["slug"]), encoding="utf-8")


def cmd_init(a):
    target = a.target
    if re.search(r"\.(tar\.gz|tgz)$", target) and Path(target).exists():
        kind, target = "tarball", str(Path(target).resolve())
    elif "github.com" in target or re.fullmatch(r"[\w.-]+/[\w.-]+", target):
        kind = "repo"
    else:
        kind = "app"
    rights = {"license": "licence"}.get(a.rights, a.rights)
    slug = slugify(Path(target).name if kind == "tarball" else target)
    R = runs_dir() / slug
    if (R / "state.json").exists():
        raise SystemExit(f"run '{slug}' already exists ({R}). Use `rrs.py run --slug {slug}`.")
    R.mkdir(parents=True)
    original = a.original_name or (target.rstrip("/").split("/")[-1] if kind == "repo" else
                                   re.sub(r"\.(tar\.gz|tgz)$", "", Path(target).name) if kind == "tarball" else re.sub(r"^https?://(www\.)?", "", target).split(".")[0])
    cfg = load_config()
    pick = lambda flag, key: cfg[key] if flag is None else flag
    root = Path(os.path.expanduser(str(cfg["projects_root"])))
    st = {
        "slug": slug, "target": target, "kind": kind, "mode": pick(a.mode, "mode"), "created": now(),
        "original_name": original, "new_name": a.name,
        "project": str(Path(a.project or (root / re.sub(r"\W+", "-", a.name.lower()))).expanduser().resolve()),
        "author": pick(a.author, "author"), "license": pick(a.license, "license"),
        "online": bool(a.online or cfg["online"]), "commercial": bool(a.commercial or cfg["commercial"]),
        "skip_reviews": bool(cfg["skip_reviews"]), "deploy_target": pick(a.deploy_target, "deploy_target"),
        "rights": rights,
        "done": {}, "approvals": {}, "acks": {}, "agent_done": [],
    }
    save(st, R)
    # run.json never changes after init, so stages that read it never go stale by accident (state.json is mutable bookkeeping)
    (R / "run.json").write_text(json.dumps({k: st[k] for k in ("slug", "target", "kind", "original_name", "new_name", "project",
                                                                "license", "author", "created")}, indent=2), encoding="utf-8")
    instantiate(R, st)
    ledger.append(R / "ledger.jsonl", "init", {k: st[k] for k in ("target", "kind", "mode", "original_name", "new_name", "project", "rights")})
    print(f"Run '{slug}' created as an ICM workspace at {R} ({kind}, mode {st['mode']}). Next: rrs.py run --slug {slug}")
    if not rights:
        print("Note: fetch and the safety scan (stages 01-02) need nothing more. Studying and rebuilding the product "
              f"(stage 03 on) needs your right to do it: rrs.py rights own|licence --slug {slug}")


def cmd_run(a):
    st, R = load(a.slug)
    until = a.until
    for stage in STAGES:
        if stage in st["done"]:
            continue
        print(f"[{stage}]")
        so = stage_obj(R, stage)
        if not so.contract:
            print(f"   STOP: {so.path / 'CONTEXT.md'} is missing; every stage needs its contract")
            return 2
        v = variables(st)
        missing = icm.check_inputs(so, v)
        if missing:
            save(st, R)
            print(f"   STOP: the contract says this stage reads {', '.join(missing)}, which doesn't exist.\n"
                  f"   Re-run the stage that produces it (`rrs.py rerun <stage>`) or edit the contract.")
            return 2
        status, detail = STEP[stage](st, R)
        print(f"   {status}: {detail}")
        if status == PASS:
            broken = icm.check_outputs(so, v)
            if broken:
                save(st, R)
                print(f"   STOP: the stage finished but didn't produce what its contract promises: {', '.join(broken)}.\n"
                      f"   Code and contract disagree; fix one of them.")
                return 2
            rec = icm.write_provenance(so, v, {"rrs_mode": st["mode"], "detail": detail})
            ledger.append(L(R), "stage-complete", {"stage": stage, "contract_sha256": rec["contract_sha256"],
                                                   "provenance_sha256": icm.sha256_file(so.path / "output" / "_provenance.json")})
        if status in (PASS, SKIP):
            if stage in REVIEW_STAGES[st["mode"]] and stage not in st["approvals"] and status == PASS:
                save(st, R)
                print(f"\nWAITING ON HUMAN — review {stage}, then `rrs.py approve {stage} --note \"...\"`")
                return 11
            st["done"][stage] = {"status": status, "ts": now(), "detail": detail}
            save(st, R)
            if until and stage.startswith(until):
                print(f"\nStopped after {stage} (--until).")
                return 0
            continue
        save(st, R)
        print({WAIT_AGENT: "\nWAITING ON AGENT", WAIT_HUMAN: "\nWAITING ON HUMAN", STOP: "\nHARD STOP"}[status])
        return {WAIT_AGENT: 10, WAIT_HUMAN: 11, STOP: 2}[status]
    print("\nAll stages complete.")
    return 0


def cmd_status(a):
    st, R = load(a.slug)
    ok, msg = ledger.verify(L(R))
    print(f"Run {st['slug']}  mode={st['mode']}  target={st['target']}  new={st['new_name']}")
    print(f"Ledger: {msg}   head {ledger.read(L(R))[-1]['hash'][:16] if ledger.read(L(R)) else '-'}")
    for s in STAGES:
        d = st["done"].get(s)
        mark = "done " if d else "     "
        print(f"  [{mark}] {s:16} {d['detail'][:70] if d else ''}")
    w = ledger.window(L(R))
    print(f"Clean-room window: {w['status']}")
    ignore = {"../../quarantine/"} if st.get("sealed") else set()   # sealing removes the quarantine on purpose
    stale = [s for s in icm.stale_stages([stage_obj(R, x) for x in STAGES if x in st["done"]], variables(st))
             if not set(s["changed"]) <= ignore]
    if stale:
        print("Stale (an input changed after the stage completed):")
        for s in stale:
            print(f"  {s['stage']}: {', '.join(c for c in s['changed'] if c not in ignore)}  →  rrs.py rerun {s['stage']}")
    else:
        print("Nothing stale.")


def cmd_approve(a):
    st, R = load(a.slug)
    if not a.note:
        raise SystemExit("--note is required; it is written to the ledger")
    rec = {"note": a.note, "ts": now()}
    if a.override_red:
        if a.stage != "02_scan":
            raise SystemExit("--override-red applies only to 02_scan")
        rec["override_red"] = True
    st["approvals"][a.stage] = rec
    if a.ack:
        st["acks"][a.ack] = a.note
    ledger.append(L(R), "approve", {"stage": a.stage, **rec, "ack": a.ack})
    save(st, R)
    print(f"Approved {a.stage}. Continue with: rrs.py run --slug {st['slug']}")


def cmd_done(a):
    st, R = load(a.slug)
    if a.stage not in st["agent_done"]:
        st["agent_done"].append(a.stage)
    if a.stage == "07_rebuild":
        ledger.append(L(R), "rebuild-end", {"project": st["project"],
                                            "project_sha256": ledger.sha256_tree(Path(st["project"])) if Path(st["project"]).exists() else None})
    else:
        ledger.append(L(R), "agent-done", {"stage": a.stage})
    save(st, R)
    print(f"Marked {a.stage} done. Next: rrs.py run --slug {st['slug']}")


def cmd_sign(a):
    st, R = load(a.slug)
    cert = R / "stages" / "11_brand" / "output" / "clean-room-cert.md"
    if not cert.exists():
        raise SystemExit("No certificate yet — run until stage 11 first.")
    if "Status: CERTIFIABLE" not in cert.read_text(encoding="utf-8"):
        raise SystemExit("Certificate is NOT CERTIFIABLE — fix its blockers first.")
    print(cert.read_text(encoding="utf-8"))
    if not a.yes:
        ans = input(f"\nSign this certificate as '{a.name}'? Type SIGN to confirm: ")
        if ans.strip() != "SIGN":
            raise SystemExit("Not signed.")
    e = ledger.append(L(R), "sign", {"name": a.name, "cert_sha256": ledger.sha256_file(cert)})
    print(f"Signed at {e['ts']}. Ledger head {e['hash'][:16]} — commit this hash in your repo to anchor it.")


def library_dir() -> Path:
    return runs_dir().parent / "library"


def rights_gate(rights: str | None, licence: str | None, game: dict | None) -> int | None:
    """Whole-product rebuilds need --rights own|licence. Returns an exit code to stop with, or None to go on."""
    import guardrails
    r = guardrails.rights_check(rights, licence, game, interactive=sys.stdin.isatty())
    print(r["message"], file=sys.stderr if not r["ok"] else sys.stdout)
    return None if r["ok"] else 2


def cmd_quick(a):
    """Seconds-fast reverse: code facts → scored rebuild prompts. No pipeline, no ledger."""
    import hashlib
    import tempfile
    lib = library_dir()
    with tempfile.TemporaryDirectory() as td:
        fx = Path(td) / "facts.json"
        args = [a.target, "--out", fx] + (["--subdir", a.subdir] if a.subdir else [])
        r = sh("repo_facts.py", *args)
        if r.returncode != 0 or not fx.exists():
            print(r.stderr[-800:])
            return 2
        facts = json.loads(fx.read_text(encoding="utf-8"))
        rc = rights_gate(a.rights, facts.get("licence"), facts.get("game"))
        if rc is not None:
            return rc
        stable = {k: v for k, v in facts.items() if k != "generated_at"}
        key = hashlib.sha256(json.dumps([stable, a.name, a.llm, a.keep_name], sort_keys=True).encode()).hexdigest()[:12]
        base = facts["source"].get("full_name") or re.sub(r"\.(tar\.gz|tgz)$", "", Path(facts["source"]["label"].rstrip("/")).name)
        slug = slugify(base) + (("-" + slugify(a.subdir)) if a.subdir else "")
        dest = lib / slug / key
        if dest.exists() and not a.refresh:
            print(f"Cache hit (same code facts, name and model): {dest}")
        else:
            dest.mkdir(parents=True, exist_ok=True)
            (dest / "facts.json").write_text(fx.read_text(encoding="utf-8"), encoding="utf-8")
            q = sh("quick_prompt.py", "--facts", dest / "facts.json", "--out", dest, "--name", a.name,
                   "--llm", a.llm, *(["--keep-name"] if a.keep_name else []))
            if q.returncode == 2:
                print((dest / "REFUSED.md").read_text(encoding="utf-8"))
                return 2
    idx_p = lib / "index.json"
    idx = json.loads(idx_p.read_text(encoding="utf-8")) if idx_p.exists() else []
    summ = json.loads((dest / "quick.json").read_text(encoding="utf-8"))
    entry = {"slug": slug, "key": key, "path": str(dest), "name": summ["name"], "source": facts["source"].get("label"),
             "commit": facts["source"].get("commit"), "coverage": summ["coverage"], "safety": summ["safety"],
             "polish": summ["polish"], "date": summ["generated_at"][:10]}
    idx = [e for e in idx if e.get("key") != key] + [entry]
    idx_p.write_text(json.dumps(idx, indent=2), encoding="utf-8")
    c = summ['coverage']['prompt.short.md']
    print(f"\n=== Short prompt ({'n/a' if c is None else str(c) + '/100'} coverage, safety {summ['safety']}) ===\n")
    print((dest / "prompt.short.md").read_text(encoding="utf-8"))
    print(f"Full brief:   {dest / 'prompt.full.md'}")
    print(f"Agent files:  {dest / 'CLAUDE.md'} · {dest / 'AGENTS.md'} · {dest / '.cursor/rules/rebuild.mdc'}")
    print(f"Share card:   {dest / 'card.html'}")
    print(f"Polish:       {summ['polish']}")
    if summ["safety"] != "CLEAR":
        print("NOTE: lite scan is not CLEAR — run the full pipeline before building anything from this.")
    return 0


def cmd_library(a):
    idx_p = library_dir() / "index.json"
    idx = json.loads(idx_p.read_text(encoding="utf-8")) if idx_p.exists() else []
    q = (a.query or "").lower()
    rows = [e for e in idx if not q or q in json.dumps(e).lower()]
    if not rows:
        print("Library is empty." if not idx else f"No entries match '{a.query}'.")
        return 0
    for e in sorted(rows, key=lambda e: e["date"], reverse=True):
        cs, cf = (str(e['coverage'][k]) if e['coverage'][k] is not None else "n/a" for k in ("prompt.short.md", "prompt.full.md"))
        print(f"{e['date']}  {e['slug']:40} → {e['name']:20} short {cs:>3}  full {cf:>3}  {e['safety']:6}  {e['path']}")
    return 0


def cmd_rerun(a):
    """Re-open a stage and everything after it (paper §6.1: recompile only what changed)."""
    st, R = load(a.slug)
    if a.stage not in STAGES:
        raise SystemExit(f"unknown stage {a.stage}")
    later = STAGES[STAGES.index(a.stage):]
    for s in later:
        st["done"].pop(s, None)
    st["agent_done"] = [s for s in st["agent_done"] if s not in later]
    ledger.append(L(R), "rerun", {"from": a.stage, "reopened": [s for s in later]})
    save(st, R)
    print(f"Re-opened {a.stage} and {len(later) - 1} later stage(s). Next: rrs.py run --slug {st['slug']}")


def cmd_setup(a):
    """Write your settings once; every new run snapshots them into its _config/."""
    d = config_dir()
    d.mkdir(parents=True, exist_ok=True)
    cfg = load_config()
    for kv in a.set or []:
        k, _, v = kv.partition("=")
        if k not in CONFIG_KEYS:
            raise SystemExit(f"unknown setting {k}; known: {', '.join(CONFIG_KEYS)}")
        cfg[k] = v.lower() == "true" if isinstance(CONFIG_KEYS[k][1], bool) else v
    if not a.yes and not a.set and sys.stdin.isatty():
        for k, (q, _) in CONFIG_KEYS.items():
            ans = input(f"{q} [{cfg[k]}]: ").strip()
            if ans:
                cfg[k] = ans.lower() in ("true", "yes", "y") if isinstance(CONFIG_KEYS[k][1], bool) else ans
    (d / "config.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    for f in (WS / "_config").glob("*.md"):
        if not (d / f.name).exists():
            shutil.copy2(f, d / f.name)
    if (d / "license.md").exists():
        txt = (d / "license.md").read_text(encoding="utf-8")
        txt = re.sub(r"(?m)^(MIT|Apache-2\.0|BSD-3-Clause|[A-Z][\w.-]+)$", cfg["license"], txt, count=1)
        txt = re.sub(r"Copyright holder: .*", f"Copyright holder: {cfg['author']}", txt)
        (d / "license.md").write_text(txt, encoding="utf-8")
    print(f"Saved {d / 'config.json'}. Edit the .md files there for stack, style and brand.")
    for k in CONFIG_KEYS:
        print(f"  {k} = {cfg[k]}")


def _passthrough(script: str, args: list[str], isolated: bool = False) -> int:
    r = subprocess.run([sys.executable] + (["-I"] if isolated else []) + [str(HERE / script), *args])
    return r.returncode


def cmd_audit(a):
    folder = Path(a.folder).resolve()
    extra = ["--template"] if folder == WS.resolve() else []          # the factory itself is a template
    if (folder / "state.json").exists():                              # a run: fill {project}
        extra += ["--vars", f"project={json.loads((folder / 'state.json').read_text(encoding='utf-8'))['project']}"]
    return _passthrough("icm_audit.py", [str(folder), *extra, *(["--out", a.out] if a.out else [])])


def cmd_icm(a):
    return _passthrough("icm_build.py", [a.target, "--name", a.name, *(["--out", a.out] if a.out else []),
                                         *(["--subdir", a.subdir] if a.subdir else []), *(["--rights", a.rights] if a.rights else [])])


def cmd_pack(a):
    return _passthrough("icm_pack.py", [a.workspace, *(["--out", a.out] if a.out else []), *(["--with-outputs"] if a.with_outputs else [])])


def cmd_serve(a):
    return _passthrough("icm_serve.py", [a.package, "--config", a.config, "--port", str(a.port), *(["--data", a.data] if a.data else [])])


def cmd_rights(a):
    st, R = load(a.slug)
    st["rights"] = {"license": "licence"}.get(a.rights, a.rights)
    ledger.append(L(R), "rights", {"rights": st["rights"]})
    save(st, R)
    print(f"Rights recorded: {st['rights']}. It is checked against the source's licence and engine at stage 03.")


def cmd_mode(a):
    st, R = load(a.slug)
    st["mode"] = a.mode
    ledger.append(L(R), "mode", {"mode": a.mode})
    save(st, R)
    print(f"Mode set to {a.mode}")


PASSTHROUGH = {
    "investigate": ("rev_investigate.py", []), "inv": ("rev_history.py", []), "history": ("rev_history.py", []),
    "doctor": ("rev_setup.py", ["doctor"]), "connect": ("rev_setup.py", ["connect"]), "disconnect": ("rev_setup.py", ["disconnect"]),
    "mcp": ("rev_mcp.py", []),
}
SETUP_FLAGS = {"--guided": ["guided"], "--undo": ["undo"], "--log": ["log"], "--rerun": ["guided"]}
INVESTIGATE_KEYS = ("allow_runtime=", "default_llm=", "snapshot=")


def main() -> int:
    argv = sys.argv[1:]
    if argv and argv[0] in PASSTHROUGH:
        script, pre = PASSTHROUGH[argv[0]]
        if script == "rev_mcp.py":
            os.execv(sys.executable, [sys.executable, str(HERE / script), *argv[1:]])
        return subprocess.run([sys.executable, str(HERE / script), *pre, *argv[1:]]).returncode
    if argv[:1] == ["setup"]:
        flags = [x for x in argv[1:] if x in SETUP_FLAGS]
        if flags:
            extra = ["--yes"] if "--yes" in argv and SETUP_FLAGS[flags[0]] == ["guided"] else []
            return subprocess.run([sys.executable, str(HERE / "rev_setup.py"), *SETUP_FLAGS[flags[0]], *extra]).returncode
        sets = [x for x in argv[1:] if x.startswith(INVESTIGATE_KEYS)]
        if sets:
            return subprocess.run([sys.executable, str(HERE / "rev_setup.py"), "settings", "--set", *sets]).returncode
    ap = argparse.ArgumentParser(description="Repo-Rebirth orchestrator. Also: investigate, inv, doctor, connect, disconnect, mcp, "
                                             "setup --guided|--undo|--log")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init"); p.add_argument("target"); p.add_argument("--name", required=True)
    p.add_argument("--mode", choices=["manual", "guarded", "auto"], help="default: your setup")
    p.add_argument("--original-name"); p.add_argument("--project"); p.add_argument("--author")
    p.add_argument("--license"); p.add_argument("--online", action="store_true")
    p.add_argument("--commercial", action="store_true"); p.add_argument("--deploy-target")
    p.add_argument("--rights", choices=["own", "licence", "license"], help=RIGHTS_ARG_HELP)
    p = sub.add_parser("rerun", help="re-open a stage and everything after it"); p.add_argument("stage"); p.add_argument("--slug")
    p = sub.add_parser("setup", help="save your default settings"); p.add_argument("--set", nargs="*", metavar="KEY=VALUE")
    p.add_argument("--yes", action="store_true", help="accept defaults without asking")
    p = sub.add_parser("audit", help="inventory-only ICM audit of any folder"); p.add_argument("folder"); p.add_argument("--out")
    p = sub.add_parser("icm", help="turn a repo into an ICM workspace that rebuilds it"); p.add_argument("target")
    p.add_argument("--name", required=True); p.add_argument("--out"); p.add_argument("--subdir")
    p.add_argument("--rights", choices=["own", "licence", "license"], help=RIGHTS_ARG_HELP)
    p = sub.add_parser("pack", help="zip a workspace for deployment (secrets and source code excluded)")
    p.add_argument("workspace"); p.add_argument("--out"); p.add_argument("--with-outputs", action="store_true")
    p = sub.add_parser("serve", help="serve a packed workspace to several people")
    p.add_argument("package"); p.add_argument("--config", required=True); p.add_argument("--port", type=int, default=8765); p.add_argument("--data")
    for name in ("run", "status"):
        p = sub.add_parser(name); p.add_argument("--slug")
        if name == "run":
            p.add_argument("--until", help="stop after this stage, e.g. 02 (scan only) or 04 (study only)")
    p = sub.add_parser("approve"); p.add_argument("stage"); p.add_argument("--slug"); p.add_argument("--note")
    p.add_argument("--ack", choices=["copy", "ip", "license"]); p.add_argument("--override-red", action="store_true")
    p = sub.add_parser("done"); p.add_argument("stage"); p.add_argument("--slug")
    p = sub.add_parser("sign"); p.add_argument("--name", required=True); p.add_argument("--slug")
    p.add_argument("--yes", action="store_true", help="skip the typed confirmation (you are still the signer)")
    p = sub.add_parser("rights", help="state your right to rebuild this run's product (checked at stage 03)")
    p.add_argument("rights", choices=["own", "licence", "license"]); p.add_argument("--slug")
    p = sub.add_parser("mode"); p.add_argument("mode", choices=["manual", "guarded", "auto"]); p.add_argument("--slug")
    p = sub.add_parser("quick", help="seconds-fast reverse: scored rebuild prompts from code facts")
    p.add_argument("target"); p.add_argument("--name", default="the new product"); p.add_argument("--subdir")
    p.add_argument("--llm", default="none", choices=["none", "auto", "anthropic", "openai", "openrouter", "google", "xai", "ollama"])
    p.add_argument("--keep-name", action="store_true"); p.add_argument("--refresh", action="store_true")
    p.add_argument("--rights", choices=["own", "licence", "license"], help=RIGHTS_ARG_HELP)
    p = sub.add_parser("library", help="list cached quick-reverse prompts"); p.add_argument("query", nargs="?")
    a = ap.parse_args()
    return {"init": cmd_init, "run": cmd_run, "status": cmd_status, "approve": cmd_approve,
            "done": cmd_done, "sign": cmd_sign, "mode": cmd_mode, "rights": cmd_rights, "quick": cmd_quick, "library": cmd_library,
            "rerun": cmd_rerun, "setup": cmd_setup, "audit": cmd_audit, "icm": cmd_icm, "pack": cmd_pack,
            "serve": cmd_serve}[a.cmd](a) or 0


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
