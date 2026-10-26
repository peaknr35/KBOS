"""Which files go into a project graph, and what kind each one is. Same skip rules as importing into KBOS
(knowledge.SKIP_DIRS, secret-looking names, .env files), plus the project's own .gitignore, plus media files."""

from __future__ import annotations

import fnmatch
import os
from pathlib import Path

from ..knowledge import SECRET_NAME, SKIP_DIRS, SKIP_FILES

PYTHON = {".py", ".pyi"}
TREESITTER = {".js": "javascript", ".jsx": "javascript", ".mjs": "javascript", ".cjs": "javascript",
              ".ts": "typescript", ".tsx": "tsx", ".go": "go", ".rs": "rust", ".java": "java", ".cs": "csharp",
              ".rb": "ruby", ".php": "php", ".c": "c", ".h": "c", ".cpp": "cpp", ".cc": "cpp", ".hpp": "cpp",
              ".kt": "kotlin", ".swift": "swift", ".scala": "scala", ".lua": "lua"}
SQL = {".sql"}
SHELL = {".sh": "bash", ".bash": "bash", ".zsh": "bash", ".ps1": "powershell", ".psm1": "powershell",
         ".bat": "batch", ".cmd": "batch"}
DOCS = {".md", ".markdown", ".rst", ".txt", ".pdf", ".docx"}
WEB = {".html", ".htm"}
NOTEBOOK = {".ipynb"}
CONFIG = {".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".css", ".scss"}
IMAGE = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".bmp", ".ico"}
MEDIA = {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".mp4", ".mov", ".webm", ".mkv", ".avi"}
MAX_PARSE_BYTES = 600_000           # bigger text files stay in the graph as a file node, unparsed
OUT_DIR = "graphify-out"


def kind_of(path: Path) -> str | None:
    """'python' | 'code' | 'sql' | 'shell' | 'doc' | 'web' | 'notebook' | 'config' | 'image' | 'media' | None (left out)."""
    ext = path.suffix.lower()
    for name, exts in (("python", PYTHON), ("code", TREESITTER), ("sql", SQL), ("shell", SHELL), ("doc", DOCS),
                       ("web", WEB), ("notebook", NOTEBOOK), ("config", CONFIG), ("image", IMAGE), ("media", MEDIA)):
        if ext in exts:
            return name
    return None


def lang_of(path: Path) -> str:
    ext = path.suffix.lower()
    return ("python" if ext in PYTHON else TREESITTER.get(ext) or SHELL.get(ext) or
            ("sql" if ext in SQL else ext.lstrip(".")))


def _gitignore(root: Path) -> list[str]:
    try:
        lines = (root / ".gitignore").read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    return [ln.strip().strip("/") for ln in lines if ln.strip() and not ln.startswith(("#", "!"))]


def _ignored(rel: str, name: str, patterns: list[str]) -> bool:
    for pat in patterns:
        if "/" in pat:
            if fnmatch.fnmatch(rel, pat) or rel.startswith(pat.rstrip("*") + "/"):
                return True
        elif fnmatch.fnmatch(name, pat):
            return True
    return False


def walk(root: Path, exclude: set[str] | None = None, private: set[str] | None = None) -> list[tuple[str, Path, str]]:
    """(relative path with /, absolute path, kind) for every file worth a node. private: absolute folders never
    entered (KBOS's own data and wiki folders when the scan covers them)."""
    root = Path(root).resolve()
    patterns = _gitignore(root)
    skip = {d.lower() for d in (exclude or set())} | SKIP_DIRS | {OUT_DIR}
    private = {p.lower() for p in (private or set())}
    out = []
    for dirpath, dirs, names in os.walk(root, onerror=lambda e: None):
        here = Path(dirpath)
        rel_dir = here.relative_to(root).as_posix()
        rel_dir = "" if rel_dir == "." else rel_dir
        keep = []
        for d in sorted(dirs):
            rel = f"{rel_dir}/{d}" if rel_dir else d
            if (d.lower() in skip or d.endswith(".egg-info") or d.startswith(".") or _ignored(rel, d, patterns)
                    or str((here / d).resolve()).lower() in private):
                continue
            keep.append(d)
        dirs[:] = keep
        for n in sorted(names):
            low = n.lower()
            if low in SKIP_FILES or low.startswith(".env") or SECRET_NAME.search(low):
                continue
            rel = f"{rel_dir}/{n}" if rel_dir else n
            f = here / n
            k = kind_of(f)
            if k and not _ignored(rel, n, patterns):
                out.append((rel, f, k))
    return out
