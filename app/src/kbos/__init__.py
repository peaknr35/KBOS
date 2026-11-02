"""KBOS - Knowledgebase Operation System. Start reading at app/src/kbos/CONTEXT.md."""

from pathlib import Path as _Path


def _version() -> str:
    """The VERSION file at the project root (date-based, e.g. 2026.10.29); `kbos update` compares it."""
    for d in _Path(__file__).resolve().parents:
        if (d / "VERSION").is_file() and (d / "pyproject.toml").is_file():
            return (d / "VERSION").read_text(encoding="utf-8").strip()
    bundled = _Path(__file__).resolve().parent / "_bundle" / "VERSION"      # a pip-installed KBOS (M64)
    return bundled.read_text(encoding="utf-8").strip() if bundled.is_file() else "0.0.0"


__version__ = _version()
