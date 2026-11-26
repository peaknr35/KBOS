#!/usr/bin/env python3
"""
icm.py — shared library for Interpretable Context Methodology workspaces.

Used by the RRS orchestrator, the auditor, the workspace builder and the
deployment server so they all read a workspace the same way.

Model (Van Clief & McDermott, ICM, 2026):
  Layer 0  CLAUDE.md / AGENTS.md / SKILL.md   identity + where things are   (~800 tokens)
  Layer 1  CONTEXT.md at the root            task routing                  (~300 tokens)
  Layer 2  stages/NN_name/CONTEXT.md         the stage contract            (200-500 tokens)
  Layer 3  references/, _config/, shared/    the factory (stable)
  Layer 4  output/ (and declared work dirs)  the product (per run)

A contract is plain markdown that both humans and code read. The code never
keeps its own copy of what a stage reads or writes: it parses these tables.

    ## Inputs
    | Layer | Path | Sections | Why |
    |---|---|---|---|
    | 4 | ../01_fetch/output/fetch-manifest.md | all | what was fetched |
    | 3 | references/rules.md (optional) | Rules | constraints |

    ## Process        numbered steps
    ## Outputs
    | Path | What |
    |---|---|
    | output/scan-report.md | verdict + findings |

    ## Verify          (optional) cross-stage checks, one per bullet
    ## Human check     when a person must look, and what they decide

Paths are relative to the stage folder. `{name}` placeholders are filled
from the run's variables. "(optional)" after a path means it may be absent.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

ROUTER_NAMES = ("CLAUDE.md", "AGENTS.md", "SKILL.md")
STAGE_RE = re.compile(r"^(\d{1,3})[_\-. ]?(.*)$")
SECTION_ALIASES = {
    "inputs": ("inputs", "input", "reads"),
    "process": ("process", "steps", "procedure", "how"),
    "outputs": ("outputs", "output", "writes", "deliverables"),
    "human": ("human check", "human review", "review gate", "human gate", "checkpoint", "approval"),
    "verify": ("verify", "verification", "checks"),
}
# Budgets from the paper's Figure 1 (tokens). ~4 characters per token is a rough, stable estimate.
BUDGETS = {"L0": 800, "L1": 300, "L2": 500}
SECRET_NAMES = re.compile(r"(?:^|[/\\])(?:\.env(?:\.(?!example|sample|template)[\w.-]+)?|.*\.pem|.*\.key|id_rsa\w*|credentials(?:\.json)?|secrets?\.\w+)$", re.I)


def tokens(text: str) -> int:
    return max(1, round(len(text) / 4))


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def sha256_path(p: Path) -> str | None:
    """Hash a file, or a directory as (relpath, filehash) pairs. None if missing."""
    if p.is_file():
        return sha256_file(p)
    if p.is_dir():
        h = hashlib.sha256()
        for q in sorted(p.rglob("*")):
            if q.is_file() and not q.is_symlink():
                h.update(q.relative_to(p).as_posix().encode() + b"\0" + sha256_file(q).encode())
        return h.hexdigest()
    return None


def tree_fingerprint(root: Path) -> dict[str, str]:
    """relpath -> sha256 for every regular file (used to prove an audit wrote nothing)."""
    out = {}
    for dp, dns, fns in os.walk(root, followlinks=False):
        for f in fns:
            p = Path(dp) / f
            if not p.is_symlink():
                try:
                    out[p.relative_to(root).as_posix()] = sha256_file(p)
                except OSError:
                    pass
    return out


# ---------------------------------------------------------------- contracts

@dataclass
class InputRow:
    layer: str
    path: str
    sections: str = "all"
    why: str = ""
    optional: bool = False


@dataclass
class OutputRow:
    path: str
    what: str = ""
    optional: bool = False


@dataclass
class Contract:
    stage_dir: str
    title: str = ""
    job: str = ""
    inputs: list[InputRow] = field(default_factory=list)
    process: list[str] = field(default_factory=list)
    outputs: list[OutputRow] = field(default_factory=list)
    verify: list[str] = field(default_factory=list)
    human: list[str] = field(default_factory=list)
    sections: dict[str, str] = field(default_factory=dict)   # canonical name -> raw body
    raw: str = ""

    @property
    def has(self) -> dict[str, bool]:
        return {k: bool(self.sections.get(k, "").strip()) for k in ("inputs", "process", "outputs", "human", "verify")}


def _split_sections(md: str) -> tuple[str, dict[str, str]]:
    title = ""
    m = re.search(r"^#\s+(.+)$", md, re.M)
    if m:
        title = m.group(1).strip()
    secs: dict[str, str] = {}
    parts = re.split(r"^##\s+(.+?)\s*$", md, flags=re.M)
    for i in range(1, len(parts), 2):
        head = parts[i].strip().lower()
        body = parts[i + 1] if i + 1 < len(parts) else ""
        for canon, aliases in SECTION_ALIASES.items():
            if any(head == a or head.startswith(a + " ") or head.startswith(a + ":") or head.startswith(a + "(") for a in aliases):
                secs.setdefault(canon, body)
                break
        else:
            secs.setdefault(head, body)
    return title, secs


def _table(body: str) -> list[list[str]]:
    rows = []
    for line in body.splitlines():
        s = line.strip()
        if not (s.startswith("|") and s.endswith("|")):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        rows.append(cells)
    return rows[1:] if rows else []      # drop header


def _clean_path(cell: str) -> tuple[str, bool]:
    optional = "(optional)" in cell.lower()
    c = re.sub(r"\(optional\)", "", cell, flags=re.I).strip().strip("`").strip()
    return c, optional


def parse_contract(text: str, stage_dir: str = "") -> Contract:
    title, secs = _split_sections(text)
    c = Contract(stage_dir=stage_dir, title=title, sections=secs, raw=text)
    head = text.split("\n## ", 1)[0]
    job = [l.strip() for l in head.splitlines()[1:] if l.strip() and not l.startswith("#")]
    c.job = " ".join(job)[:300]
    for r in _table(secs.get("inputs", "")):
        if len(r) >= 2:
            p, opt = _clean_path(r[1])
            c.inputs.append(InputRow(layer=r[0].strip("` "), path=p, sections=(r[2] if len(r) > 2 else "all") or "all",
                                     why=r[3] if len(r) > 3 else "", optional=opt))
    if not c.inputs:                      # bullet style: "- Layer 4 (working): ../01/output/"
        for m in re.finditer(r"^\s*[-*]\s*Layer\s*(\d)[^:]*:\s*`?([^`\n]+?)`?\s*(?:\s[—–-]\s.*)?$", secs.get("inputs", ""), re.M):
            p, opt = _clean_path(m.group(2))
            c.inputs.append(InputRow(layer=m.group(1), path=p, optional=opt))
    for r in _table(secs.get("outputs", "")):
        if r:
            p, opt = _clean_path(r[0])
            c.outputs.append(OutputRow(path=p, what=r[1] if len(r) > 1 else "", optional=opt))
    if not c.outputs:
        for m in re.finditer(r"^\s*[-*]\s*`?([\w./{}<>-]+)`?", secs.get("outputs", ""), re.M):
            p, opt = _clean_path(m.group(1))
            c.outputs.append(OutputRow(path=p, optional=opt))
    c.process = [re.sub(r"^\s*(?:\d+[.)]|[-*])\s*", "", l).strip() for l in secs.get("process", "").splitlines()
                 if re.match(r"^\s*(?:\d+[.)]|[-*])\s+", l)]
    c.verify = [re.sub(r"^\s*[-*]\s*", "", l).strip() for l in secs.get("verify", "").splitlines() if re.match(r"^\s*[-*]\s+", l)]
    c.human = [l.strip(" -*") for l in secs.get("human", "").splitlines() if l.strip()]
    return c


def fill(path: str, variables: dict[str, str]) -> str:
    return re.sub(r"\{(\w+)\}", lambda m: variables.get(m.group(1), m.group(0)), path)


def resolve(stage_path: Path, rel: str, variables: dict[str, str] | None = None) -> Path:
    p = fill(rel, variables or {})
    p = os.path.expanduser(p)
    return Path(p) if os.path.isabs(p) else (stage_path / p)


# ---------------------------------------------------------------- workspace

@dataclass
class Stage:
    number: int
    name: str
    path: Path
    contract: Contract | None


def find_router(root: Path) -> Path | None:
    for n in ROUTER_NAMES:
        if (root / n).is_file():
            return root / n
    return None


def find_stages(root: Path) -> list[Stage]:
    base = root / "stages" if (root / "stages").is_dir() else root
    out = []
    for d in sorted(base.iterdir()) if base.is_dir() else []:
        if not d.is_dir() or d.name.startswith("."):
            continue
        m = STAGE_RE.match(d.name)
        if not m or not m.group(1):
            continue
        cpath = d / "CONTEXT.md"
        contract = parse_contract(cpath.read_text(encoding="utf-8", errors="replace"), str(d)) if cpath.is_file() else None
        out.append(Stage(number=int(m.group(1)), name=d.name, path=d, contract=contract))
    return sorted(out, key=lambda s: (s.number, s.name))


def check_inputs(stage: Stage, variables: dict[str, str]) -> list[str]:
    """Missing required inputs for a stage (empty list = ready)."""
    missing = []
    for i in (stage.contract.inputs if stage.contract else []):
        p = resolve(stage.path, i.path, variables)
        if not i.optional and not p.exists():
            missing.append(i.path)
    return missing


def check_outputs(stage: Stage, variables: dict[str, str]) -> list[str]:
    missing = []
    for o in (stage.contract.outputs if stage.contract else []):
        p = resolve(stage.path, o.path, variables)
        if not o.optional and not (p.exists() and (p.is_dir() or p.stat().st_size > 0)):
            missing.append(o.path)
    return missing


def input_hashes(stage: Stage, variables: dict[str, str]) -> dict[str, str | None]:
    return {i.path: sha256_path(resolve(stage.path, i.path, variables)) for i in (stage.contract.inputs if stage.contract else [])}


def write_provenance(stage: Stage, variables: dict[str, str], extra: dict | None = None) -> dict:
    """Paper §6.2 'output provenance': which contract + which inputs produced this output."""
    out_dir = stage.path / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    rec = {
        "stage": stage.name,
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "contract_sha256": sha256_file(stage.path / "CONTEXT.md") if (stage.path / "CONTEXT.md").exists() else None,
        "inputs": input_hashes(stage, variables),
        "outputs": {o.path: sha256_path(resolve(stage.path, o.path, variables)) for o in (stage.contract.outputs if stage.contract else [])},
        **(extra or {}),
    }
    (out_dir / "_provenance.json").write_text(json.dumps(rec, indent=2), encoding="utf-8")
    return rec


def stale_stages(stages: list[Stage], variables: dict[str, str]) -> list[dict]:
    """Paper §6.1 'incremental compilation': a stage is stale when an input changed after it completed."""
    out = []
    for s in stages:
        pv = s.path / "output" / "_provenance.json"
        if not pv.exists() or not s.contract:
            continue
        rec = json.loads(pv.read_text(encoding="utf-8"))
        now = input_hashes(s, variables)
        changed = [k for k, v in rec.get("inputs", {}).items() if k in now and now[k] != v]
        if rec.get("contract_sha256") and (s.path / "CONTEXT.md").exists() and sha256_file(s.path / "CONTEXT.md") != rec["contract_sha256"]:
            changed.append("CONTEXT.md (the contract itself)")
        if changed:
            out.append({"stage": s.name, "changed": changed})
    return out


def stage_context(root: Path, stage: Stage, variables: dict[str, str], max_chars: int = 60_000) -> tuple[str, list[str]]:
    """Assemble exactly what ICM says a stage may see: Layer 0 + Layer 1 + this contract + its declared inputs.
    Nothing else in the workspace is included. Returns (context, files_included)."""
    parts, files = [], []
    root = Path(os.path.normpath(root))

    def add(label: str, p: Path):
        p = Path(os.path.normpath(p))
        nonlocal parts
        if p.is_file() and not SECRET_NAMES.search(str(p)):
            t = p.read_text(encoding="utf-8", errors="replace")
            parts.append(f"===== {label}: {p.relative_to(root).as_posix() if root in p.parents or p == root else p.name} =====\n{t}")
            files.append(p.relative_to(root).as_posix() if root in p.parents else p.name)
    r = find_router(root)
    if r:
        add("Layer 0", r)
    if (root / "CONTEXT.md").is_file():
        add("Layer 1", root / "CONTEXT.md")
    add("Layer 2 (contract)", stage.path / "CONTEXT.md")
    for i in (stage.contract.inputs if stage.contract else []):
        p = Path(os.path.normpath(resolve(stage.path, i.path, variables)))
        if root not in p.parents:          # a contract may not pull files from outside its workspace
            continue
        if p.is_file():
            add(f"Layer {i.layer} input", p)
        elif p.is_dir():
            for q in sorted(p.rglob("*"))[:40]:
                if q.is_file() and q.suffix.lower() in (".md", ".txt", ".json", ".csv", ".yaml", ".yml") and not q.name.startswith("_"):
                    add(f"Layer {i.layer} input", q)
    ctx = "\n\n".join(parts)
    return ctx[:max_chars], files


def to_json(obj) -> str:
    def default(o):
        if isinstance(o, Path):
            return str(o)
        if hasattr(o, "__dataclass_fields__"):
            return asdict(o)
        raise TypeError(type(o))
    return json.dumps(obj, indent=2, default=default)
