"""`kbos install` — guided first-run setup. Safe to re-run: never overwrites existing settings or keys.

Steps: settings + .env → API keys (hidden input) → default model → folders to keep in sync → database →
the exact next commands (import, nightly sync, connect Claude/Cursor). `-y` does only the non-interactive parts.

"New" means setup was never completed (no `completed_at` in data/setup/answers.yaml), not "settings.toml is missing":
`kbos up` creates settings.toml, and that must not make a later `kbos install` skip the interview.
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


def kbos_command() -> str:
    """The full path of the `kbos` command in this Python environment (the launchers don't put it on PATH)."""
    return str(Path(sys.prefix) / ("Scripts/kbos.exe" if os.name == "nt" else "bin/kbos"))


def setup_completed(settings) -> bool:
    """True once the setup interview was finished (its record carries `completed_at`)."""
    from .. import onboard as O
    rec_path = settings.setup_dir / "answers.yaml"
    return bool(rec_path.exists() and O.load_record(rec_path).get("completed_at"))


def _in_use(settings) -> bool:
    """An install somebody already runs: it has a database, or an API key for one of its providers."""
    return settings.db_path.exists() or any(p.api_key_env and secret(p.api_key_env) for p in settings.providers.values())


def needs_first_setup() -> bool:
    """A brand-new copy: no settings yet, or setup never finished and no database yet. An install that already has a
    database is never pushed into setup by the launcher (`kbos install` is still there for it)."""
    path = settings_file()
    if not path.exists():
        return True
    try:
        settings = load_settings(path)
        return not settings.db_path.exists() and not setup_completed(settings)
    except Exception:  # noqa: BLE001 - broken settings are doctor's job to explain, not a reason to run setup
        return False


def run_install(interactive: bool = True, answers_file: str = "", interview: bool = False, step: str = "") -> None:
    print("KBOS install\n")
    settings_path = settings_file()
    created = not settings_path.exists()
    if created:
        shutil.copy(SETTINGS_EXAMPLE, settings_path)
        print(f"  created {settings_path.name}  <- models, mode, privacy live here")
    env_path = ENV_FILE
    if not env_path.exists():
        if ENV_EXAMPLE.exists():
            shutil.copy(ENV_EXAMPLE, env_path)
        else:                                     # a copy without the template must still install
            env_path.write_text("# API keys go here (see docs/setup.md). Never commit this file.\n", encoding="utf-8")
        print("  created .env  <- API keys live here (gitignored)")

    _set_env(env_path, "KBOS_API_TOKEN", secrets.token_urlsafe(24))

    folders: list[str] = []
    from .. import onboard as O
    before = load_settings(settings_path)
    rec_path = before.setup_dir / "answers.yaml"
    fresh = created or not setup_completed(before)      # setup never finished, whoever created settings.toml
    if fresh and not created and interactive and not (answers_file or interview or step) and _in_use(before):
        # KBOS was already in use before the setup questions existed: offer them, never push them (their defaults
        # would propose local-only models over the settings this person already has).
        print("\nThis KBOS is already set up (it has a database or an API key) but never answered the setup questions.")
        fresh = _ask("  Answer them now? They can change your model and privacy settings. (y/N)", "n").lower().startswith("y")
    interviewed = bool(answers_file or interview or step or (interactive and fresh))
    if interviewed:
        folders = _setup_interview(settings_path, env_path, rec_path, interactive, answers_file, interview, step)
    elif interactive:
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

    if not interactive:
        chose_cloud = interviewed and str(O.load_record(rec_path)["answers"].get("cloud", "")).strip().lower() in O.CLOUD
        if not chose_cloud:                              # answers that name a cloud model keep it; the key comes later
            _default_without_key(settings_path)
    _privacy_step(settings_path, interactive and fresh)
    settings = load_settings(settings_path)
    for sub in ("sources", "runs", "artifacts", "secrets"):
        (settings.data_dir / sub).mkdir(parents=True, exist_ok=True)
    from ..paths import DATA_CONTEXT_TEMPLATE
    data_map = settings.data_dir / "CONTEXT.md"         # every folder explains itself (check_icm); yours is never replaced
    if not data_map.exists() and DATA_CONTEXT_TEMPLATE.is_file():
        data_map.write_text(DATA_CONTEXT_TEMPLATE.read_text(encoding="utf-8"), encoding="utf-8")
    Database(settings.db_path)
    print(f"\n  database ready at {settings.db_path}")
    from ..pitch import seed
    if seed(settings.next_yes_dir):
        print(f"  created {settings.next_yes_dir}  <- your proof folder: claims you can back up, pitches (kbos pitch)")
    if folders and O.load_questions(settings.next_yes_dir):
        if interactive and _ask("\nImport that folder now and run your questions live? (Y/n)", "y").lower().startswith("y"):
            first_task(settings_path)
        else:
            print("\n  Next: `kbos sync`, then `kbos acceptance` runs your questions live and records the score.")
    _next_steps(bool(folders or settings.knowledge.sync))


def _setup_interview(settings_path: Path, env_path: Path, rec_path: Path, interactive: bool, answers_file: str,
                     interview: bool, step: str) -> list[str]:
    """The setup interview (onboard.py): ask, show every change, write only after a yes. Returns the folder to sync."""
    from .. import onboard as O
    settings = load_settings(settings_path)
    f = O.facts(settings.providers["ollama"].base_url if "ollama" in settings.providers else "http://localhost:11434")
    print(f"\nThis computer: {f['os']}, {f['ram_gb']} GB memory{', NVIDIA GPU' if f['nvidia'] else ''}, "
          + (f"Ollama running ({len(f['pulled'])} models)" if f["ollama"] else "Ollama not running (https://ollama.com)"))
    record = O.load_record(Path(answers_file)) if answers_file else O.load_record(rec_path)
    previous: dict = {}
    if interview and not answers_file:          # re-run: everything asked again, the old answers as defaults
        previous, record["answers"], record["skipped"] = dict(record["answers"]), {}, []
    if step:
        if step not in O.STEP_BY_ID:
            sys.exit(f"No step {step!r}. Steps: {', '.join(O.STEP_BY_ID)}")
        previous = dict(record["answers"])
        record["answers"].pop(step, None)
        record["skipped"] = [s for s in record["skipped"] if s != step]
    if interactive and not answers_file:
        print("\nA few questions so KBOS is set up for how you work. Enter keeps [the suggestion], "
              "'s' skips, 'b' goes back, Ctrl-C stops (your answers are kept; run `kbos install` to continue).")
        try:
            _ask_steps(record, rec_path, f, previous, only=step)
        except KeyboardInterrupt:
            O.save_record(rec_path, record)
            sys.exit(f"\nStopped. Your answers so far are in {rec_path}; `kbos install` continues from here.")
    answers = record["answers"]
    changes = O.plan_changes(answers, load_settings(settings_path), f)
    if f["ollama"] and not O.has_local_embedder(f) and not (load_settings(settings_path).models.embedding or "").strip():
        print(f"\n  Tip: memory search only matches keywords right now. For search by meaning (free, local), run\n"
              f"    ollama pull {O.LOCAL_EMBEDDING.split('/', 1)[1]}\n  then `kbos install` again.")
    print("\nThis will change your settings:" if changes else "\nYour settings already match your answers.")
    for c in changes:
        print(f"  {c.line()}")
    print("  Telegram, WhatsApp, Calendar and computer actions stay off. Your documents are read from that folder only.")
    if changes and interactive and not _ask("Write these settings? (Y/n)", "y").lower().startswith("y"):
        O.save_record(rec_path, record)
        sys.exit(f"Nothing written. Your answers are in {rec_path}.")
    O.apply(settings_path, changes)
    prov = str(answers.get("cloud", "")).strip().lower()
    if interactive and prov in O.CLOUD and not O._local(answers):
        env = next((e for n, e, _ in PROVIDER_KEYS if n == prov), "")
        if env and not secret(env):
            key = getpass.getpass(f"  {prov} API key ({env}, hidden; Enter to add it to .env later): ").strip()
            if key:
                _set_env(env_path, env, key)
                os.environ[env] = key
    settings = load_settings(settings_path)
    for p in O.seed_proof(settings.next_yes_dir, answers):
        print(f"  wrote {p}")
    O.complete(rec_path, record)
    print(f"  answers saved in {rec_path}")
    return [str(answers["folder"])] if answers.get("folder") else []


def _ask_steps(record: dict, rec_path: Path, facts: dict, previous: dict, only: str = "") -> None:
    from .. import onboard as O
    answers, skipped, history = record["answers"], set(record["skipped"]), []
    while (st := O.next_step(answers, skipped)) is not None:
        if only and st.id != only:
            skipped.add(st.id)                  # --step: just that one question
            continue
        default = previous.get(st.id) or st.default(answers, facts)
        if st.id == "local_model" and facts["pulled"]:
            print(f"  on this computer: {', '.join(m for m in facts['pulled'] if 'embed' not in m)[:200]}")
        print(f"\n{st.ask}" + (f"\n  ({st.hint})" if st.hint else ""))
        if st.many:
            if default:
                print("  current:\n    " + "\n    ".join(default if isinstance(default, list) else [str(default)]))
            lines: list[str] = []
            while (line := input("  > ").strip()) or not lines:
                if not line and default:
                    lines = list(default) if isinstance(default, list) else [str(default)]
                    break
                if line.lower() in ("s", "b"):
                    lines = [line.lower()]
                    break
                if line:
                    lines.append(line)
            val: object = lines
            cmd = lines[0] if lines and lines[0] in ("s", "b") else ""
        else:
            val = input(f"  [{default}]: ").strip() or default
            cmd = val if val in ("s", "b") else ""
        if cmd == "b":
            if history:
                last = history.pop()
                answers.pop(last, None)
                skipped.discard(last)
            continue
        if cmd == "s":
            skipped.add(st.id)
        else:
            why = st.check(str(val)) if not st.many else ""
            if why:
                print(f"  {why}")
                continue
            answers[st.id] = val
        history.append(st.id)
        record["skipped"] = sorted(skipped - ({only} if only else set()))
        O.save_record(rec_path, record)
    record["skipped"] = sorted(s for s in skipped if not only or s == only)


def first_task(settings_path: Path) -> None:
    """Import the folder and run the owner's own questions live: the first real result, recorded as proof."""
    import asyncio

    from .. import onboard as O
    from ..services import Services
    settings = load_settings(settings_path)
    record = O.load_record(settings.setup_dir / "answers.yaml")
    svc = Services(settings)
    for src in settings.knowledge.sync:
        try:
            s = svc.knowledge.ingest_path(src.path, collection=src.collection, exclude=settings.knowledge.sync_exclude)
            print(f"  imported {src.path}: {s['files']} files, {s['added']} new")
        except FileNotFoundError:
            print(f"  {src.path}: not found, skipped")
    qs = O.load_questions(settings.next_yes_dir)
    print(f"\nRunning your {len(qs)} questions live (the first one is slow while the model loads)…")
    results = asyncio.run(O.acceptance(svc, qs))
    for r in results:
        mark = "error" if r.error else "not found" if r.abstained else f"{r.sources} source(s)"
        if r.right is not None:
            mark += ", right" if r.right else ", NOT the answer you gave"
        print(f"  [{mark}] {r.q}")
    saved = O.save_acceptance(settings.next_yes_dir, results, record["answers"],
                              model=f"{settings.models.default}/{settings.providers[settings.models.default].model}")
    print(f"\n{O.summary_line(saved['score'])}.\nSaved as evidence {saved['id']} in your proof folder; "
          "`kbos acceptance` runs it again (do it at day 30).")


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


def _default_without_key(settings_path: Path) -> str:
    """No questions asked and no API key anywhere: a cloud default can't answer, so use Ollama when it runs here with
    a chat model, else the offline stub, and say which. Returns the provider chosen ("" = nothing changed).
    Anyone with a key, or whose default already needs none, is left exactly as they are."""
    from .. import onboard as O
    settings = load_settings(settings_path)
    current = settings.providers.get(settings.models.default)
    if current is None or not current.api_key_env or secret(current.api_key_env):
        return ""
    if any(p.api_key_env and secret(p.api_key_env) for p in settings.providers.values()):
        return ""
    choice, model = "stub", ""
    ollama = settings.providers.get("ollama")
    if ollama is not None:
        f = O.facts(ollama.base_url)
        chat = [m for m in f["pulled"] if m and "embed" not in m]
        if f["ollama"] and chat:
            wanted = [w for w in (ollama.model, f["suggested_model"]) if w]
            model = next((w for w in wanted if any(m == w or m.startswith(w + ":") for m in chat)), chat[0])
            choice = "ollama"
        elif f["ollama"]:
            print("  Ollama is running but has no chat model yet (`ollama pull llama3.2`, then `kbos install -y` again).")
    if choice not in settings.providers:
        return ""
    text = O.set_key(settings_path.read_text(encoding="utf-8"), "models", "default", choice)
    if model and model != ollama.model:
        text = O.set_key(text, "providers.ollama", "model", model)
    settings_path.write_text(text, encoding="utf-8")
    if choice == "ollama":
        print(f"  no API key found: default model set to local Ollama ({model}). Nothing leaves this computer.")
    else:
        print("  no API key found and no local Ollama model: default model set to the offline `stub`. It is a test\n"
              "  model: it proves everything is wired up, it does not write real answers. For real answers add a key\n"
              "  to .env or start Ollama, then set [models] default in settings.toml (or run `kbos install`).")
    return choice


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


def _privacy_step(settings_path: Path, ask: bool) -> None:
    """Say plainly what leaves this computer (M60), and on a fresh install let the owner pick the level. Default: hybrid."""
    from ..privacy import LEVELS, notice
    print("\nPrivacy: what leaves this computer")
    print("  " + notice(load_settings(settings_path)).replace("\n", "\n  "))
    if not ask:
        print("  Change it any time: [privacy] level in settings.toml.")
        return
    current = load_settings(settings_path).privacy.level     # Enter keeps what is set (the interview may have said local)
    choice = _ask("  Privacy level: local / hybrid / cloud", current).strip().lower()
    if choice not in LEVELS:
        print(f"  {choice!r} isn't a level; keeping {current}")
        return
    text = settings_path.read_text(encoding="utf-8")
    new = re.sub(r'(?m)^level = "[^"]*"', f'level = "{choice}"', text, count=1)
    if new != text:
        settings_path.write_text(new, encoding="utf-8")
    print(f"  privacy level: {choice}")


def _next_steps(has_sync: bool) -> None:
    exe = kbos_command()
    print("\n3/3  Next steps")
    if not shutil.which("kbos"):
        print(f'  `kbos` is not on your PATH: type the full path instead, "{exe}" <command>')
    print("  Connect your AI tools first: they all share one memory you can check (docs/connect/):")
    print(f'    Claude Code:   claude mcp add kbos --scope user -- "{exe}" mcp')
    print(f'    Cursor, Windsurf, Claude Desktop, Codex: MCP server command "{exe}", argument "mcp"')
    print("    OpenAI-style apps: base URL http://127.0.0.1:8787/v1, API key = KBOS_API_TOKEN from .env")
    print("  Then:")
    if has_sync:
        print("  kbos sync --plan                 # preview what gets imported and what's skipped (writes nothing)")
        print("  kbos sync                        # import it (later runs: new/changed files only)")
    else:
        print("  kbos ingest <folder-or-pdf>      # import notes, PDFs, docs, code")
    print("  kbos up                          # dashboard + worker at http://127.0.0.1:8787 (or START.bat / ./start.sh)")
    print('  kbos ask "what did I decide about X?"')
    print("  kbos import-memory <folder>      # optional: seed memory from a Claude or Perplexity export")
    print("  kbos doctor                      # check everything, with fixes")
    print('  kbos pitch "<who>" --check       # what your proof folder (data/next-yes/) can back up, and the gaps')
    print("  kbos memory review               # what your AI tools proposed: keep, edit & keep, or reject")
    if has_sync and os.name == "nt":
        print("\n  Nightly sync (optional): run once in a terminal:")
        print(f'    schtasks /create /tn "KBOS nightly sync" /tr "\\"{ROOT / "SYNC.bat"}\\"" /sc daily /st 02:00')
    print("\n  Your API token for phones and other apps is KBOS_API_TOKEN in .env. Never share it.")
