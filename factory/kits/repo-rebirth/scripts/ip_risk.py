#!/usr/bin/env python3
"""
ip_risk.py — IP risk triage + a one-page brief for a lawyer.

What a clean-room process does and does not cover:
  copyright   — clean room is the standard defence. Evidence: sealed
                window (ledger) + copy-detection score.
  patents     — clean room does NOT help. Independent invention is not a
                defence to patent infringement. We flag patent signals.
  trademarks  — clean room does NOT help. Name, logo, trade dress must be
                different. We score name confusability.
  contracts   — if you agreed to a ToS/EULA/CLA that forbids reverse
                engineering, clean room does not cancel that agreement.

Inputs come from earlier stages; any missing input is reported as an
unknown (never assumed safe).

Usage:
    python ip_risk.py --source <dir|sealed.tar.gz> --original-name NAME --new-name NAME
        [--copy-report copy-report.json] [--ledger ledger.jsonl]
        [--repo-meta repo-meta.json] [--commercial] --out <dir>

Exit: 0 LOW, 1 MEDIUM, 2 HIGH.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tarfile
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger  # noqa: E402

LICENSE_SIGNS = [
    ("AGPL-3.0", r"GNU AFFERO GENERAL PUBLIC LICENSE"),
    ("LGPL-3.0", r"GNU LESSER GENERAL PUBLIC LICENSE\s+Version 3"),
    ("LGPL-2.1", r"GNU LESSER GENERAL PUBLIC LICENSE\s+Version 2\.1"),
    ("GPL-3.0", r"GNU GENERAL PUBLIC LICENSE\s+Version 3"),
    ("GPL-2.0", r"GNU GENERAL PUBLIC LICENSE\s+Version 2"),
    ("SSPL-1.0", r"Server Side Public License"),
    ("BUSL-1.1", r"Business Source License"),
    ("Elastic-2.0", r"Elastic License 2\.0"),
    ("PolyForm", r"PolyForm \w+ License"),
    ("Commons-Clause", r"Commons Clause"),
    ("MPL-2.0", r"Mozilla Public License,?\s+(?:Version|v\.?)\s*2\.0"),
    ("Apache-2.0", r"Apache License,?\s+Version 2\.0"),
    ("Unlicense", r"This is free and unencumbered software released into the public domain"),
    ("CC0-1.0", r"CC0 1\.0 Universal"),
    ("ISC", r"Permission to use, copy, modify, and/?o?r? distribute this software for any"),
    ("BSD-3-Clause", r"Neither the name of .{0,120} nor the names of"),
    ("BSD-2-Clause", r"Redistributions in binary form must reproduce the above copyright"),
    ("MIT", r"Permission is hereby granted, free of charge, to any person obtaining a copy"),
]
SOURCE_AVAILABLE = {"SSPL-1.0", "BUSL-1.1", "Elastic-2.0", "PolyForm", "Commons-Clause"}
COPYLEFT = {"AGPL-3.0", "GPL-3.0", "GPL-2.0", "LGPL-3.0", "LGPL-2.1", "MPL-2.0"}


def read_source(src: Path) -> dict[str, str]:
    """Return small text files that carry legal signals."""
    want = re.compile(r"^(?:LICEN[CS]E|COPYING|NOTICE|PATENTS?|TRADEMARKS?|CLA|CONTRIBUTING|README|EULA|TERMS)[\w.\-]*$", re.I)
    out: dict[str, str] = {}
    if src.is_file():
        with tarfile.open(src, "r:gz") as t:
            for m in t.getmembers():
                parts = Path(m.name).parts[1:]
                if m.isfile() and len(parts) <= 2 and want.match(parts[-1]) and m.size < 2**20:
                    f = t.extractfile(m)
                    if f:
                        out["/".join(parts)] = f.read().decode("utf-8", errors="replace")
    else:
        for p in list(src.glob("*")) + list(src.glob("*/*")):
            if p.is_file() and not p.is_symlink() and want.match(p.name) and p.stat().st_size < 2**20:
                out[p.relative_to(src).as_posix()] = p.read_text(encoding="utf-8", errors="replace")
    return out


def detect_license(files: dict[str, str]) -> tuple[str, str | None]:
    for path, text in files.items():
        if re.match(r"(?i)(?:LICEN[CS]E|COPYING)", Path(path).name):
            for spdx, rx in LICENSE_SIGNS:
                if re.search(rx, text, re.I | re.S):
                    extra = "Commons-Clause" if spdx != "Commons-Clause" and re.search("Commons Clause", text) else None
                    return (extra or spdx), path
            return "unrecognised", path
    return "none", None


def soundex(s: str) -> str:
    s = re.sub(r"[^a-z]", "", s.lower())
    if not s:
        return ""
    codes = {**dict.fromkeys("bfpv", "1"), **dict.fromkeys("cgjkqsxz", "2"), **dict.fromkeys("dt", "3"),
             "l": "4", **dict.fromkeys("mn", "5"), "r": "6"}
    out, prev = s[0].upper(), codes.get(s[0], "")
    for c in s[1:]:
        code = codes.get(c, "")
        if code and code != prev:
            out += code
        if c not in "hw":
            prev = code
    return (out + "000")[:4]


def name_confusability(a: str, b: str) -> dict:
    na, nb = re.sub(r"[^a-z0-9]", "", a.lower()), re.sub(r"[^a-z0-9]", "", b.lower())
    ratio = SequenceMatcher(None, na, nb).ratio()
    shared_stem = any(len(w) >= 4 and w in nb for w in re.findall(r"[a-z]{4,}", a.lower()))
    return {"ratio": round(ratio, 3), "soundex_equal": soundex(a) == soundex(b) and bool(na),
            "contains_original_word": shared_stem}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, required=True)
    ap.add_argument("--original-name", required=True)
    ap.add_argument("--new-name", required=True)
    ap.add_argument("--copy-report", type=Path)
    ap.add_argument("--ledger", type=Path)
    ap.add_argument("--repo-meta", type=Path)
    ap.add_argument("--commercial", action="store_true", help="You intend to sell or monetise the rebuild")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()

    files = read_source(a.source)
    lic, lic_file = detect_license(files)
    if lic in ("none", "unrecognised") and a.repo_meta and a.repo_meta.exists():
        gh = json.loads(a.repo_meta.read_text(encoding="utf-8")).get("license_spdx")
        if gh and gh not in ("NOASSERTION", None):
            lic = f"{gh} (GitHub-detected)"
    alltext = "\n".join(files.values())
    patents = [p for p in files if re.match(r"(?i)PATENTS?", Path(p).name)]
    patent_mentions = len(re.findall(r"\bpatent(?:s|ed)?\b|patent pending", alltext, re.I))
    tm_notices = sorted(set(re.findall(r"\b[\w\- ]{2,30}(?:™|®|\(TM\)|\(R\))", alltext)))[:10]
    tm_policy = [p for p in files if re.match(r"(?i)TRADEMARKS?", Path(p).name)]
    re_ban = re.findall(r"(?:may not|shall not|must not|prohibited)[^.\n]{0,80}(?:reverse[- ]engineer|decompile|disassemble)", alltext, re.I)
    name = name_confusability(a.original_name, a.new_name)

    copy = json.loads(a.copy_report.read_text(encoding="utf-8")) if a.copy_report and a.copy_report.exists() else None
    window = ledger.window(a.ledger) if a.ledger and a.ledger.exists() else None

    items: list[tuple[str, str, str]] = []   # (level, area, text)
    def add(level, area, text): items.append((level, area, text))

    # copyright
    if copy is None:
        add("UNKNOWN", "copyright", "Copy-detection has not run — no evidence the rebuild is independent.")
    elif copy["verdict"] == "FAIL":
        add("HIGH", "copyright", f"Copy-detection FAILED ({len(copy['fail_files'])} file(s), {len(copy['asset_matches'])} asset match(es)). Rewrite before anything else.")
    elif copy["verdict"] == "REVIEW":
        add("MEDIUM", "copyright", f"Copy-detection needs review ({len(copy['review_files'])} file(s), {len(copy['copied_strings'])} verbatim strings).")
    else:
        add("LOW", "copyright", f"Copy-detection PASS — {copy['overall_literal_similarity']:.1%} literal overlap.")
    if window is None:
        add("UNKNOWN", "copyright", "No ledger — the clean-room window cannot be evidenced.")
    elif window["status"] != "intact":
        add("MEDIUM", "copyright", f"Clean-room window {window['status']}: {window.get('detail') or window.get('unseals_during_rebuild')}")
    else:
        add("LOW", "copyright", "Source was sealed for the whole rebuild (ledger-verified).")
    if lic == "none":
        add("MEDIUM", "copyright", "Source has NO license: all rights reserved. Reading public code is generally fine; reusing any expression of it is not.")
    elif lic in SOURCE_AVAILABLE:
        add("HIGH" if a.commercial else "MEDIUM", "license",
            f"Source is {lic} (source-available). These licenses often restrict competing commercial offerings — have counsel read the license text against your plan.")
    elif lic in COPYLEFT:
        add("MEDIUM", "license", f"Source is {lic}. A true clean-room rebuild is not a derivative work, but copyleft authors are more likely to scrutinise clones — keep the evidence packet ready.")
    # patents
    if patents or patent_mentions:
        add("MEDIUM", "patent", f"Patent signals in source ({', '.join(patents) or f'{patent_mentions} mention(s)'}). Clean room does NOT protect against patents — independent invention is not a defence.")
    else:
        add("UNKNOWN", "patent", "No patent signals in the repo. That does not mean there are no patents — a freedom-to-operate search is the only real answer for core algorithms.")
    # trademark
    if name["soundex_equal"] or name["ratio"] >= 0.75 or name["contains_original_word"]:
        add("HIGH", "trademark", f"New name '{a.new_name}' is confusable with '{a.original_name}' (similarity {name['ratio']:.0%}, sound-alike={name['soundex_equal']}, shares a word={name['contains_original_word']}). Pick a different name.")
    else:
        add("LOW", "trademark", f"New name is distinct from the original (similarity {name['ratio']:.0%}). Still search registries — other marks may exist.")
    if tm_notices or tm_policy:
        add("MEDIUM", "trademark", f"Source asserts trademarks: {', '.join(tm_notices) or ', '.join(tm_policy)}. Do not reuse names, logos, or trade dress.")
    # contract
    if re_ban:
        add("HIGH", "contract", f"Source terms forbid reverse engineering: \"{re_ban[0][:120]}\". If you accepted those terms, clean room does not cancel the contract.")
    add("UNKNOWN", "contract", "Did you accept a ToS/EULA/CLA for the original (signed up, installed, contributed)? If yes, give it to counsel.")

    rank = {"HIGH": 3, "MEDIUM": 2, "UNKNOWN": 1, "LOW": 0}
    top = max((rank[l] for l, _, _ in items), default=0)
    tier = {3: "HIGH", 2: "MEDIUM"}.get(top, "LOW")
    unknowns = sum(1 for l, _, _ in items if l == "UNKNOWN")

    a.out.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    L = ["# IP Risk Triage", "", f"## Tier: {tier}", "",
         f"Unknowns that only a human/lawyer can close: **{unknowns}**", "",
         "| Level | Area | Finding |", "|---|---|---|"]
    for lvl, area, text in sorted(items, key=lambda x: -rank[x[0]]):
        L.append(f"| {lvl} | {area} | {text} |")
    L += ["", "## What clean room covers",
          "- **Copyright:** yes. This is what the seal + copy-detection evidence is for.",
          "- **Patents:** no. Independent invention is not a patent defence.",
          "- **Trademarks:** no. Use a distinct name, logo, and look.",
          "- **Contracts (ToS/EULA):** no. An agreement you accepted still binds you.", "",
          "## Registry searches to run (manual, free)",
          f"- USPTO trademark search: https://tmsearch.uspto.gov/ — search \"{a.new_name}\" in your goods/services class",
          f"- WIPO Global Brand Database: https://branddb.wipo.int/ — search \"{a.new_name}\"",
          "- Google Patents (for core algorithms): https://patents.google.com/"]
    (a.out / "ip-risk.md").write_text("\n".join(L), encoding="utf-8")

    B = [f"# Counsel Brief — {a.new_name}", "", f"_Prepared {now} by repo-rebirth. Facts only; no legal conclusions._", "",
         "## 1. What we built",
         f"An independent implementation named **{a.new_name}** offering similar functionality to **{a.original_name}**."
         + (" Intended for commercial use." if a.commercial else " Commercial intent: not stated."), "",
         "## 2. What we studied",
         f"- Source license: **{lic}**" + (f" (`{lic_file}`)" if lic_file else ""),
         f"- Patent signals: {('files ' + ', '.join(patents)) if patents else f'{patent_mentions} textual mention(s)'}",
         f"- Trademark notices: {', '.join(tm_notices) or 'none found'}",
         f"- Reverse-engineering prohibitions found in repo text: {'yes' if re_ban else 'none found'}", "",
         "## 3. How we kept it independent",
         "- Source fetched via API into a read-only quarantine; never executed.",
         "- A behaviour-only specification was written; it contains no source code (spec lint enforced).",
         "- Before implementation, the source was sealed into a hashed archive and deleted from disk.",
         f"- Clean-room window: **{window['status'] if window else 'not evidenced'}**" + (f" ({window['rebuild_start']} → {window['rebuild_end']})" if window and window.get('rebuild_start') else ""),
         f"- Copy-detection (winnowing): **{copy['verdict'] if copy else 'not run'}**" + (f", {copy['overall_literal_similarity']:.1%} literal overlap, {len(copy['copied_strings'])} verbatim strings, {len(copy['asset_matches'])} asset matches" if copy else ""),
         f"- New name vs original: {name['ratio']:.0%} string similarity; sound-alike: {name['soundex_equal']}", "",
         "## 4. Questions for counsel",
         "1. Given the source license above and our intended use, is there any restriction on offering a competing product?",
         "2. Do any patents need a freedom-to-operate review for the core functionality?",
         f"3. Is \"{a.new_name}\" clear to use in our market and jurisdiction?",
         "4. Did any terms we accepted (ToS/EULA/CLA) restrict studying or reimplementing this product?", "",
         "## 5. Attached evidence",
         "- `ledger.jsonl` (hash-chained event log) and its head hash",
         "- `copy-report.json`, `scan-report.md`, the frozen specification",
         "- `CLEAN_ROOM_CERT.md`, `sbom.json`, `license-compat.md`"]
    (a.out / "counsel-brief.md").write_text("\n".join(B), encoding="utf-8")
    print(f"IP risk: {tier} ({unknowns} unknowns). Brief: {a.out / 'counsel-brief.md'}", file=sys.stderr)
    return {"LOW": 0, "MEDIUM": 1, "HIGH": 2}[tier]


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
