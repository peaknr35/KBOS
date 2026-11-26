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
# What ships with KBOS (factory rules, the built dashboard, eval cases, VERSION) comes from the repo when there is one,
# else from the copy a pip-installed KBOS carries (kbos/_bundle, made by ops/scripts/build_release.py, M64). Your own
# files (settings.toml, .env, data/) always live in ROOT, never inside the installed package.
BUNDLE = Path(__file__).resolve().parent / "_bundle"
SHIPPED = ROOT if (ROOT / "factory").is_dir() or not BUNDLE.is_dir() else BUNDLE

# ---- factory: stable rules every run reads -------------------------------------------------------------------
CONFIG_DIR = SHIPPED / "factory" / "config"
AGENTS_DIR = CONFIG_DIR / "agents"
POLICIES_DIR = CONFIG_DIR / "policies"
WIKI_SCHEMA = CONFIG_DIR / "wiki" / "SCHEMA.md"
VOCAB_DIR = CONFIG_DIR / "vocabulary"                # term types + named relations (the glossaries live in the database)
VAULT_TEMPLATES = SHIPPED / "factory" / "templates" / "vault"   # the vault's router + folder CONTEXT wording (wiki/layout.py)
SETTINGS_EXAMPLE = CONFIG_DIR / "settings.example.toml"
CONTRACTS_DIR = SHIPPED / "factory" / "contracts"
WORKFLOWS_DIR = SHIPPED / "factory" / "workflows"
RUBRICS_DIR = SHIPPED / "factory" / "rubrics"
SPEC_TEMPLATES_DIR = SHIPPED / "factory" / "templates" / "spec"   # M42: the default constitution `kbos spec` starts from
TROUBLESHOOT_TEMPLATES = SHIPPED / "factory" / "templates" / "troubleshooting"   # M58: playbook template + a made-up demo
NEXT_YES_TEMPLATE = SHIPPED / "factory" / "templates" / "next-yes"   # M55: the proof folder every install gets (data/next-yes/)
DATA_CONTEXT_TEMPLATE = SHIPPED / "factory" / "templates" / "data-CONTEXT.md"   # what data/ holds, written once by install
SPECIALISTS_DIR = CONFIG_DIR / "specialists"        # specialists that ship with KBOS (imported ones: data/specialists/)
COUNCIL_SEATS_DIR = CONFIG_DIR / "council" / "seats"  # council role seats (private named lenses: data/council/lenses/)
TEAMS_DIR = CONFIG_DIR / "teams"                      # team templates that ship with KBOS (yours: data/teams/)
VERSION_FILE = SHIPPED / "VERSION"                       # the installed KBOS version (kbos update compares it)
CHANGELOG = SHIPPED / "changelog" / "CHANGELOG.md"       # what changed, newest first (What's new reads it); built from changelog/
if not CHANGELOG.is_file() and (SHIPPED / "CHANGELOG.md").is_file():   # a copy from before the changelog/ folder
    CHANGELOG = SHIPPED / "CHANGELOG.md"

# ---- app ------------------------------------------------------------------------------------------------------
WEB_DIR = SHIPPED / "app" / "web"
WEB_DIST = WEB_DIR / "dist"
PLUGINS_DIR = SHIPPED / "app" / "plugins"
# The built Claude Code plugin: machine-specific, so it lives in your user folder (Claude Code only adds a marketplace from
# a local drive it can check; an exFAT or network KBOS drive is refused). KBOS_PLUGIN_DIR overrides it.
CLAUDE_PLUGIN_DIST = Path(os.environ.get("KBOS_PLUGIN_DIR") or Path.home() / ".kbos" / "claude-plugin")
KB_SKILLS_DIR = SHIPPED / ".claude" / "skills"           # the /kb-* skills the plugin ships
KITS_DIR = SHIPPED / "factory" / "kits"                  # ICM tools that ship with KBOS (icm-architect, kits, ...)

# ---- quality --------------------------------------------------------------------------------------------------
EVAL_CASES_DIR = SHIPPED / "quality" / "evals" / "cases"
CONTEXTLAB_SUITES_DIR = SHIPPED / "quality" / "evals" / "contextlab"   # Context Lab suites that ship with KBOS (yours: data/contextlab/suites/)

# ---- private product (never moves, gitignored) -----------------------------------------------------------------
ENV_FILE = ROOT / ".env"
ENV_EXAMPLE = SHIPPED / ".env.example"
LEGACY_CONFIG_DIRS = (ROOT / "config", ROOT / "factory" / "config")   # where a settings.toml may still sit
# Your settings.toml: in the repo next to the example, or in the folder you run a pip-installed KBOS from.
USER_CONFIG_DIR = ROOT / "factory" / "config" if SHIPPED == ROOT else ROOT

# ---- outside KBOS (read, never written) -------------------------------------------------------------------------
CLAUDE_HOME = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")   # Claude Code: projects/**/*.jsonl, settings.json


def settings_file() -> Path:
    """Your settings.toml: the current location, or an older one if that's where it still is (never breaks startup)."""
    current = USER_CONFIG_DIR / "settings.toml"
    if current.exists():
        return current
    for d in LEGACY_CONFIG_DIRS:
        if (d / "settings.toml").exists():
            return d / "settings.toml"
    return current
