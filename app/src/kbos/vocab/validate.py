"""The vocabulary's schema (factory/config/vocabulary/): which term types exist and which named relationships may join
them. Code only: a relation that isn't listed, or doesn't fit its types, is refused with the reason."""

from __future__ import annotations

from functools import lru_cache

import yaml

from ..paths import VOCAB_DIR


class VocabError(ValueError):
    pass


@lru_cache(maxsize=1)
def _load(name: str) -> dict:
    try:
        return yaml.safe_load((VOCAB_DIR / name).read_text(encoding="utf-8")) or {}
    except OSError:
        return {}


def types() -> dict[str, dict]:
    return dict(_load("types.yaml").get("types") or {"concept": {"label": "Concept", "layer": "other"}})


def relations() -> dict[str, dict]:
    return dict(_load("relations.yaml").get("relations") or {"associated-with": {"from": ["*"], "to": ["*"]}})


def version() -> int:
    return int(_load("types.yaml").get("version") or 1)


def norm_type(t: str | None) -> str:
    t = (t or "concept").strip().lower().replace(" ", "-").replace("_", "-")
    if t not in types():
        raise VocabError(f'unknown type "{t}": use one of {", ".join(types())}')
    return t


def norm_relation(r: str) -> str:
    return (r or "").strip().lower().replace(" ", "-").replace("_", "-")


def _expand(names: list[str]) -> set[str]:
    groups = _load("relations.yaml").get("groups") or {}
    out: set[str] = set()
    for n in names or []:
        if n == "*":
            return set(types())
        out |= set(groups.get(n[1:], [])) if n.startswith("@") else {n}
    return out


def relation_problem(relation: str, from_type: str, to_type: str) -> str | None:
    """None when `from_type --relation--> to_type` is allowed, else why not."""
    rel = relations().get(norm_relation(relation))
    if rel is None:
        return f'"{relation}" is not a named relation (use one of {", ".join(relations())})'
    if from_type not in _expand(rel.get("from", ["*"])):
        return f'a {from_type} can\'t "{relation}" anything (allowed from: {", ".join(rel.get("from", []))})'
    if to_type not in _expand(rel.get("to", ["*"])):
        return f'"{relation}" can\'t point at a {to_type} (allowed to: {", ".join(rel.get("to", []))})'
    return None
