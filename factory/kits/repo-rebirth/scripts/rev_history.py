#!/usr/bin/env python3
"""
rev_history.py — your investigation history, kept on your machine and organised.

    $RRS_HOME/investigations/
      index.jsonl                       one line per investigation (fast listing)
      <id>/investigation.json           everything: question, target identity, evidence, claims
      <id>/report.md  report.html       the readable answer (HTML has screenshots inline)
      <id>/recreate.md                  clean-room plan for your project
      <id>/ledger.jsonl                 hash-chained record of what was done, in order
      <id>/shots/  <id>/safety/         screenshots; malware-scan report

    python rev_history.py list [--search text] [--target name]
    python rev_history.py show <id> [--evidence E3]
    python rev_history.py diff <id-a> <id-b>
    python rev_history.py verify <id>          re-read every cited byte; say what changed
    python rev_history.py export <id> --out bundle.zip
    python rev_history.py note <id> "text"
    python rev_history.py log <id>             what happened, step by step (the ledger)
    python rev_history.py rerun <id>           same question again (e.g. after an app update), then a diff
IDs can be shortened to any unique prefix or suffix, or "last".
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rev_targets  # noqa: E402


def root() -> Path:
    p = rev_targets.rrs_home() / "investigations"
    p.mkdir(parents=True, exist_ok=True)
    return p


def inv_dir(inv_id: str) -> Path:
    return root() / inv_id


def save(rec: dict) -> None:
    d = inv_dir(rec["id"])
    d.mkdir(parents=True, exist_ok=True)
    (d / "investigation.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False, default=list), encoding="utf-8")
    line = {"id": rec["id"], "created": rec["created"], "label": rec.get("label"), "kind": rec["target"]["kind"],
            "target": rec["target"]["target"], "digest": rec["target"]["digest"], "question": rec["question"],
            "feature": rec["terms"]["feature"], "safety": rec["safety"].get("verdict"), "claims": len(rec["claims"]),
            "evidence": len(rec["evidence"]), "verified": rec["verification"]["ok"], "parent": rec.get("parent"),
            "answered": sum(1 for c in rec["checklist"] if c["status"] == "answered"), "questions": len(rec["checklist"])}
    with open(root() / "index.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")


def index() -> list[dict]:
    p = root() / "index.jsonl"
    rows = {}
    if p.exists():
        for ln in p.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(ln)
                rows[r["id"]] = r
            except Exception:  # noqa: BLE001
                continue
    for d in root().iterdir():
        if d.is_dir() and d.name not in rows and (d / "investigation.json").exists():
            try:
                rec = json.loads((d / "investigation.json").read_text(encoding="utf-8"))
                rows[d.name] = {"id": d.name, "created": rec["created"], "label": rec.get("label"), "kind": rec["target"]["kind"],
                                "target": rec["target"]["target"], "question": rec["question"], "feature": rec["terms"]["feature"]}
            except Exception:  # noqa: BLE001
                pass
    return sorted((r for r in rows.values() if (root() / r["id"]).exists()), key=lambda r: r["created"])


def resolve(ref: str) -> str:
    rows = index()
    if ref == "last":
        if not rows:
            raise KeyError("no investigations yet")
        return rows[-1]["id"]
    hits = [r["id"] for r in rows if r["id"] == ref] or [r["id"] for r in rows if r["id"].startswith(ref) or r["id"].endswith(ref)]
    if len(hits) != 1:
        raise KeyError(f"{'no' if not hits else 'more than one'} investigation matches {ref!r}")
    return hits[0]


def load(ref: str) -> dict:
    i = resolve(ref)
    return json.loads((inv_dir(i) / "investigation.json").read_text(encoding="utf-8"))


def public(rec: dict) -> dict:
    out = {k: v for k, v in rec.items() if not k.startswith("_")}
    out["paths"] = {"folder": str(inv_dir(rec["id"])), "report_html": str(inv_dir(rec["id"]) / "report.html"),
                    "report_md": str(inv_dir(rec["id"]) / "report.md"), "recreate_md": str(inv_dir(rec["id"]) / "recreate.md")}
    return out


def summary_view(rec: dict) -> dict:
    """Compact, summary-first view for agents: the answer and IDs, not every excerpt."""
    ex = rec["explanation"]
    return {"id": rec["id"], "question": rec["question"], "target": {k: rec["target"].get(k) for k in ("kind", "label", "target", "digest")},
            "safety": rec["safety"].get("verdict"), "summary": ex["summary"],
            "explanation": [" ".join(f"{p['text']} [{', '.join(p['cites'])}]" for p in para) for para in ex["paragraphs"]],
            "checklist": [{"q": c["question"], "status": c["status"], "evidence": c["evidence"]} for c in rec["checklist"]],
            "claims": [{"id": c["id"], "type": c["type"], "text": c["text"], "evidence": c["evidence"]} for c in rec["claims"]],
            "evidence_index": [{"id": e["id"], "kind": e["kind"], "title": e["title"]} for e in rec["evidence"]],
            "unknowns": rec["unknowns"], "limitations": rec["limitations"], "verified": rec["verification"],
            "screenshots": [s["path"] for s in rec.get("shots", [])],
            "recreate": {"stack": rec["recreate"]["stack"], "components": rec["recreate"]["components"],
                         "tests": rec["recreate"]["tests"], "clean_room_pass": rec["recreate"]["clean_room"]["pass"],
                         **({"withheld": rec["recreate"]["withheld"]} if rec["recreate"].get("withheld") else {})},
            "paths": public(rec)["paths"]}


def brief(rec: dict) -> str:
    L = [f"\n{rec['label']} — {rec['question']}", "=" * 72, rec["explanation"]["summary"], ""]
    for para in rec["explanation"]["paragraphs"]:
        for p in para:
            mark = {"observed": "•", "inferred": "~"}.get(p.get("type", "observed"), "•")
            L.append(f" {mark} {p['text']}  [{', '.join(p['cites'])}]")
        L.append("")
    L.append("Checklist")
    for c in rec["checklist"]:
        L.append(f"  [{'x' if c['status'] == 'answered' else ('~' if c['status'] == 'partial' else ' ')}] {c['question']}  {c['status']}")
    if rec["unknowns"]:
        L.append("\nUnknowns (and how to resolve them)")
        for u in rec["unknowns"][:6]:
            L.append(f"  ? {u['text']}  → {u['next']}")
    v = rec["verification"]
    cr = rec["recreate"]["clean_room"]
    L += ["", f"Safety scan: {rec['safety'].get('verdict')}   Evidence: {len(rec['evidence'])}   Claims: {len(rec['claims'])}   "
              f"Citations re-checked: {v['checked']} ({'all match' if v['ok'] else str(len(v['problems'])) + ' problem(s)'})   "
              f"Recreate plan clean-room check: {'PASS' if cr['pass'] else 'FAIL'}",
          f"Report:   {inv_dir(rec['id']) / 'report.html'}",
          f"Recreate: {'WITHHELD: ' + rec['recreate']['withheld'] if rec['recreate'].get('withheld') else inv_dir(rec['id']) / 'recreate.md'}",
          f"ID:       {rec['id']}   (• observed  ~ inferred)"]
    return "\n".join(L)


def diff(a: dict, b: dict) -> dict:
    ca = {c["text"] for c in a["claims"]}
    cb = {c["text"] for c in b["claims"]}
    fa = {e.get("file"): e.get("file_sha256") for e in a["evidence"] if e.get("file_sha256")}
    fb = {e.get("file"): e.get("file_sha256") for e in b["evidence"] if e.get("file_sha256")}
    sa = {c["question"]: c["status"] for c in a["checklist"]}
    sb = {c["question"]: c["status"] for c in b["checklist"]}
    return {"a": a["id"], "b": b["id"], "same_target_bytes": a["target"]["digest"] == b["target"]["digest"],
            "summary_changed": a["explanation"]["summary"] != b["explanation"]["summary"],
            "summary_a": a["explanation"]["summary"], "summary_b": b["explanation"]["summary"],
            "claims_added": sorted(cb - ca), "claims_removed": sorted(ca - cb),
            "files_changed": sorted(k for k in fa.keys() & fb.keys() if fa[k] != fb[k]),
            "checklist_changed": {q: [sa.get(q), sb.get(q)] for q in sa.keys() | sb.keys() if sa.get(q) != sb.get(q)}}


def reverify(rec: dict) -> dict:
    import rev_investigate
    files = None
    if any(e.get("virtual") for e in rec["evidence"]) and rec.get("_root") and Path(rec["_root"]).exists():
        import rev_code
        files = rev_code.analyze(Path(rec["_root"])).files
    return rev_investigate.verify(rec, files)


def export(rec: dict, out: Path) -> dict:
    d = inv_dir(rec["id"])
    manifest = {"id": rec["id"], "files": {}}
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(d.rglob("*")):
            if p.is_file():
                rel = p.relative_to(d).as_posix()
                data = p.read_bytes()
                z.writestr(rel, data)
                manifest["files"][rel] = hashlib.sha256(data).hexdigest()
        z.writestr("manifest.json", json.dumps(manifest, indent=2))
    return {"path": str(out), "files": len(manifest["files"])}


def note(rec: dict, text: str) -> None:
    import ledger as L
    L.append(inv_dir(rec["id"]) / "ledger.jsonl", "note", {"text": text})


def ledger_view(rec: dict) -> list[dict]:
    import ledger as L
    p = inv_dir(rec["id"]) / "ledger.jsonl"
    ok, msg = L.verify(p)
    rows = L.read(p)
    return [{"ok": ok, "check": msg}] + [{"at": r.get("ts") or r.get("time"), "event": r.get("event"), "data": r.get("data")} for r in rows]


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list"); p.add_argument("--search"); p.add_argument("--target"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("show"); p.add_argument("id"); p.add_argument("--evidence"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("diff"); p.add_argument("a"); p.add_argument("b")
    p = sub.add_parser("verify"); p.add_argument("id")
    p = sub.add_parser("export"); p.add_argument("id"); p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("note"); p.add_argument("id"); p.add_argument("text")
    p = sub.add_parser("log"); p.add_argument("id")
    p = sub.add_parser("rerun"); p.add_argument("id"); p.add_argument("--project")
    a = ap.parse_args()
    try:
        if a.cmd == "list":
            rows = index()
            if a.search:
                rows = [r for r in rows if a.search.lower() in json.dumps(r).lower()]
            if a.target:
                rows = [r for r in rows if a.target.lower() in (str(r.get("label")) + str(r.get("target"))).lower()]
            if a.json:
                print(json.dumps(rows, indent=2))
                return 0
            if not rows:
                print("No investigations yet. Try: rrs.py investigate <app> \"How does search work?\"")
            by_target: dict[str, list] = {}
            for r in rows:
                by_target.setdefault(f"{r.get('label')}  ({r.get('kind')})", []).append(r)
            for t, rs in by_target.items():
                print(t)
                for r in rs:
                    ok = "✓" if r.get("verified") else "!"
                    print(f"  {ok} {r['id']}  {r['created'][:16].replace('T', ' ')}  {r['question'][:60]}"
                          f"  [{r.get('answered', '?')}/{r.get('questions', '?')} answered]" + ("  ↻ rerun" if r.get("parent") else ""))
            return 0
        rec = load(a.id)
        if a.cmd == "show":
            if a.evidence:
                e = next((x for x in rec["evidence"] if x["id"] == a.evidence.upper()), None)
                print(json.dumps(e, indent=2, ensure_ascii=False) if e else f"no evidence {a.evidence}")
            elif a.json:
                print(json.dumps(summary_view(rec), indent=2, ensure_ascii=False))
            else:
                print(brief(rec))
        elif a.cmd == "diff":
            print(json.dumps(diff(rec, load(a.b)), indent=2, ensure_ascii=False))
        elif a.cmd == "verify":
            v = reverify(rec)
            print(json.dumps(v, indent=2))
            return 0 if v["ok"] else 1
        elif a.cmd == "export":
            print(json.dumps(export(rec, a.out), indent=2))
        elif a.cmd == "note":
            note(rec, a.text)
            print("noted")
        elif a.cmd == "rerun":
            import rev_investigate
            new = rev_investigate.run(rec["target"]["target"], rec["question"], a.project or rec["recreate"].get("project"),
                                      False, None, "none", True, False, rec["id"])
            print(brief(new))
            dd = diff(rec, new)
            print(f"\nCompared with {rec['id']}: target bytes {'unchanged' if dd['same_target_bytes'] else 'CHANGED'}; "
                  f"{len(dd['claims_added'])} claim(s) added, {len(dd['claims_removed'])} removed, {len(dd['files_changed'])} cited file(s) changed")
            for c in dd["claims_added"][:8]:
                print(f"  + {c}")
            for c in dd["claims_removed"][:8]:
                print(f"  - {c}")
        elif a.cmd == "log":
            for r in ledger_view(rec):
                print(json.dumps(r, ensure_ascii=False))
    except KeyError as e:
        print(str(e).strip("'\""), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
