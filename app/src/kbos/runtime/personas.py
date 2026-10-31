"""Load / save personas from factory/config/agents/*.yaml (a persona is configuration, not code)."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

import yaml

from ..paths import AGENTS_DIR as _AGENTS_DIR

ROLES = ("director", "researcher", "coder", "analyst", "writer", "verifier")
AGENTS_DIR = _AGENTS_DIR


@dataclass
class Persona:
    name: str
    role: str
    description: str = ""
    provider: str = "default"
    model: str = "default"
    retrieval_profile: str = "answer"
    allowed_tools: list[str] = field(default_factory=list)
    max_steps: int = 6
    instructions: str = ""
    builtin: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


def load_personas(directory: Path | None = None) -> dict[str, Persona]:
    directory = directory or AGENTS_DIR
    out: dict[str, Persona] = {}
    for f in sorted(directory.glob("*.yaml")):
        data = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        if data.get("role") not in ROLES:
            continue
        fields = {k: v for k, v in data.items() if k in Persona.__dataclass_fields__}
        p = Persona(**fields)
        out[p.name] = p
    for role in ROLES:  # always have a default per role, even if files were deleted
        out.setdefault(role, Persona(name=role, role=role, builtin=True))
    return out


def get_persona(name: str | None, role: str) -> Persona:
    personas = load_personas()
    p = personas.get(name or role)
    if p is None or p.role != role:
        p = personas[role]
    return p


def save_persona(data: dict, directory: Path | None = None) -> Persona:
    directory = directory or AGENTS_DIR
    name = re.sub(r"[^a-z0-9\-]", "-", str(data.get("name", "")).lower()).strip("-")
    if not name:
        raise ValueError("persona needs a name")
    if data.get("role") not in ROLES:
        raise ValueError(f"role must be one of {ROLES}")
    existing = load_personas(directory).get(name)
    p = Persona(**{**{k: v for k, v in data.items() if k in Persona.__dataclass_fields__}, "name": name,
                   "builtin": bool(existing and existing.builtin)})
    directory.mkdir(parents=True, exist_ok=True)
    from ..storage.atomic import atomic_write_text
    atomic_write_text(directory / f"{name}.yaml", yaml.safe_dump(p.to_dict(), sort_keys=False, allow_unicode=True))
    return p


def delete_persona(name: str, directory: Path | None = None) -> None:
    directory = directory or AGENTS_DIR
    p = load_personas(directory).get(name)
    if p is None:
        raise KeyError(name)
    if p.builtin:
        raise ValueError("built-in personas can be edited but not deleted")
    (directory / f"{name}.yaml").unlink(missing_ok=True)
