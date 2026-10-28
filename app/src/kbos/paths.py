"""Every on-disk location KBOS uses, in one place. Moving a folder = changing one line here.

ROOT is the project folder: found by walking up from this file to the one holding `pyproject.toml`
(or `KBOS_ROOT` when the package is pip-installed, e.g. in Docker). Your private product — `data/`, `.env`, the
`KB OS/` wiki vault — always lives directly in ROOT, whatever happens to the code folders.
"""

from __future__ import annotations

import os
from pathlib import Path


def _find_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "pyproject.toml").exists():
            return parent
    return Path.cwd()


ROOT = Path(os.environ.get("KBOS_ROOT") or _find_root())

# ---- factory: stable rules every run reads -------------------------------------------------------------------
CONFIG_DIR = ROOT / "factory" / "config"
AGENTS_DIR = CONFIG_DIR / "agents"
POLICIES_DIR = CONFIG_DIR / "policies"
WIKI_SCHEMA = CONFIG_DIR / "wiki" / "SCHEMA.md"
SETTINGS_EXAMPLE = CONFIG_DIR / "settings.example.toml"
CONTRACTS_DIR = ROOT / "factory" / "contracts"
WORKFLOWS_DIR = ROOT / "factory" / "workflows"
RUBRICS_DIR = ROOT / "factory" / "rubrics"

# ---- app ------------------------------------------------------------------------------------------------------
WEB_DIR = ROOT / "app" / "web"
WEB_DIST = WEB_DIR / "dist"
PLUGINS_DIR = ROOT / "app" / "plugins"

# ---- quality --------------------------------------------------------------------------------------------------
EVAL_CASES_DIR = ROOT / "quality" / "evals" / "cases"

# ---- private product (never moves, gitignored) -----------------------------------------------------------------
ENV_FILE = ROOT / ".env"
ENV_EXAMPLE = ROOT / ".env.example"
LEGACY_CONFIG_DIRS = (ROOT / "config", ROOT / "factory" / "config")   # where a settings.toml may still sit


def settings_file() -> Path:
    """Your settings.toml: the current location, or an older one if that's where it still is (never breaks startup)."""
    current = CONFIG_DIR / "settings.toml"
    if current.exists():
        return current
    for d in LEGACY_CONFIG_DIRS:
        if (d / "settings.toml").exists():
            return d / "settings.toml"
    return current
