"""`kbos install` — guided first-run setup. Safe to re-run: never overwrites existing settings or keys.

Steps: settings + .env → API keys (hidden input) → default model → folders to keep in sync → database →
the exact next commands (import, nightly sync, connect Claude/Cursor). `-y` does only the non-interactive parts.
"""

from __future__ import annotations

import getpass
import os
import re
import secrets
import shutil
import sys
from pathlib import Path

from ..config import load_settings, secret
from ..paths import ENV_EXAMPLE, ENV_FILE, ROOT, SETTINGS_EXAMPLE, settings_file
from ..storage import Database

PROVIDER_KEYS = [
    ("anthropic", "ANTHROPIC_API_KEY", "Claude (console.anthropic.com)"),
    ("openai", "OPENAI_API_KEY", "GPT (platform.openai.com)"),
    ("kimi", "MOONSHOT_API_KEY", "Kimi K2 (platform.moonshot.ai)"),
    ("gemini", "GEMINI_API_KEY", "Gemini (aistudio.google.com)"),
    ("grok", "XAI_API_KEY", "Grok (console.x.ai)"),
]


def _ask(prompt: str, default: str = "", interactive: bool = True) -> str:
    if not interactive:
        return default
    val = input(f"{prompt} [{default}]: ").strip()
    return val or default


def _set_env(env_path: Path, key: str, value: str) -> None:
    lines = env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []
    for i, line in enumerate(lines):
        if line.startswith(f"{key}="):
            if line.strip() != f"{key}=":  # already has a value — keep it
                return
            lines[i] = f"{key}={value}"
            break
    else:
        lines.append(f"{key}={value}")
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_install(interactive: bool = True) -> None:
    print("KBOS install\n")
    settings_path = settings_file()
    if not settings_path.exists():
        shutil.copy(SETTINGS_EXAMPLE, settings_path)
        print(f"  created {settings_path.relative_to(ROOT)}  <- models, mode, privacy live here")
    env_path = ENV_FILE
    if not env_path.exists():
        if ENV_EXAMPLE.exists():
            shutil.copy(ENV_EXAMPLE, env_path)
        else:                                     # a copy without the template must still install
            env_path.write_text("# API keys go here (see docs/setup.md). Never commit this file.\n", encoding="utf-8")
        print("  created .env  <- API keys live here (gitignored)")

    _set_env(env_path, "KBOS_API_TOKEN", secrets.token_urlsafe(24))

    folders: list[str] = []
    if interactive:
        print("\n1/3  API keys. Paste keys for the providers you use (Enter to skip). Input is hidden.")
        print("     No key at all? KBOS still works offline with the 'stub' model or local models via Ollama.")
        for _name, env, label in PROVIDER_KEYS:
            if secret(env):
                print(f"  {label}: already set")
                continue
            key = getpass.getpass(f"  {label} {env}: ").strip()
            if key:
                _set_env(env_path, env, key)
                os.environ[env] = key
        _pick_default(settings_path)
        print("\n2/3  Your knowledge: folders KBOS should import and keep in sync (notes, docs, projects).")
        vault = _ask("  Obsidian vault (optional)", "", interactive)
        if vault:
            text = settings_path.read_text(encoding="utf-8").replace('obsidian_vault = ""', f'obsidian_vault = "{Path(vault).as_posix()}"')
            settings_path.write_text(text, encoding="utf-8")
        raw = _ask("  Folders to keep in sync, separated by ; (optional)", "", interactive)
        folders = [f.strip().strip('"') for f in raw.split(";") if f.strip()]
        _add_sync_folders(settings_path, folders)

    settings = load_settings(settings_path)
    for sub in ("sources", "runs", "artifacts", "secrets"):
        (settings.data_dir / sub).mkdir(parents=True, exist_ok=True)
    Database(settings.db_path)
    print(f"\n  database ready at {settings.db_path}")
    _next_steps(bool(folders or settings.knowledge.sync))


def _pick_default(settings_path: Path) -> None:
    """If the default provider has no key but another one does, offer to switch (so the first question works)."""
    settings = load_settings(settings_path)
    current = settings.providers.get(settings.models.default)
    if current is None or not current.api_key_env or secret(current.api_key_env):
        return
    with_key = [n for n, _, _ in PROVIDER_KEYS if n in settings.providers and secret(settings.providers[n].api_key_env)]
    choice = _ask(f"  Default model provider ({settings.models.default} has no key)", with_key[0] if with_key else "stub")
    if choice in settings.providers:
        text = settings_path.read_text(encoding="utf-8")
        settings_path.write_text(re.sub(r'(?m)^default = "[^"]*"', f'default = "{choice}"', text, count=1), encoding="utf-8")
        print(f"  default model provider: {choice}")


def _add_sync_folders(settings_path: Path, folders: list[str]) -> None:
    existing = {s.path for s in load_settings(settings_path).knowledge.sync}
    blocks = []
    for f in folders:
        p = Path(f).expanduser()
        if not p.exists():
            print(f"  skipped (not found): {f}")
        elif p.as_posix() not in existing:
            blocks.append(f'\n[[knowledge.sync]]\npath = "{p.as_posix()}"\n')
    if blocks:
        with settings_path.open("a", encoding="utf-8") as fh:
            fh.write("".join(blocks))
        print(f"  added {len(blocks)} folder(s) to [[knowledge.sync]] in settings.toml")


def _next_steps(has_sync: bool) -> None:
    exe = Path(sys.prefix) / ("Scripts/kbos.exe" if os.name == "nt" else "bin/kbos")
    print("\n3/3  Next steps")
    if has_sync:
        print("  kbos sync --plan                 # preview what gets imported and what's skipped (writes nothing)")
        print("  kbos sync                        # import it (later runs: new/changed files only)")
    else:
        print("  kbos ingest <folder-or-pdf>      # import notes, PDFs, docs, code")
    print("  kbos up                          # dashboard + worker at http://127.0.0.1:8787 (or START.bat / ./start.sh)")
    print('  kbos ask "what did I decide about X?"')
    print("  kbos import-memory <folder>      # optional: seed memory from a Claude or Perplexity export")
    print("  kbos doctor                      # check everything, with fixes")
    print("\n  Connect your AI tools (docs/connect/):")
    print(f'    Claude Code:   claude mcp add kbos --scope user -- "{exe}" mcp')
    print(f'    Cursor, Windsurf, Claude Desktop, Codex: MCP server command "{exe}", argument "mcp"')
    print("    OpenAI-style apps: base URL http://127.0.0.1:8787/v1, API key = KBOS_API_TOKEN from .env")
    if has_sync and os.name == "nt":
        print("\n  Nightly sync (optional): run once in a terminal:")
        print(f'    schtasks /create /tn "KBOS nightly sync" /tr "\\"{ROOT / "SYNC.bat"}\\"" /sc daily /st 02:00')
    print("\n  Your API token for phones and other apps is KBOS_API_TOKEN in .env. Never share it.")
