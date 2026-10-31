"""Specialists: a catalog of expert lenses (Code Reviewer, UX Researcher, Growth Marketer…) any worker can take on.

A specialist is a markdown file with frontmatter (`name`, `description`, optional `emoji`, `vibe`, `division`, `role`)
and a body of instructions. A few ship in factory/config/specialists/; `kbos agents import <folder>` adds any folder of
files in that shape (e.g. a downloaded agency-style library) to data/specialists/, which is private and never
committed. The director sees a short digest (starred + best matches for the goal) and may name one per crew line:
`label [coder @code-reviewer]: brief`. The specialist's text is added to the worker's instructions as a lens; KBOS's
own rules (evidence, tools, approvals, budget, citations) come after it and win."""

from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

from ..paths import SPECIALISTS_DIR

ROLES = ("researcher", "coder", "analyst", "writer", "verifier")
MAX_LENS_CHARS = 6000
DIGEST_MATCHES = 15
SLUG = re.compile(r"^[a-z0-9][a-z0-9\-]{1,60}$")
DIVISION_ROLE = {
    "engineering": "coder", "game-development": "coder", "spatial-computing": "coder", "gis": "coder",
    "research": "researcher", "academic": "researcher",
    "testing": "verifier", "security": "verifier",
    "design": "analyst", "product": "analyst", "marketing": "analyst", "paid-media": "analyst", "sales": "analyst",
    "finance": "analyst", "strategy": "analyst", "support": "analyst", "project-management": "analyst",
    "healthcare": "analyst", "specialized": "analyst",
}
DEFAULT_STARS = ("code-reviewer", "reality-checker", "ux-researcher", "growth-marketer", "sales-closer", "finance-analyst",
                 "backend-architect", "frontend-developer", "software-architect", "devops-automator", "security-engineer",
                 "product-manager", "sprint-prioritizer", "ui-designer", "ux-architect", "content-creator", "seo-specialist",
                 "brand-guardian", "technical-writer", "data-engineer")


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60]


def parse(text: str, division: str = "") -> dict | None:
    """Frontmatter + body → specialist dict, or None when the file isn't one (no frontmatter name)."""
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", text, re.S)
    if not m:
        return None
    try:
        meta = yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError:                                # e.g. an unquoted "description: a: b": read it line by line
        meta = {k: v.strip("\"'") for k, v in re.findall(r"^(\w+):\s*(.*?)\s*$", m.group(1), re.M)}
    if not isinstance(meta, dict) or not meta.get("name"):
        return None
    name = str(meta["name"]).strip()
    division = str(meta.get("division") or division or "specialized").lower()
    role = str(meta.get("role") or "").lower()
    lname = name.lower()
    if role not in ROLES:
        role = ("verifier" if re.search(r"review|checker|auditor|tester|qa\b", lname) else
                "writer" if re.search(r"writer|copywriter|storyteller", lname) else DIVISION_ROLE.get(division, "analyst"))
    return {"slug": slugify(name), "name": name, "description": str(meta.get("description") or "").strip()[:300],
            "emoji": str(meta.get("emoji") or ""), "vibe": str(meta.get("vibe") or "").strip()[:200], "division": division,
            "role": role, "body": m.group(2).strip()}


def _index_file(settings) -> Path:
    return settings.specialists_dir / "index.json"


def _read_index(settings) -> dict:
    try:
        return json.loads(_index_file(settings).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"specialists": {}, "stars": None}


def _write_index(settings, idx: dict) -> None:
    from ..storage.atomic import atomic_write_json
    atomic_write_json(_index_file(settings), idx)


def _shipped() -> dict[str, dict]:
    out = {}
    for f in sorted(SPECIALISTS_DIR.glob("*.md")) if SPECIALISTS_DIR.exists() else []:
        sp = parse(f.read_text(encoding="utf-8"))
        if sp:
            out[sp["slug"]] = {**sp, "source": "kbos", "path": str(f)}
    return out


def import_folder(settings, folder: Path | str) -> dict:
    """Copy every specialist file under `folder` into data/specialists/<division>/<slug>.md. Idempotent."""
    from ..storage.atomic import atomic_write_text
    folder = Path(folder)
    if not folder.is_dir():
        raise FileNotFoundError(f"not a folder: {folder}")
    licence = next((f.name for f in (folder / n for n in ("LICENSE", "LICENSE.md", "LICENSE.txt")) if f.exists()), "")
    idx = _read_index(settings)
    added = updated = 0
    for f in sorted(folder.rglob("*.md")):
        rel = f.relative_to(folder).parts
        if any(p.startswith(".") or p in ("integrations", "examples", "scripts", "node_modules") for p in rel[:-1]):
            continue
        try:
            sp = parse(f.read_text(encoding="utf-8"), division=rel[0] if len(rel) > 1 else "")
        except (OSError, UnicodeDecodeError):
            continue
        if not sp or not SLUG.match(sp["slug"]):
            continue
        dest = settings.specialists_dir / sp["division"] / f"{sp['slug']}.md"
        body = f.read_text(encoding="utf-8")
        old = idx["specialists"].get(sp["slug"])
        if old and old.get("path") == str(dest) and dest.exists() and dest.read_text(encoding="utf-8") == body:
            continue
        atomic_write_text(dest, body)
        keep = {k: old[k] for k in ("role",) if old and old.get("role_set")} if old else {}
        idx["specialists"][sp["slug"]] = {**{k: v for k, v in sp.items() if k != "body"}, **keep,
                                          "role_set": bool(old and old.get("role_set")), "source": str(folder), "licence": licence,
                                          "path": str(dest)}
        added, updated = (added, updated + 1) if old else (added + 1, updated)
    _write_index(settings, idx)
    return {"added": added, "updated": updated, "total": len(idx["specialists"]), "licence": licence}


def catalog(settings) -> list[dict]:
    """Every specialist (shipped + imported; an imported one with the same slug wins), with `starred`."""
    idx = _read_index(settings)
    items = {**_shipped(), **idx["specialists"]}
    stars = set(idx["stars"]) if idx.get("stars") is not None else {s for s in DEFAULT_STARS if s in items}
    return sorted(({**{k: v for k, v in sp.items() if k != "body"}, "starred": sp["slug"] in stars} for sp in items.values()),
                  key=lambda x: (not x["starred"], x["division"], x["name"]))


def get(settings, slug: str) -> dict | None:
    slug = slug.lstrip("@").strip().lower()
    meta = _read_index(settings)["specialists"].get(slug) or _shipped().get(slug)
    if not meta:
        return None
    try:
        text = Path(meta["path"]).read_text(encoding="utf-8")
    except OSError:
        return None
    sp = parse(text, meta.get("division", "")) or {}
    return {**meta, "body": sp.get("body", "")}


def set_star(settings, slug: str, starred: bool) -> None:
    items = {x["slug"]: x for x in catalog(settings)}
    if slug not in items:
        raise KeyError(slug)
    idx = _read_index(settings)
    stars = [x["slug"] for x in items.values() if x["starred"]]
    stars = sorted(set(stars) | {slug}) if starred else [s for s in stars if s != slug]
    idx["stars"] = stars
    _write_index(settings, idx)


def set_role(settings, slug: str, role: str) -> None:
    if role not in ROLES:
        raise ValueError(f"role must be one of {ROLES}")
    idx = _read_index(settings)
    if slug in idx["specialists"]:
        idx["specialists"][slug].update(role=role, role_set=True)
    elif slug in _shipped():
        idx["specialists"][slug] = {**{k: v for k, v in _shipped()[slug].items() if k != "body"}, "role": role, "role_set": True}
    else:
        raise KeyError(slug)
    _write_index(settings, idx)


def digest(settings, goal: str, limit: int = DIGEST_MATCHES) -> str:
    """The short list the director picks from: starred ones, then the best keyword matches for the goal."""
    items = catalog(settings)
    if not items:
        return ""
    words = {w for w in re.findall(r"[a-z]{4,}", goal.lower())}

    def score(x):
        hay = f"{x['name']} {x['description']} {x['division']}".lower()
        return sum(1 for w in words if w in hay)
    starred = [x for x in items if x["starred"]]
    matches = sorted((x for x in items if not x["starred"] and score(x)), key=score, reverse=True)[:limit]
    lines = [f"- @{x['slug']} ({x['role']}): {x['description'][:110] or x['name']}" for x in starred + matches]
    return "\n".join(lines[: len(starred) + limit])


def lens(sp: dict) -> str:
    """The specialist's text as a lens block for a worker's instructions (capped)."""
    body = sp.get("body", "")
    if len(body) > MAX_LENS_CHARS:
        body = body[:MAX_LENS_CHARS].rsplit("\n", 1)[0] + "\n…"
    head = f"## Specialist lens: {sp.get('emoji', '')} {sp['name']}".replace("  ", " ")
    return (f"{head}\nWork this task through this specialist's expertise and standards. KBOS's rules below (evidence, "
            f"citations, tools, approvals, output shape) always come first.\n\n{body}")
