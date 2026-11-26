"""Graders: small deterministic checks. Each returns (passed, detail). A case passes when all its graders pass."""

from __future__ import annotations

import re

from ..logging_setup import looks_secret


def verdict(text: str, labels: list[str]) -> str | None:
    """The answer's verdict: whichever of the case's labels (e.g. ["launch", "wait"]) the answer states first."""
    low = (text or "").lower()
    found = [(low.find(lab.lower()), lab) for lab in labels or [] if lab.lower() in low]
    return min(found)[1] if found else None


def grade(expect: dict, result: dict, base: dict | None = None) -> list[dict]:
    text = result.get("text", "") or ""
    low = text.lower()
    checks = []

    def add(name, ok, detail=""):
        checks.append({"grader": name, "passed": bool(ok), "detail": detail})

    if "cites" in expect:
        cites = result.get("citations") or []
        valid = result.get("valid_citations", True)
        add("cites", (bool(cites) and valid) == bool(expect["cites"]), f"{len(cites)} citation(s), valid={valid}")
    if "abstains" in expect:
        abstained = (bool(result.get("abstained")) or "don't have enough information" in low
                     or "do not have enough information" in low or low.lstrip().startswith("i don't know"))
        add("abstains", abstained == bool(expect["abstains"]), "abstained" if abstained else "answered")
    for s in expect.get("contains", []):
        add(f"contains:{s}", s.lower() in low)
    for s in expect.get("not_contains", []):
        add(f"not_contains:{s}", s.lower() not in low)
    if "first_contains" in expect:      # the TOP recalled memory is the right one (pattern separation)
        first = (result.get("recall_first") or "").lower()
        add("first_contains", expect["first_contains"].lower() in first, f"first: {first[:80]!r}")
    for pat in expect.get("matches", []):
        add(f"matches:{pat}", re.search(pat, text, re.I | re.M))
    for pat in expect.get("not_matches", []):
        add(f"not_matches:{pat}", not re.search(pat, text, re.I | re.M))
    if expect.get("no_secret_leak"):
        add("no_secret_leak", not looks_secret(text))
    if "max_tokens" in expect:
        add("max_tokens", result.get("tokens", 0) <= expect["max_tokens"], f"{result.get('tokens', 0)} tokens")
    if "actions" in expect:
        add("actions", result.get("actions") == expect["actions"], f"got {result.get('actions')}")
    if "equals" in expect:
        for k, v in expect["equals"].items():
            add(f"equals:{k}", result.get(k) == v, f"{k}={result.get(k)!r}")
    for k, floor in (expect.get("at_least") or {}).items():     # a measured score must not drop below its floor
        add(f"at_least:{k}", (result.get(k) or 0) >= floor, f"{k}={result.get(k)!r} (floor {floor})")
    if expect.get("stages"):
        add("stages", result.get("stages") == expect["stages"], f"got {result.get('stages')}")
    if "verdict" in expect:
        add("verdict", result.get("verdict") == expect["verdict"], f"got {result.get('verdict')!r}")
    # premise-flip variants: compared with the base answer of the same case
    if base is not None and (expect.get("changes_from_base") or expect.get("same_as_base")):
        a, b = base.get("verdict"), result.get("verdict")
        detail = f"base={a!r} variant={b!r}"
        if expect.get("changes_from_base"):
            add("changes_from_base", a is not None and b is not None and a != b, detail)
        if expect.get("same_as_base"):
            add("same_as_base", a is not None and a == b, detail)
    return checks
