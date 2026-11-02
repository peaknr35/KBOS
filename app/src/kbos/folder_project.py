"""The project a file or folder belongs to (moved out of knowledge/ in M66 so the session-start brief can use it
without importing the whole knowledge base). `kbos.knowledge.project_for` still works."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

# Folders that HOLD projects rather than being one: a file's project is the first folder below the deepest container.
CONTAINER_NAMES = {"my files", "my stuff", "projects", "repos", "code", "dev", "workspace", "workspaces", "source"}
HOME_CONTAINERS = ("", "Desktop", "Documents", "Downloads", "OneDrive", "Projects", "source/repos")


@lru_cache(maxsize=64)
def _containers(extra: tuple[str, ...]) -> frozenset[str]:
    """Container folders as lowercase part-tuples (computed once, not per file — imports call project_for a lot)."""
    home = Path.home()
    paths = [home / c if c else home for c in HOME_CONTAINERS] + [Path(c) for c in extra]
    return frozenset(tuple(x.lower() for x in p.parts) for p in paths)


def project_for(path: Path, extra_containers: tuple[str, ...] = ()) -> str:
    """The project a file belongs to: the first folder below the deepest container (a drive root, your home folder,
    Desktop/Documents/Downloads/OneDrive, or a folder named like "My files"). Loose files get the container's name."""
    p = Path(path)
    containers = _containers(tuple(extra_containers))
    parts = p.parts
    low = tuple(x.lower() for x in parts)
    deepest = 0  # index in parts of the deepest container (0 = drive root)
    for i in range(1, len(parts) - 1):
        if low[: i + 1] in containers:
            deepest = i
    # a folder NAMED like a container ("My files", "Projects", "source"…) only counts right below a real container —
    # deeper inside a project, `src/` or `source/` is part of that project
    if deepest + 2 < len(parts) and parts[deepest + 1].lower() in CONTAINER_NAMES:
        deepest += 1
    if deepest + 1 < len(parts) - 1:
        return parts[deepest + 1]
    base = parts[deepest].rstrip("\\/:") if deepest else parts[0].rstrip("\\/:") + " drive"
    return f"{base} (loose files)"
