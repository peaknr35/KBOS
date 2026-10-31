"""Load a suite (or a KBOS project as a client-audit corpus) into plain documents, and fingerprint it."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml

from . import LabError

TEXT_SUFFIXES = {".md", ".txt"}
MAX_FILE_BYTES = 500_000
MAX_TOTAL_BYTES = 4_000_000
MAX_FILES = 300


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def suite_dirs(data_dir: str | Path) -> list[Path]:
    from ..paths import CONTEXTLAB_SUITES_DIR
    return [CONTEXTLAB_SUITES_DIR, Path(data_dir) / "contextlab" / "suites"]


def find_suite(name: str, data_dir: str | Path) -> Path:
    p = Path(name)
    if p.is_dir() and (p / "tasks.yaml").exists():
        return p
    for base in suite_dirs(data_dir):
        if (base / name / "tasks.yaml").exists():
            return base / name
    raise LabError(f"no suite {name!r}: `kbos contextlab suites` lists them")


def list_suites(data_dir: str | Path) -> list[dict]:
    out = []
    for base in suite_dirs(data_dir):
        if not base.is_dir():
            continue
        for d in sorted(base.iterdir()):
            if (d / "tasks.yaml").exists():
                s = yaml.safe_load((d / "tasks.yaml").read_text(encoding="utf-8")) or {}
                out.append({"name": d.name, "title": s.get("title", d.name), "description": s.get("description", ""),
                            "tasks": len(s.get("tasks") or []), "contracts": (d / "contracts").is_dir(),
                            "source": "kbos" if base == suite_dirs(data_dir)[0] else "yours"})
    return out


def read_folder(folder: Path) -> list[dict]:
    """Every .md/.txt under `folder` as {id, text}: no hidden files, no symlinks, nothing outside the folder."""
    root = folder.resolve()
    if not root.is_dir():
        return []
    docs, total = [], 0
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        rel = path.relative_to(root)
        if any(part.startswith(".") for part in rel.parts) or path.name.lower() == "context.md":
            continue                       # a suite's folder maps (CONTEXT.md) describe it; they are never corpus
        if path.is_symlink() or not path.resolve().is_relative_to(root):
            raise LabError(f"{rel}: links out of the suite aren't allowed")
        raw = path.read_bytes()
        total += len(raw)
        if len(raw) > MAX_FILE_BYTES or total > MAX_TOTAL_BYTES:
            raise LabError(f"{rel}: the suite is bigger than the lab's limit ({MAX_TOTAL_BYTES // 1_000_000} MB)")
        docs.append({"id": rel.as_posix(), "text": raw.decode("utf-8")})
    if len(docs) > MAX_FILES:
        raise LabError(f"more than {MAX_FILES} documents: pick a smaller corpus")
    return docs


def load_suite(path: Path) -> dict:
    spec = yaml.safe_load((path / "tasks.yaml").read_text(encoding="utf-8")) or {}
    docs = read_folder(path / "documents")
    if not docs:
        raise LabError(f"{path.name}: documents/ has no .md or .txt files")
    tasks = spec.get("tasks") or []
    if not tasks:
        raise LabError(f"{path.name}: tasks.yaml has no tasks")
    ids = {d["id"] for d in docs}
    for t in tasks:
        missing = [s for s in t.get("selected", []) if s not in ids]
        if missing:
            raise LabError(f"task {t.get('id')}: selected {missing} aren't in documents/")
    suite = {"name": path.name, "title": spec.get("title", path.name), "description": spec.get("description", ""),
             "documents": docs, "contracts": read_folder(path / "contracts"), "distractors": read_folder(path / "distractors"),
             "tasks": tasks, "strategies": spec.get("strategies") or [], "perturbations": spec.get("perturbations") or ["none"],
             "authority": spec.get("authority", "")}
    suite["sha256"] = digest({k: suite[k] for k in ("documents", "contracts", "distractors", "tasks")})
    return suite


def project_corpus(conn, project: str, limit: int = MAX_FILES) -> list[dict]:
    """A client audit's corpus: the documents of one KBOS project (read only, copied into the lab's own sandbox)."""
    from ..vocab.tagger import _doc
    rows = conn.execute("SELECT id FROM documents WHERE project=? ORDER BY title LIMIT ?", (project, limit)).fetchall()
    docs = []
    for r in rows:
        d = _doc(conn, r[0])
        if d and d["text"].strip():
            docs.append({"id": d["title"], "text": d["text"]})
    if not docs:
        raise LabError(f"no documents in project {project!r}")
    return docs


def load_tasks_file(path: Path, corpus: list[dict]) -> list[dict]:
    spec = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    tasks = spec.get("tasks") if isinstance(spec, dict) else spec
    if not tasks:
        raise LabError(f"{path}: no tasks")
    ids = {d["id"] for d in corpus}
    for t in tasks:
        missing = [s for s in t.get("selected", []) if s not in ids]
        if missing:
            raise LabError(f"task {t.get('id')}: selected {missing} aren't in the project")
    return tasks
