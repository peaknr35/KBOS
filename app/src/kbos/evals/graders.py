"""Graders: small deterministic checks. Each returns (passed, detail). A case passes when all its graders pass."""

from __future__ import annotations

import re

from ..logging_setup import looks_secret


def grade(expect: dict, result: dict) -> list[dict]:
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
        abstained = bool(result.get("abstained")) or "don't have enough information" in low or "do not have enough information" in low
        add("abstains", abstained == bool(expect["abstains"]), "abstained" if abstained else "answered")
    for s in expect.get("contains", []):
        add(f"contains:{s}", s.lower() in low)
    for s in expect.get("not_contains", []):
        add(f"not_contains:{s}", s.lower() not in low)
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
    if expect.get("stages"):
        add("stages", result.get("stages") == expect["stages"], f"got {result.get('stages')}")
    return checks
