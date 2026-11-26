#!/usr/bin/env python3
"""
preflight.py v3 — final deploy gate. Writes deploy.sh only when every gate
passes. Never runs the deploy.

v2 problems fixed:
  - "tests present" only checked a folder existed; v3 RUNS the test command
  - cert "signed" meant "no underscores"; v3 checks a ledger signature over
    the cert's exact SHA-256
  - contrast gate always failed (all-pairs bug); v3 reads the Gate line
  - verify gate only checked the report existed; v3 requires 0 mismatches
  - new gates: ledger integrity, spec frozen, clean-room window, copy
    detection, IP tier

Gates are HARD (never overridable) or ACKABLE (a human may accept with a
written reason, which is stored in the ledger and printed in the report).

Usage:
    python preflight.py --workspace <ws> --project <dir> --ledger ledger.jsonl
        [--ack copy="reason"] [--ack ip="reason"] [--ack license="reason"]
        [--no-run-tests] [--deploy-target vercel|cloudflare|fly|vps]
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger  # noqa: E402

SECRET_PATTERNS = [
    r"AKIA[0-9A-Z]{16}",
    r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----",
    r"gh[pousr]_[A-Za-z0-9]{36,}",
    r"sk-(?:ant-|proj-)?[A-Za-z0-9_\-]{32,}",
    r"xox[baprs]-[A-Za-z0-9-]{10,}",
    r"AIza[0-9A-Za-z_\-]{35}",
    r"(?i)(?:api[_-]?key|secret|token|passwd|password)\s*[:=]\s*['\"][A-Za-z0-9_\-/+=]{16,}['\"]",
]
SKIP = {".git", "node_modules", "dist", "build", "target", "__pycache__", ".venv", "venv", ".next"}
DEPLOY = {
    "vercel": "vercel --prod",
    "cloudflare": "wrangler pages deploy ./dist",
    "fly": "flyctl deploy",
    "vps": "rsync -avz --delete --exclude node_modules --exclude .git ./ USER@HOST:APP_PATH/ && ssh USER@HOST 'cd APP_PATH && make deploy'",
}


class Gate:
    def __init__(self, name: str, hard: bool, ack_key: str | None = None):
        self.name, self.hard, self.ack_key = name, hard, ack_key
        self.ok, self.detail, self.acked = False, "", None


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""


def test_command(project: Path) -> list[str] | None:
    pj = project / "package.json"
    if pj.exists():
        try:
            if (json.loads(read(pj)).get("scripts") or {}).get("test"):
                return ["npm", "test", "--silent"]
        except json.JSONDecodeError:
            pass
    if (project / "Cargo.toml").exists():
        return ["cargo", "test", "--quiet"]
    if (project / "pyproject.toml").exists() or (project / "tests").is_dir() or list(project.glob("test_*.py")):
        return [sys.executable, "-m", "pytest", "-q"] if shutil.which("pytest") or _has_pytest() else \
               [sys.executable, "-m", "unittest", "discover", "-q"]
    return None


def _has_pytest() -> bool:
    try:
        import pytest  # noqa: F401
        return True
    except ImportError:
        return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", "--workspace", dest="workspace", type=Path, required=True,
                    help="run root that contains stages/NN_*/output (runs/<slug>/ when driven by rrs.py)")
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--ledger", type=Path, required=True)
    ap.add_argument("--ack", action="append", default=[], help='key="reason" (keys: copy, ip, license)')
    ap.add_argument("--no-run-tests", action="store_true")
    ap.add_argument("--deploy-target", default="vercel", choices=list(DEPLOY))
    a = ap.parse_args()
    st = a.workspace / "stages"
    acks = {}
    for x in a.ack:
        k, _, v = x.partition("=")
        if not v.strip():
            raise SystemExit(f"--ack {k} needs a written reason")
        acks[k.strip()] = v.strip().strip('"')

    G: list[Gate] = []

    g = Gate("Tests pass", hard=True); G.append(g)
    cmd = test_command(a.project)
    if not cmd:
        g.detail = "no test suite found"
    elif a.no_run_tests:
        g.detail = f"not run (--no-run-tests); would run: {' '.join(cmd)}"
    else:
        try:
            r = subprocess.run(cmd, cwd=a.project, capture_output=True, text=True, timeout=900, encoding="utf-8", errors="replace")
            g.ok = r.returncode == 0
            tail = (r.stdout + r.stderr).strip().splitlines()[-1:] or [""]
            g.detail = f"`{' '.join(cmd)}` exit {r.returncode}: {tail[0][:100]}"
        except (OSError, subprocess.TimeoutExpired) as e:
            g.detail = f"could not run tests: {e}"

    ok, msg = ledger.verify(a.ledger) if a.ledger.exists() else (False, "ledger missing")
    g = Gate("Ledger integrity", hard=True); g.ok, g.detail = ok, msg; G.append(g)
    events = ledger.read(a.ledger) if a.ledger.exists() else []

    g = Gate("Spec frozen", hard=True); G.append(g)
    fz = [e for e in events if e["event"] == "spec-frozen"]
    spec_dir = st / "04_understand" / "output"
    if fz and ledger.spec_hash(spec_dir) != fz[-1]["data"]["spec_sha256"]:
        g.detail = "spec on disk differs from the frozen spec"
    else:
        g.ok = bool(fz); g.detail = f"spec {fz[-1]['data']['spec_sha256'][:16]} unchanged" if fz else "spec_lint.py --freeze never ran"

    g = Gate("Clean-room window", hard=True); G.append(g)
    w = ledger.window(a.ledger) if a.ledger.exists() else {"status": "incomplete"}
    g.ok = w["status"] == "intact"; g.detail = w["status"] + (f" — {w.get('detail')}" if w.get("detail") else "")

    g = Gate("Copy detection", hard=False, ack_key="copy"); G.append(g)
    cr = st / "07_rebuild" / "output" / "copy" / "copy-report.json"
    if cr.exists():
        v = json.loads(read(cr))["verdict"]
        g.ok = v == "PASS"; g.detail = v
        if v == "FAIL":
            g.hard = True  # copied code is never ackable
    else:
        g.detail = "copy_detect.py has not run"; g.hard = True

    g = Gate("Clean-room certificate signed", hard=True); G.append(g)
    cert = st / "11_brand" / "output" / "clean-room-cert.md"
    if cert.exists():
        sig = [e for e in events if e["event"] == "sign"]
        h = ledger.sha256_file(cert)
        cert_ok = "Status: CERTIFIABLE" in read(cert)
        if not cert_ok:
            g.detail = "certificate status is NOT CERTIFIABLE"
        elif not sig:
            g.detail = "not signed — run ledger.py sign"
        elif sig[-1]["data"]["cert_sha256"] != h:
            g.detail = "certificate changed after signing — re-sign"
        else:
            g.ok, g.detail = True, f"signed by {sig[-1]['data']['name']} at {sig[-1]['ts']}"
    else:
        g.detail = "certificate missing"

    g = Gate("Rebrand sweep empty", hard=True); G.append(g)
    sw = st / "11_brand" / "output" / "sweep-findings.csv"
    if sw.exists():
        with sw.open(encoding="utf-8") as f:
            n = sum(1 for _ in csv.DictReader(f))
        g.ok, g.detail = n == 0, f"{n} leftover reference(s)"
    else:
        g.detail = "sweep not run"

    g = Gate("IP risk tier", hard=False, ack_key="ip"); G.append(g)
    ipm = read(st / "11_brand" / "output" / "ip-risk.md")
    tier = (re.search(r"## Tier:\s*(\w+)", ipm) or [None, None])[1]
    g.ok = tier == "LOW"; g.detail = f"tier {tier}" if tier else "ip_risk.py has not run"
    if not tier:
        g.hard = True

    g = Gate("Dependency licenses", hard=False, ack_key="license"); G.append(g)
    lc = read(st / "07_rebuild" / "output" / "license-compat.md")
    g.ok = "## Gate: PASS" in lc
    g.detail = "PASS" if g.ok else ("conflicts present" if lc else "license_compat.py has not run")
    if not lc:
        g.hard = True

    g = Gate("Behaviour verified", hard=True); G.append(g)
    vj = st / "08_verify" / "output" / "verify-report.json"
    if vj.exists():
        rows = json.loads(read(vj))
        bad = [r for r in rows if r["result"] in ("mismatch", "missing")]
        g.ok, g.detail = (not bad and bool(rows)), f"{len(rows) - len(bad)}/{len(rows)} cases match"
    else:
        g.detail = "verify_diff.py has not run"

    g = Gate("Contrast (WCAG)", hard=True); G.append(g)
    c = read(st / "12_launch" / "output" / "contrast-report.md")
    g.ok = "## Gate: PASS" in c
    g.detail = (re.search(r"## Gate: (\w+)", c) or [None, "not run"])[1]

    g = Gate("Listing lint", hard=True); G.append(g)
    ll = read(st / "12_launch" / "output" / "listing-lint.md")
    g.ok = bool(ll) and "## Errors" not in ll
    g.detail = "clean" if g.ok else ("errors present" if ll else "not run")

    g = Gate("No committed secrets", hard=True); G.append(g)
    hits = []
    for p in a.project.rglob("*"):
        if not p.is_file() or any(x in p.parts for x in SKIP) or p.stat().st_size > 2 * 2**20:
            continue
        t = read(p)
        if any(re.search(x, t) for x in SECRET_PATTERNS):
            hits.append(p.relative_to(a.project).as_posix())
    hits += [x.relative_to(a.project).as_posix() for x in a.project.glob(".env*")
             if x.is_file() and x.name not in (".env.example", ".env.sample", ".env.template")]
    g.ok, g.detail = not hits, ("none found" if not hits else f"{len(hits)} file(s): {', '.join(sorted(set(hits))[:5])}")

    g = Gate(".gitignore covers secrets/build", hard=True); G.append(g)
    gi = read(a.project / ".gitignore")
    miss = [x for x in (".env", "node_modules", "__pycache__") if x not in gi]
    g.ok, g.detail = (bool(gi) and not miss), ("complete" if gi and not miss else f"missing {miss or ['.gitignore']}")

    g = Gate("Env vars documented", hard=True); G.append(g)
    refs = set()
    for p in a.project.rglob("*"):
        if p.is_file() and not any(x in p.parts for x in SKIP) and p.suffix in {".py", ".ts", ".js", ".tsx", ".jsx", ".rs", ".go"}:
            refs |= set(re.findall(r"(?:process\.env\.|os\.environ(?:\.get)?\(?\[?['\"]|getenv\(['\"]|env::var\(\")([A-Z][A-Z0-9_]+)", read(p)))
    readme = read(a.project / "README.md")
    undoc = sorted(r for r in refs if r not in readme)
    g.ok, g.detail = not undoc, (f"{len(refs)} documented" if not undoc else f"undocumented: {undoc[:6]}")

    # acknowledgements
    for g in G:
        if not g.ok and not g.hard and g.ack_key in acks:
            g.acked = acks[g.ack_key]
    passing = all(g.ok or g.acked for g in G)
    hard_fail = [g for g in G if not g.ok and g.hard]

    out = st / "13_deploy" / "output"
    out.mkdir(parents=True, exist_ok=True)
    L = ["# Preflight", "", f"## Result: {'PASS — ready to ship' if passing else 'BLOCKED'}", "",
         "| Gate | Type | Result | Detail |", "|---|---|---|---|"]
    for g in G:
        res = "PASS" if g.ok else ("ACKED" if g.acked else "BLOCK")
        L.append(f"| {g.name} | {'hard' if g.hard else 'ackable'} | {res} | {g.detail}{(' — ack: ' + g.acked) if g.acked else ''} |")
    if not passing:
        L += ["", "Hard gates cannot be acknowledged. Ackable gates accept `--ack key=\"written reason\"` (copy, ip, license); the reason is stored in the ledger."]
    (out / "preflight.md").write_text("\n".join(L), encoding="utf-8")
    ledger.append(a.ledger, "preflight", {"result": "PASS" if passing else "BLOCKED",
                                          "gates": {g.name: ("PASS" if g.ok else "ACKED" if g.acked else "BLOCK") for g in G},
                                          "acks": {g.ack_key: g.acked for g in G if g.acked}})
    if passing:
        script = out / "deploy.sh"
        script.write_text("#!/usr/bin/env bash\nset -euo pipefail\n# Generated by preflight — review before running.\n"
                          f"python \"$(dirname \"$0\")/../../../scripts/ledger.py\" append --ledger \"{a.ledger.resolve()}\" --event deploy --data '{{\"target\":\"{a.deploy_target}\"}}'\n"
                          f"{DEPLOY[a.deploy_target]}\n", encoding="utf-8")
        script.chmod(0o755)
    print(f"Preflight: {'PASS' if passing else 'BLOCKED'} — {sum(g.ok for g in G)}/{len(G)} pass, "
          f"{sum(1 for g in G if g.acked)} acked, {len(hard_fail)} hard blocks", file=sys.stderr)
    return 0 if passing else 1


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
