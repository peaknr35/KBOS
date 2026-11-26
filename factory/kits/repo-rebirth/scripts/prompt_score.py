#!/usr/bin/env python3
"""
prompt_score.py — how much of the real codebase does a rebuild prompt cover?

Scores ANY prompt (ours, one from another tool, one you wrote by hand)
against facts.json from repo_facts.py. A prompt that skips half the API
or the data model produces a rebuild that skips them too. This makes that
visible before anyone builds anything.

Coverage categories (empty categories drop out of the denominator):
  stack 15 · routes 20 · data models 20 · behaviours 20 · cli 10 · integrations/env 10 · run/test 5

Clean-room lint (any failure fails the prompt):
  - code fragments (same detector as spec_lint.py)
  - 8-word phrases copied from the source README (compared against hashed
    shingles stored in facts.json — the README text itself is not needed)
  - naming the original product (warning; error with --strict-brand)

Usage:
    python prompt_score.py --facts facts.json --prompt prompt.md [--min 70] [--strict-brand]
        [--out score.json] [--md score.md]
Exit: 0 meets --min and lint passes, 1 otherwise.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from spec_lint import CODE_LINE  # noqa: E402

WEIGHTS = {"stack": 15, "routes": 20, "models": 20, "behaviours": 20, "cli": 10, "api": 20, "integrations": 10, "run": 5}
STOP = set("the a an and or of to in on for with by is are be it its this that as at from into via per your you".split())


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.lower())


def words(s: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", s.lower())


def stem(w: str) -> str:
    for suf in ("ing", "ies", "es", "ed", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            return w[: -len(suf)] + ("y" if suf == "ies" else "")
    return w


def has_term(text: str, term: str) -> bool:
    term = term.strip().lower()
    if not term:
        return False
    if re.search(r"[^\w\s]", term):           # paths, dotted names: substring
        return term in text
    tw = [stem(w) for w in words(term)]
    tx = " " + " ".join(stem(w) for w in words(text)) + " "
    return (" " + " ".join(tw) + " ") in tx


def split_camel(s: str) -> str:
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", s)


def route_terms(path: str) -> list[str]:
    static = [s for s in path.split("/") if s and not re.match(r"^[:*{\[]", s)]
    if not static:
        return []
    return ["/" + "/".join(static), static[-1].replace("-", " ")]


def score(facts: dict, prompt: str, strict_brand: bool = False) -> dict:
    text = norm(prompt)
    cats: dict[str, dict] = {}

    def cat(name, items: list[tuple[str, list[str]]]):
        """items: (label, alternative terms) — covered if any term appears."""
        if not items:
            return
        hit = [lbl for lbl, terms in items if any(has_term(text, t) for t in terms)]
        cats[name] = {"covered": len(hit), "total": len(items), "missing": [lbl for lbl, _ in items if lbl not in hit]}

    stack_items = []
    for labels in facts.get("stack", {}).values():
        for l in labels:
            base = re.split(r"[ /(]", l)[0]
            stack_items.append((l, [l, base]))
    cat("stack", stack_items)

    r_items = []
    for r in facts.get("routes", []):
        terms = route_terms(r["path"])
        if r["path"] == "/" or not terms:
            continue
        label = (",".join(r.get("methods") or []) + " " if r.get("methods") else "") + r["path"]
        r_items.append((label.strip(), terms))
    cat("routes", r_items)

    m_items = []
    for m in facts.get("models", []):
        m_items.append((m["name"], [m["name"], split_camel(m["name"])]))
    cat("models", m_items)
    if "models" in cats:  # field coverage refines the model score
        fields = [(m["name"], f) for m in facts.get("models", []) for f in m.get("fields", [])
                  if f.lower() not in ("id", "createdat", "updatedat", "created_at", "updated_at")]
        if fields:
            fh = sum(1 for _, f in fields if has_term(text, split_camel(f).replace("_", " ")) or f.lower() in text)
            cats["models"]["field_coverage"] = round(fh / len(fields), 3)

    b_items = []
    for b in facts.get("behaviours", []):
        content = [stem(w) for w in words(b) if w not in STOP and len(w) > 2]
        if len(content) < 2:
            continue
        b_items.append((b, content))
    if b_items:
        tx = set(stem(w) for w in words(text))
        hit = [lbl for lbl, c in b_items if sum(1 for w in c if w in tx) / len(c) >= 0.6]
        cats["behaviours"] = {"covered": len(hit), "total": len(b_items), "missing": [l for l, _ in b_items if l not in hit]}

    orig_l = (facts.get("name") or "").lower()
    cat("cli", [(c["name"], [c["name"], c["name"].lstrip("-").replace("-", " ")])
                for c in facts.get("cli", []) if c["kind"] != "flag" and not (c["kind"] == "binary" and c["name"].lower() == orig_l)][:30])

    # library public API; names starting with the original product name are expected to be renamed,
    # so they count as covered when the rest of the name (WithCounter, .reset) appears
    a_items = []
    for a in facts.get("api", []):
        nm = a["name"]
        if orig_l and len(orig_l) >= 3 and nm.lower().startswith(orig_l):
            rest = nm[len(orig_l):]
            if not rest.strip("._"):
                continue                     # the function that IS the product name: renamed, nothing to check
            a_items.append((nm, ["~" + rest.lower()]))
        else:
            a_items.append((nm, [nm, split_camel(nm).lower()]))
    if a_items:
        low = prompt.lower()
        hit = [l for l, terms in a_items if any((t[1:] in low) if t.startswith("~") else (t.lower() in low or has_term(text, t)) for t in terms)]
        cats["api"] = {"covered": len(hit), "total": len(a_items), "missing": [l for l, _ in a_items if l not in hit]}

    i_items = [(i, [i, re.split(r"[ /(]", i)[0]]) for i in facts.get("integrations", [])]
    env = facts.get("env", {})
    i_items += [(v, [v]) for v in (env.get("declared", []) + env.get("used_in_code", []))[:20]]
    cat("integrations", i_items)

    run_items = []
    if facts.get("scripts", {}).get("test") or facts.get("counts", {}).get("test_files"):
        run_items.append(("tests", ["test", "tests"]))
    if facts.get("scripts", {}).get("dev") or facts.get("entrypoints"):
        run_items.append(("how to run", ["run", "start", "dev", "command", "cli", "entry"]))
    cat("run", run_items)

    total_w = sum(WEIGHTS[c] for c in cats)
    pts = 0.0
    for c, v in cats.items():
        frac = v["covered"] / v["total"]
        if c == "models" and "field_coverage" in v:
            frac = 0.6 * frac + 0.4 * v["field_coverage"]
        v["pct"] = round(frac * 100)
        pts += WEIGHTS[c] * frac
    # None = nothing measurable: "mentions tests" and "names the stack" alone can't earn 100/100
    substantive = any(c not in ("run", "stack") for c in cats)
    coverage = round(100 * pts / total_w) if total_w and substantive else None

    # ---- lint
    errors, warns = [], []
    code_lines = [l.strip() for l in prompt.splitlines() if CODE_LINE.match(l)]
    fences = re.findall(r"^```(\w+)", prompt, re.M)
    fences = [f for f in fences if f.lower() not in ("", "text", "txt", "mermaid", "bash", "sh", "shell", "console")]
    if code_lines or fences:
        errors.append(f"code in prompt ({len(code_lines)} code-shaped lines, {len(fences)} code fences) — describe behaviour instead")
    rh = set(facts.get("readme", {}).get("shingle_hashes", []))
    w = words(prompt)
    copied = {hashlib.sha1(" ".join(w[i:i + 8]).encode()).hexdigest()[:12] for i in range(max(0, len(w) - 7))} & rh
    if len(copied) > 3:
        errors.append(f"{len(copied)} eight-word phrases copied from the source README — paraphrase them")
    orig = facts.get("name", "")
    if orig and len(orig) >= 3 and re.search(rf"\b{re.escape(orig)}\b", prompt, re.I):
        (errors if strict_brand else warns).append(f"prompt names the original product '{orig}' (trademark: use a new name)")
    n = len(w)
    if n < 60:
        warns.append(f"very short prompt ({n} words) — agents fill gaps with guesses")
    if facts.get("safety", {}).get("verdict") == "RED":
        errors.append("source has RED safety findings — do not generate rebuild prompts for it")

    missing = []
    for c in ("routes", "models", "behaviours", "integrations", "cli", "stack"):
        for m in cats.get(c, {}).get("missing", [])[:8]:
            missing.append(f"{c}: {m}")

    return {"coverage": coverage, "categories": cats, "lint_errors": errors, "lint_warnings": warns,
            "word_count": n, "missing_top": missing[:30]}


def to_md(res: dict, title: str = "Prompt score") -> str:
    cov = "n/a (no measurable facts)" if res["coverage"] is None else f"{res['coverage']}/100"
    L = [f"# {title}", "", f"## Coverage: {cov}", "",
         f"Lint: {'PASS' if not res['lint_errors'] else 'FAIL'} · {res['word_count']} words", "",
         "| Category | Covered | % |", "|---|---|---|"]
    for c, v in res["categories"].items():
        extra = f" (fields {round(v['field_coverage'] * 100)}%)" if "field_coverage" in v else ""
        L.append(f"| {c} | {v['covered']}/{v['total']}{extra} | {v['pct']} |")
    if res["lint_errors"]:
        L += ["", "## Lint errors", *[f"- {e}" for e in res["lint_errors"]]]
    if res["lint_warnings"]:
        L += ["", "## Warnings", *[f"- {e}" for e in res["lint_warnings"]]]
    if res["missing_top"]:
        L += ["", "## Not covered (add these to the prompt)", *[f"- {m}" for m in res["missing_top"]]]
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--facts", type=Path, required=True)
    ap.add_argument("--prompt", type=Path, required=True)
    ap.add_argument("--min", type=int, default=70)
    ap.add_argument("--strict-brand", action="store_true")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--md", type=Path)
    a = ap.parse_args()
    facts = json.loads(a.facts.read_text(encoding="utf-8"))
    res = score(facts, a.prompt.read_text(encoding="utf-8", errors="replace"), a.strict_brand)
    if a.out:
        a.out.write_text(json.dumps(res, indent=2), encoding="utf-8")
    md = to_md(res, f"Prompt score — {a.prompt.name}")
    if a.md:
        a.md.write_text(md, encoding="utf-8")
    else:
        print(md)
    ok = (res["coverage"] is None or res["coverage"] >= a.min) and not res["lint_errors"]
    print(f"Score: {res['coverage'] if res['coverage'] is not None else 'n/a'}/100, lint {'PASS' if not res['lint_errors'] else 'FAIL'}", file=sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
