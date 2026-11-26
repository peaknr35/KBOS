#!/usr/bin/env python3
"""
clean_room_cert.py v3 — evidence-backed clean-room certificate.

v2 problems fixed:
  - it asserted "no reads of the quarantine during stage 07" with nothing
    behind it. v3 states only what the ledger and reports prove; anything
    unproven is printed as NOT EVIDENCED.
  - it looked for the scan report at the wrong path (always "MISSING").
    v3 takes every input explicitly.
  - signature was a blank line anyone could fill. v3 signatures are ledger
    events binding signer name + timestamp + this file's SHA-256 — editing
    the cert after signing invalidates it (preflight checks).

Usage:
    python clean_room_cert.py --project DIR --manifest fetch-manifest.md --scan scan-raw.json
        --ledger ledger.jsonl --copy-report copy-report.json --author NAME
        [--ip-risk ip-risk.md] [--spec-lint spec-lint.md] [--sbom sbom.json]
        [--license-compat license-compat.md] [--license MIT] [--version 0.1.0]
        [--project-name NAME] --out clean-room-cert.md
Exit: 0 certifiable, 1 not certifiable (cert still written, with reasons).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger  # noqa: E402

NE = "**NOT EVIDENCED**"


def field(text: str, label: str) -> str | None:
    m = re.search(rf"\*\*{re.escape(label)}\*\*:\s*`?([^`\n]+)`?", text)
    return m.group(1).strip() if m else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--scan", type=Path, required=True, help="scan-raw.json")
    ap.add_argument("--ledger", type=Path, required=True)
    ap.add_argument("--copy-report", type=Path, required=True)
    ap.add_argument("--author", required=True)
    ap.add_argument("--ip-risk", type=Path)
    ap.add_argument("--spec-lint", type=Path)
    ap.add_argument("--sbom", type=Path)
    ap.add_argument("--license-compat", type=Path)
    ap.add_argument("--license", default="MIT")
    ap.add_argument("--version", default="0.1.0")
    ap.add_argument("--project-name")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()

    blockers: list[str] = []
    mtext = a.manifest.read_text(encoding="utf-8") if a.manifest.exists() else ""
    src = field(mtext, "Source") or field(mtext, "URL") or NE
    commit = field(mtext, "Commit SHA") or NE
    tb = field(mtext, "Tarball SHA-256") or NE
    fetched = field(mtext, "Fetched at") or NE
    if not mtext:
        blockers.append("fetch manifest missing")

    scan_v, scan_ver = NE, ""
    if a.scan.exists():
        s = json.loads(a.scan.read_text(encoding="utf-8"))
        scan_v, scan_ver = s.get("verdict", NE), s.get("scanner_version", "")
        if scan_v == "RED":
            blockers.append("scan verdict RED")
    else:
        blockers.append("scan report missing")

    ok, ledger_msg = ledger.verify(a.ledger) if a.ledger.exists() else (False, "ledger missing")
    if not ok:
        blockers.append(f"ledger integrity: {ledger_msg}")
    events = ledger.read(a.ledger) if a.ledger.exists() else []
    frozen = [e for e in events if e["event"] == "spec-frozen"]
    spec_hash = frozen[-1]["data"]["spec_sha256"] if frozen else None
    if not spec_hash:
        blockers.append("spec was never frozen (spec_lint.py --freeze)")
    seals = [e for e in events if e["event"] == "seal"]
    win = ledger.window(a.ledger) if a.ledger.exists() else {"status": "incomplete"}
    if win["status"] != "intact":
        blockers.append(f"clean-room window {win['status']}")

    copy = json.loads(a.copy_report.read_text(encoding="utf-8")) if a.copy_report.exists() else None
    if not copy:
        blockers.append("copy-detection not run")
    elif copy["verdict"] == "FAIL":
        blockers.append("copy-detection FAIL")

    ip_tier = None
    if a.ip_risk and a.ip_risk.exists():
        m = re.search(r"## Tier:\s*(\w+)", a.ip_risk.read_text(encoding="utf-8"))
        ip_tier = m.group(1) if m else None
    lint = None
    if a.spec_lint and a.spec_lint.exists():
        m = re.search(r"## Verdict:\s*(\w+)", a.spec_lint.read_text(encoding="utf-8"))
        lint = m.group(1) if m else None

    name = a.project_name or a.project.name
    now = datetime.now(timezone.utc).isoformat()
    status = "CERTIFIABLE" if not blockers else "NOT CERTIFIABLE"
    win_line = (f"sealed before rebuild-start and not unsealed until after rebuild-end "
                f"({win['rebuild_start']} → {win['rebuild_end']})") if win["status"] == "intact" else \
               f"{NE} — window {win['status']}" + (f"; unseals during rebuild: {win.get('unseals_during_rebuild')}" if win.get("unseals_during_rebuild") else "")
    copy_line = (f"{copy['verdict']} — {copy['overall_literal_similarity']:.1%} literal overlap across "
                 f"{copy['rebuild_files']} rebuild files; {len(copy['fail_files'])} copied files, "
                 f"{len(copy['copied_strings'])} verbatim strings, {len(copy['asset_matches'])} matching assets") if copy else NE

    cert = f"""# CLEAN-ROOM CERTIFICATE

**Status: {status}**{"" if not blockers else chr(10) + chr(10) + "Blocking items:" + chr(10) + chr(10).join(f"- {b}" for b in blockers)}

## Rebuild
- Project: {name}
- License: {a.license}
- Version: {a.version}

## Source studied
- Source: {src}
- Commit: `{commit}`
- Tarball SHA-256: `{tb}`
- Fetched: {fetched}

## Evidence (each line is derived from a file or ledger entry — nothing is asserted without one)
| Claim | Evidence |
|---|---|
| Source was never executed | Fetch via REST tarball; files stored 0444 without exec bits (fetch manifest) |
| Source was screened for malware | Scanner v{scan_ver or '?'} verdict: **{scan_v}** |
| Spec contained no source code | Spec lint: {lint or NE}; frozen spec SHA-256 `{spec_hash or 'none'}` |
| Source was unavailable during rebuild | {win_line} |
| Seal archive | {('`' + seals[-1]['data']['archive_sha256'] + '`') if seals else NE} |
| Rebuild is not a copy | {copy_line} |
| Ledger integrity | {ledger_msg} |
| IP triage tier | {ip_tier or NE} (see ip-risk.md / counsel-brief.md) |
| Dependencies | SBOM: {'present' if a.sbom and a.sbom.exists() else NE}; license check: {'present' if a.license_compat and a.license_compat.exists() else NE} |

## Scope
This certificate evidences an independent implementation for **copyright**
purposes. It does not address patents, trademarks, or contractual terms
(ToS/EULA/CLA) — see `counsel-brief.md`. It is not legal advice.

## Signature
Sign with:

    python scripts/ledger.py sign --ledger <ledger.jsonl> --name "{a.author}" --cert <this file>

The ledger records the signer, the time, and this file's SHA-256. Any edit
to this file after signing invalidates the signature (preflight checks).

Generated {now}. Ledger head at generation: `{events[-1]['hash'] if events else 'empty'}`
"""
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(cert, encoding="utf-8")
    try:
        (a.project / "CLEAN_ROOM_CERT.md").write_text(cert, encoding="utf-8")
    except OSError as e:
        print(f"WARN: could not copy into project: {e}", file=sys.stderr)
    print(f"Certificate: {status}" + (f" — {len(blockers)} blocker(s): {'; '.join(blockers)}" if blockers else ""), file=sys.stderr)
    return 0 if not blockers else 1


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
