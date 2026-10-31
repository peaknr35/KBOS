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
VOCAB_DIR = CONFIG_DIR / "vocabulary"                # term types + named relations (the glossaries live in the database)
VAULT_TEMPLATES = ROOT / "factory" / "templates" / "vault"   # the vault's router + folder CONTEXT wording (wiki/layout.py)
SETTINGS_EXAMPLE = CONFIG_DIR / "settings.example.toml"
CONTRACTS_DIR = ROOT / "factory" / "contracts"
WORKFLOWS_DIR = ROOT / "factory" / "workflows"
RUBRICS_DIR = ROOT / "factory" / "rubrics"
SPEC_TEMPLATES_DIR = ROOT / "factory" / "templates" / "spec"   # M42: the default constitution `kbos spec` starts from
NEXT_YES_TEMPLATE = ROOT / "factory" / "templates" / "next-yes"   # M55: the proof folder every install gets (data/next-yes/)
DATA_CONTEXT_TEMPLATE = ROOT / "factory" / "templates" / "data-CONTEXT.md"   # what data/ holds, written once by install
SPECIALISTS_DIR = CONFIG_DIR / "specialists"        # specialists that ship with KBOS (imported ones: data/specialists/)
COUNCIL_SEATS_DIR = CONFIG_DIR / "council" / "seats"  # council role seats (private named lenses: data/council/lenses/)
TEAMS_DIR = CONFIG_DIR / "teams"                      # team templates that ship with KBOS (yours: data/teams/)
VERSION_FILE = ROOT / "VERSION"                       # the installed KBOS version (kbos update compares it)
CHANGELOG = ROOT / "CHANGELOG.md"                     # what changed, newest first (What's new reads it)

# ---- app ------------------------------------------------------------------------------------------------------
WEB_DIR = ROOT / "app" / "web"
WEB_DIST = WEB_DIR / "dist"
PLUGINS_DIR = ROOT / "app" / "plugins"

# ---- quality --------------------------------------------------------------------------------------------------
EVAL_CASES_DIR = ROOT / "quality" / "evals" / "cases"
CONTEXTLAB_SUITES_DIR = ROOT / "quality" / "evals" / "contextlab"   # Context Lab suites that ship with KBOS (yours: data/contextlab/suites/)

# ---- private product (never moves, gitignored) -----------------------------------------------------------------
ENV_FILE = ROOT / ".env"
ENV_EXAMPLE = ROOT / ".env.example"
LEGACY_CONFIG_DIRS = (ROOT / "config", ROOT / "factory" / "config")   # where a settings.toml may still sit

# ---- outside KBOS (read, never written) -------------------------------------------------------------------------
CLAUDE_HOME = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")   # Claude Code: projects/**/*.jsonl, settings.json


def settings_file() -> Path:
    """Your settings.toml: the current location, or an older one if that's where it still is (never breaks startup)."""
    current = CONFIG_DIR / "settings.toml"
    if current.exists():
        return current
    for d in LEGACY_CONFIG_DIRS:
        if (d / "settings.toml").exists():
            return d / "settings.toml"
    return current
