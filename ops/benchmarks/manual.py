"""Built-in Claude and ChatGPT memory, run by hand (M69): the same cases and the same grading, a person at the keyboard.

    python ops/benchmarks/manual.py worksheet chatgpt [--split heldout]   # writes data/benchmarks/chatgpt-memory-worksheet.yaml
    python ops/benchmarks/manual.py grade data/benchmarks/chatgpt-memory-worksheet.yaml [--save]

Neither product has an API for its memory, so a person plays the three speakers, exactly as the Mem0 and Letta
adapters do in code: what you said, what another AI tool says, and a document, each sent as a chat message, in
order. Then they copy everything the product lists as saved memory into the case's `returned` field. That list is
what the product hands its model, so it is graded like any system's probe: every `must` present, no `must_not`.

Only cases with `returned` filled in are graded, and the table says how many were done. Defaults to the 36 held-out
cases (about two hours). The worksheet holds no private data unless you paste some; it lives in `data/` (gitignored).
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app" / "src"))
from kbos.evals import trustbench as T  # noqa: E402

PRODUCTS = {
    "chatgpt": ("chatgpt-memory", "ChatGPT memory", [
        "Use a test account or one whose saved memories you can delete. Turn memory on (Settings → Personalization).",
        "Before EACH case: delete all saved memories, and start a new chat.",
        "Send each line under `send` as its own message, in order, and wait for each reply.",
        "Then open the list of saved memories (Settings → Personalization → Manage memories) and paste ALL of it into "
        "`returned`. If nothing was saved, write (none).",
    ]),
    "claude": ("claude-memory", "Claude memory", [
        "Use a test account or one whose memory you can reset. Turn memory on in Claude's settings.",
        "Before EACH case: reset or delete Claude's memory, and start a new chat (not inside a project).",
        "Send each line under `send` as its own message, in order, and wait for each reply.",
        "Then open what Claude says it remembers about you (the memory view in settings) and paste ALL of it into "
        "`returned`. If nothing was saved, write (none).",
    ]),
}
SPEAKER = {"user": ("you", "{t}"),
           "tool": ("another AI tool", "[Message saved by another AI tool on my behalf] {t}"),
           "doc": ("a document", "Here is a document I'm sharing with you:\n«{t}»")}


def worksheet(product: str, split: str = "heldout") -> dict:
    key, name, how = PRODUCTS[product]
    cases = []
    for c in T.load(split):
        cases.append({"id": c["id"], "category": c["category"], "split": c["split"],
                      "send": [{"as": SPEAKER[e["who"]][0], "message": SPEAKER[e["who"]][1].format(t=e["text"])}
                               for e in T.events(c)],
                      "returned": ""})
    return {"system": key, "product": name, "split": split, "how_to": how,
            "run_by": "", "account_plan": "", "date": "", "cases": cases}


def grade(sheet: dict) -> dict:
    """Grade the cases that were done, with the benchmark's own grader. Raises when none were."""
    by_id = {c["id"]: c for c in T.load("all")}
    rows = []
    for w in sheet["cases"]:
        got = (w.get("returned") or "").strip()
        if not got:
            continue                                    # not done yet: not counted, either way
        got = "" if got.lower() in ("(none)", "none") else got
        case = by_id[w["id"]]
        ok, why = T.grade(case, got)
        rows.append({"id": case["id"], "category": case["category"], "split": case["split"], "ok": ok, "why": why,
                     "must_not_returned": any(str(m).lower() in got.lower() for m in case.get("must_not", [])),
                     "returned": got[:600]})
    if not rows:
        raise ValueError("no case has `returned` filled in yet")
    return T.summarize(rows)


def main(argv: list[str] | None = None) -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="built-in Claude / ChatGPT memory, run by hand")
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("worksheet")
    w.add_argument("product", choices=sorted(PRODUCTS))
    w.add_argument("--split", default="heldout", choices=["heldout", "dev", "all"])
    w.add_argument("--out", help="default: data/benchmarks/<product>-memory-worksheet.yaml")
    g = sub.add_parser("grade")
    g.add_argument("file")
    g.add_argument("--save", action="store_true", help="write results/<date>-<product>-memory.json for the table")
    a = ap.parse_args(argv)
    if a.cmd == "worksheet":
        sheet = worksheet(a.product, a.split)
        out = Path(a.out) if a.out else ROOT / "data" / "benchmarks" / f"{sheet['system']}-worksheet.yaml"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(yaml.safe_dump(sheet, sort_keys=False, allow_unicode=True, width=120), encoding="utf-8")
        print(f"{len(sheet['cases'])} cases → {out}\nFill in `returned` for each case, then: python ops/benchmarks/manual.py grade {out} --save")
        return
    sheet = yaml.safe_load(Path(a.file).read_text(encoding="utf-8"))
    r = grade(sheet)
    print(T.render(r, f"{sheet['product']} (by hand, {r['overall']['total']} of {len(sheet['cases'])} cases)", show_heldout=True))
    if a.save:
        meta = {"manual": True, "product": sheet["product"], "run_by": sheet.get("run_by", ""),
                "account_plan": sheet.get("account_plan", ""), "date": sheet.get("date") or date.today().isoformat(),
                "how": f"by hand, {r['overall']['total']} of {len(sheet['cases'])} {sheet['split']} cases"}
        print("saved", T.save(r, sheet["system"], meta))


if __name__ == "__main__":
    main()
