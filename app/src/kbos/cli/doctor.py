"""`kbos doctor` — check every moving part and say how to fix what's wrong. Read-only: changes nothing.

Prints which keys are set, never their values. Exit code 1 if any check fails (warnings don't count).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import httpx

from ..config import load_settings, secret
from ..paths import CONFIG_DIR, ENV_FILE, ROOT, WEB_DIST, settings_file

OK, WARN, FAIL = "ok", "warn", "fail"
MARK = {OK: "✓", WARN: "!", FAIL: "✗"}


class Report:
    def __init__(self) -> None:
        self.rows: list[tuple[str, str, str, str]] = []

    def add(self, level: str, name: str, detail: str, fix: str = "") -> None:
        self.rows.append((level, name, detail, fix))
        line = f"  {MARK[level]} {name}: {detail}"
        print(line + (f"\n      fix: {fix}" if fix and level != OK else ""))

    @property
    def failed(self) -> bool:
        return any(r[0] == FAIL for r in self.rows)


def _python(r: Report) -> None:
    v = sys.version_info
    if v < (3, 11):
        r.add(FAIL, "python", f"{v.major}.{v.minor}", "install Python 3.11+ and re-run START.bat / start.sh")
    else:
        in_venv = Path(sys.prefix).resolve() == (ROOT / ".venv").resolve()
        r.add(OK if in_venv else WARN, "python", f"{v.major}.{v.minor}" + (" in .venv" if in_venv else f" at {sys.prefix}"),
              "run KBOS through START.bat / start.sh (they create .venv)")


def _files(r: Report):
    path = settings_file()
    if not path.exists():
        r.add(WARN, "settings", "no settings.toml yet (using the example)", "kbos install")
    elif path.parent != CONFIG_DIR:
        r.add(WARN, "settings", f"found at the old location {path.relative_to(ROOT).as_posix()}",
              f"move it to {(CONFIG_DIR / 'settings.toml').relative_to(ROOT).as_posix()}")
    else:
        r.add(OK, "settings", path.relative_to(ROOT).as_posix())
    if not ENV_FILE.exists():
        r.add(WARN, ".env", "missing (no API keys yet)", "kbos install")
    else:
        r.add(OK, ".env", "present")
    return load_settings()          # same resolution as every other command (KBOS_SETTINGS, env overrides)


def _providers(r: Report, s) -> None:
    have = [n for n, p in s.providers.items() if p.api_key_env and secret(p.api_key_env)]
    local = [n for n, p in s.providers.items() if p.local or p.kind == "stub"]
    r.add(OK if have else WARN, "API keys", ", ".join(have) + " set" if have else "none set (only offline/local models)",
          "add a key to .env, e.g. ANTHROPIC_API_KEY=… (or run kbos install)")
    d = s.models.default
    prov = s.providers.get(d)
    if prov is None:
        r.add(FAIL, "default model", f"'{d}' is not a configured provider", "set [models] default in settings.toml")
    elif prov.api_key_env and not secret(prov.api_key_env) and d not in local:
        r.add(FAIL, "default model", f"{d} needs {prov.api_key_env} in .env", f"add {prov.api_key_env}=… to .env")
    else:
        r.add(OK, "default model", f"{d}" + (f" ({prov.model})" if prov.model else ""))


def _privacy(r: Report, s) -> None:
    """What leaves this machine, in one line (docs/security.md has the table)."""
    from ..judge import Judge
    out = []
    if s.privacy.level != "local" and any(not (p.local or p.kind == "stub") and p.api_key_env and secret(p.api_key_env)
                                         for p in s.providers.values()):
        out.append("questions + matching passages to your cloud model")
    if Judge(s).available:
        out.append("passages to TypeSafe (judge)")
    if s.web_allowed and s.web_search.backend in ("tavily", "brave"):
        out.append(f"search words to {s.web_search.backend}")
    r.add(OK, "privacy", f"level {s.privacy.level}: " + ("; ".join(out) if out else "nothing leaves this machine"),
          "")


def _database(r: Report, s) -> None:
    db = s.db_path
    if not db.exists():
        r.add(WARN, "database", f"not created yet ({db})", "kbos install")
        return
    import sqlite3
    try:
        con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True, timeout=5)
        counts = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("documents", "memories")}
        con.close()
        mb = db.stat().st_size / 1e6
        r.add(OK, "database", f"{counts['documents']:,} documents, {counts['memories']:,} memories, {mb:,.0f} MB")
    except Exception as e:  # noqa: BLE001
        r.add(FAIL, "database", f"can't read it: {e}", "close other KBOS processes, then kbos up --restart")
    free = shutil.disk_usage(db.parent).free / 1e9
    r.add(OK if free > 2 else WARN, "disk", f"{free:,.0f} GB free next to data/", "free some disk space")


def _server(r: Report, s) -> None:
    r.add(OK if (WEB_DIST / "index.html").exists() else WARN, "dashboard build",
          "built" if (WEB_DIST / "index.html").exists() else "not built",
          "install Node.js, then: cd app/web && npm install && npm run build (kbos up does this for you)")
    url = f"http://127.0.0.1:{s.server.port}/healthz"
    try:
        ok = httpx.get(url, timeout=2).status_code == 200
    except httpx.HTTPError:
        ok = False
    r.add(OK if ok else WARN, "server", f"running at http://127.0.0.1:{s.server.port}" if ok else "not running",
          "START.bat / ./start.sh / kbos up")
    from ..api.auth import exposed_names
    from ..config import secret
    names = exposed_names(s)
    if names:
        has = bool(secret(s.server.api_token_env))
        r.add(OK if has else FAIL, "exposure", f"reachable as {', '.join(names)} ({'token set' if has else 'NO TOKEN'})",
              f"set {s.server.api_token_env} in .env: without it anyone with that address reads your second brain")
    from ..jobs import busy

    class _Svc:  # busy() only needs settings
        settings = s
    if busy(_Svc):
        r.add(OK, "background job", "one is running (see the Jobs screen); imports wait their turn")


def _embeddings(r: Report, s) -> None:
    emb = s.models.embedding
    if not emb:
        r.add(OK, "semantic search", "off (keyword search only)")
        return
    prov_name = emb.split("/", 1)[0]
    prov = s.providers.get(prov_name)
    if prov is None:
        r.add(FAIL, "semantic search", f"provider '{prov_name}' not configured", "fix [models] embedding")
        return
    try:
        resp = httpx.post(prov.base_url.rstrip("/") + "/embeddings", timeout=10,
                          json={"model": emb.split("/", 1)[1], "input": "ping"},
                          headers={"Authorization": f"Bearer {secret(prov.api_key_env)}"} if prov.api_key_env else {})
        ok = resp.status_code == 200
        detail = "working" if ok else f"HTTP {resp.status_code}: {resp.text[:120]}"
    except httpx.HTTPError as e:
        ok, detail = False, str(e)[:120] or type(e).__name__
    fix = ("reinstall Ollama (ollama.com) and run: ollama pull " + emb.split("/", 1)[1]) if prov_name == "ollama" \
        else "check the provider key and model name"
    r.add(OK if ok else FAIL, "semantic search", f"{emb}: {detail}", fix)
    try:
        from ..providers.embeddings import vector_guard
        from ..storage import Database
        db = Database(s.db_path)
        top = db.conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]    # not max(rowid): re-imports leave gaps
        g = vector_guard(db.conn, emb, max(0, top - db.conn.execute("SELECT COUNT(*) FROM embeddings WHERE model=?", (emb,)).fetchone()[0]))
        db.close()
    except Exception:  # noqa: BLE001 - the database check reports a broken database
        return
    r.add(WARN if g["too_big"] else OK, "vector memory", f"all {g['vectors']:,} passages ≈ {g['matrix_gb']} GB of {g['ram_gb']} GB RAM",
          "too big for brute-force search: embed part of the library (kbos embed --limit) or add an ANN index")


def _mcp(r: Report) -> None:
    exe = shutil.which("kbos") or str(ROOT / ".venv" / ("Scripts/kbos.exe" if os.name == "nt" else "bin/kbos"))
    init = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "doctor", "version": "1"}}}) + "\n"
    t0 = time.perf_counter()
    try:
        out = subprocess.run([exe, "mcp"], input=init, capture_output=True, text=True, timeout=30).stdout
        took = time.perf_counter() - t0
        ok = '"result"' in out
    except (OSError, subprocess.TimeoutExpired):
        ok, took = False, 30.0
    level = OK if ok and took < 5 else (WARN if ok else FAIL)
    r.add(level, "MCP bridge", f"answers in {took:.1f} s" if ok else "did not answer within 30 s",
          "see docs/operations/troubleshooting.md#mcp")


def _nightly(r: Report, s) -> None:
    if not s.knowledge.sync:
        r.add(OK, "nightly sync", "no sync folders set ([[knowledge.sync]] in settings.toml)")
        return
    if os.name != "nt":
        r.add(OK, "nightly sync", f"{len(s.knowledge.sync)} folder(s); schedule `kbos sync` with cron")
        return
    found = subprocess.run(["schtasks", "/query", "/tn", "KBOS nightly sync"], capture_output=True, text=True).returncode == 0
    r.add(OK if found else WARN, "nightly sync", f"{len(s.knowledge.sync)} folder(s), scheduled task " +
          ("found" if found else "missing"), "see docs/operations/sync.md to schedule SYNC.bat")


def _prompts(r: Report, s) -> None:
    """The Friday-tweak guard: prompts, personas, rubrics or the assistant profile changed since the last passing eval."""
    from ..evals.runner import last_passing, prompt_fingerprint
    from ..services import Services
    try:
        svc = Services(s)
        last = last_passing(svc)
        now_fp = prompt_fingerprint(s)
        svc.db.close()
    except Exception:  # noqa: BLE001 - the database check above reports a broken database
        return
    if last is None:
        r.add(WARN, "evals", "no fully passing eval run yet", "kbos eval gate")
    elif last.get("prompts") != now_fp:
        r.add(WARN, "evals", "prompts, personas, rubrics or the assistant profile changed since the last passing eval",
              "kbos eval gate  (before you rely on the change)")
    else:
        r.add(OK, "evals", f"last passing run {last['id']} matches the current prompts")


def _teams(r: Report, s) -> None:
    from .. import __version__
    from ..runtime.teams import schedules
    sched = schedules(s)
    r.add(OK, "version", f"KBOS {__version__} (what changed: CHANGELOG.md · update safely: kbos update --check)")
    if not sched:
        return
    when = ", ".join(f"{k} every {v['when']}" for k, v in sched.items())
    if not (s.budget.daily_usd or s.budget.daily_tokens):
        r.add(WARN, "scheduled teams", f"{when}, with no daily cap",
              "set [budget] daily_usd in settings.toml: scheduled teams run while you're away")
    elif not s.teams.schedules:
        r.add(WARN, "scheduled teams", f"{when}, but [teams] schedules = false (they won't fire)")
    else:
        r.add(OK, "scheduled teams", f"{when} (fire while `kbos up` is running)")


def _pocket(r: Report, s) -> None:
    """Pocket Mission Control: the phone door (Tailscale) and the Telegram alerts."""
    from .. import notify
    if s.remote.trust_tailnet:
        ok = bool(s.remote.tailnet_host and s.remote.owner_login)
        r.add(OK if ok else WARN, "phone (Tailscale)",
              f"https://{s.remote.tailnet_host} for {s.remote.owner_login}" if ok else "on, but no tailnet name or login",
              "" if ok else "run: kbos remote tailscale")
    else:
        r.add(OK, "phone (Tailscale)", "off (kbos remote tailscale turns it on; docs/connect/phone.md)")
    r.add(OK, "phone alerts", "on: your Telegram bot (kbos notify test)" if notify.enabled(s)
          else "off (needs TELEGRAM_BOT_TOKEN + TELEGRAM_CHANNEL_ID in .env)")


def _tokens(r: Report, s) -> None:
    """M39: real token counts (tiktoken) or the ÷4 estimate. A hint, never an error."""
    from pathlib import Path

    from .. import tokens
    tokens.configure(Path(s.data_dir) / "cache" / "tiktoken")
    st = tokens.status()
    if st["exact"]:
        r.add(OK, "token counts", f"exact ({st['encoding']}, tiktoken)")
    elif st["installed"]:
        r.add(OK, "token counts", "the ÷4 estimate: `kbos tokens fetch` once for exact counts (a 4 MB file, no data sent)")
    else:
        r.add(OK, "token counts", "the ÷4 estimate: pip install \"kbos[tokens]\", then `kbos tokens fetch`, for exact counts")


def _learning(r: Report, s) -> None:
    """M29: how answers and runs turned out in the last 30 days, and which layer fails most (a hint, never an error)."""
    from ..storage import Database
    try:
        db = Database(s.db_path)
        from ..memory.episodic.episodes import stats
        st = stats(db.conn, days=30)
        db.close()
    except Exception:  # noqa: BLE001 - the database check above reports a broken database
        return
    if not st["by_outcome"]:
        r.add(OK, "learning", "no feedback yet: 👍 / 👎 on answers (or `kbos feedback`) is how KBOS learns")
        return
    worst = max(st["by_attribution"].items(), key=lambda kv: kv[1], default=None)
    msg = f"{sum(st['by_outcome'].values())} attempts, success {st['success_rate']:.0%}" if st["success_rate"] is not None else "attempts recorded"
    if worst:
        from ..memory.metamemory.attribution import FIX
        msg += f" · where answers go wrong most: {worst[0].replace('_', ' ')} ({worst[1]})"
        r.add(OK, "learning", msg, FIX.get(worst[0], ""))
    else:
        r.add(OK, "learning", msg)


def _notebooklm(r: Report, s) -> None:
    """NotebookLM (M28): shown only once it's connected; cookies expire every few weeks."""
    from ..connectors import all_connectors, cached
    from ..connectors.notebooklm import NAME, find_command
    cfg = next((c for c in all_connectors(s) if c.name == NAME), None)
    if cfg is None:
        return
    info = cached(s, NAME) or {}
    if not find_command() and not cfg.command.endswith(".exe"):
        r.add(WARN, "notebooklm", "connected, but notebooklm-mcp isn't on PATH", "uv tool install notebooklm-mcp-cli")
    elif info.get("error"):
        r.add(WARN, "notebooklm", info["error"][:120], "nlm login  (cookies last about 2-4 weeks), then kbos connect test notebooklm")
    else:
        r.add(OK, "notebooklm", "connected (unofficial API, personal account; `nlm usage` shows what's left)")


def _claude_code(r: Report, s) -> None:
    """Claude Code sessions connector: shown once it's added; Claude Code deletes old sessions (cleanupPeriodDays)."""
    from ..connectors import all_connectors
    from ..connectors.claude_code import NAME, retention
    if not any(c.name == NAME for c in all_connectors(s)):
        return
    fine, what, fix = retention()
    r.add(OK if fine else WARN, "claude code sessions", what, fix)


def _budget(r: Report, s) -> None:
    from ..budget import spent
    from ..storage import Database
    try:
        db = Database(s.db_path)
        sp = spent(db.conn)
        from ..knowledge.cache import stats
        cs = stats(db.conn, hours=24)
        db.close()
    except Exception:  # noqa: BLE001 - the database check above reports a broken database
        return
    b = s.budget
    if not (b.daily_usd or b.daily_tokens):
        r.add(WARN, "daily budget", f"no cap (${sp['cost_usd']:.2f} and {sp['tokens']:,} tokens in the last 24 h)",
              "set [budget] daily_usd (and/or daily_tokens) in settings.toml so a runaway job can't burn money")
        return
    over = (b.daily_usd and sp["cost_usd"] >= b.daily_usd) or (b.daily_tokens and sp["tokens"] >= b.daily_tokens)
    r.add(WARN if over else OK, "daily budget", f"${sp['cost_usd']:.2f}" + (f" of ${b.daily_usd:.2f}" if b.daily_usd else "")
          + f" · {sp['tokens']:,}" + (f" of {b.daily_tokens:,}" if b.daily_tokens else "") + " tokens in 24 h"
          + (" — background work paused" if over else ""), "wait for the window to move, or raise the cap")
    if cs["questions"]:
        r.add(OK, "cache and router", f"{cs['cache_hit_rate']:.0%} of {cs['questions']} questions from the cache · "
              f"{cs['cheap_share']:.0%} on the cheap model" + ("" if s.models.cheap else " (no [models] cheap set)"), "")


def _connections(r: Report, s) -> None:
    from ..connectors import status
    level = s.computer.access
    r.add(OK if level in ("read", "commands", "full") else FAIL, "computer access",
          {"read": "read (learns only)", "commands": "commands (safe ones run; the rest ask you)",
           "full": "full (commands + desktop control; every action asks you)"}.get(level, level),
          "kbos computer access read|commands|full")
    rows = status(s)
    broken = [x for x in rows if x["enabled"] and (x["error"] or not x["checked_at"])]
    if not rows:
        r.add(OK, "connectors", "none yet (kbos connect import / add)")
    else:
        r.add(WARN if broken else OK, "connectors", f"{len(rows)} connected, {sum(x['tools'] for x in rows)} tools"
              + (f"; not working: {', '.join(x['name'] for x in broken)}" if broken else ""), "kbos connect test <name>")


def _code_mode(r: Report, s) -> None:
    if s.sandbox.url and s.sandbox.gateway_url:
        r.add(OK, "code mode", f"agents find tools by need and can script them in the sandbox (gateway {s.sandbox.gateway_url})", "")
    else:
        why = "no [sandbox] url" if not s.sandbox.url else "no [sandbox] gateway_url (how the sandbox reaches KBOS)"
        r.add(OK, "code mode", f"agents find tools by need (find_tools); scripts are off: {why}",
              "with Docker compose it's set for you; otherwise set [sandbox] gateway_url")


def _proactive(r: Report, s) -> None:
    p = s.proactive
    if not p.on:
        r.add(OK, "speaks up", "off ([proactive] on = false): KBOS only answers", "")
        return
    said = "?"
    try:
        import sqlite3
        from datetime import datetime, timezone
        midnight = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
        with sqlite3.connect(f"file:{s.db_path}?mode=ro", uri=True) as c:
            said = c.execute("SELECT COUNT(*) FROM nudges WHERE kind != 'digest' AND shown_at >= ?",
                             (midnight.isoformat(timespec="seconds"),)).fetchone()[0]
    except Exception:  # noqa: BLE001 - no database yet, or before migration 0029
        pass
    cap = f"{said} of {p.max_per_day} today" if p.mode == "few" else f"{said} today"
    out = {"urgent_out": "home; urgent also Telegram + browser", "everywhere": "home, Telegram, browser"}.get(p.route, "per kind")
    r.add(OK, "speaks up", f"mode {p.mode} ({cap}), digests {p.morning or '-'} / {p.evening or '-'}, {out}; "
          f"local work {'runs by itself' if p.act == 'local' else 'waits for your tap'}", "kbos nudges")


def _voice(r: Report, s) -> None:
    if not s.voice.on:
        r.add(OK, "voice", "off ([voice] on = false)", "")
        return
    from ..voice.speech import available
    sp = available()
    if sp["stt"] and sp["tts"]:
        r.add(OK, "voice", f"local speech ready (faster-whisper {s.voice.stt_model}, Kokoro {s.voice.tts_voice}); engine {s.voice.engine}", "")
    else:
        r.add(OK, "voice", "the dashboard can talk with the browser's voice; local hearing"
              + ("" if sp["stt"] else " isn't installed") + ("" if sp["tts"] else ", local speaking isn't installed"), sp["install"])


def _safety(r: Report, s) -> None:
    """M54: model licenses checked, the mistake log, and whether pushes are reviewed."""
    import csv
    from ..paths import POLICIES_DIR, ROOT
    used = sorted({c.model for n, c in s.providers.items() if c.kind != "stub" and c.model and s.provider_allowed(n)})
    try:
        with (POLICIES_DIR / "model-licenses.csv").open(encoding="utf-8") as f:
            reg = {row["model"]: row for row in csv.DictReader(f)}
    except OSError:
        reg = {}
    todo = [m for m in used if m not in reg or "VERIFY" in (reg[m].get("license_name") or "VERIFY")]
    r.add(WARN if todo else OK, "model licenses", f"{len(used) - len(todo)} of {len(used)} models you use have a checked license"
          + (f"; to check: {', '.join(todo[:5])}" if todo else ""),
          "fill factory/config/policies/model-licenses.csv from each model's license" if todo else "")
    logged = rules = 0
    try:
        import sqlite3
        with sqlite3.connect(f"file:{s.db_path}?mode=ro", uri=True) as c:
            logged = c.execute("SELECT COUNT(*) FROM failures WHERE rule_id IS NULL").fetchone()[0]
            rules = c.execute("SELECT COUNT(*) FROM failure_rules").fetchone()[0]
    except Exception:  # noqa: BLE001 - no database yet, or before migration 0031
        pass
    hook = (ROOT / ".git" / "hooks" / "pre-push").is_file()
    r.add(OK, "safety nets", f"mistake log: {logged} open, {rules} rule(s); pushes {'reviewed first' if hook else 'not reviewed'}",
          "" if hook else "kbos review --install-hook")


def _leftovers(r: Report, s) -> None:
    from pathlib import Path
    found = list(Path(s.data_dir).glob("tmp/tmp*/kbos-*.sqlite"))
    if found:
        gb = sum(p.stat().st_size for p in found) / 1e9
        r.add(WARN, "disk: old backup copies", f"{len(found)} copies of your database from cut-off backups, {gb:.1f} GB in data/tmp",
              "kbos store cleanup  (lists them; --yes deletes them)")


def _security(r: Report, s) -> None:
    from ..paths import ROOT
    from ..security.audit import last_report
    for label, last, how in (("security: code", last_report(s.data_dir, "audit", ROOT / "app"), "kbos secure audit app"),
                             ("security: doors", last_report(s.data_dir, "probe"), "kbos secure probe")):
        if not last:
            r.add(WARN, label, "never checked", how)
            continue
        c = last.get("counts") or {}
        r.add(WARN if c.get("high") else OK, label, f"{last.get('at', '')[:10]}: {c.get('high', 0)} high, "
              f"{c.get('medium', 0)} medium, {c.get('low', 0)} low", f"read {last['folder']}/security.md and fix the highs")


def run_doctor(skip_mcp: bool = False) -> int:
    print("KBOS doctor\n")
    r = Report()
    _python(r)
    s = _files(r)
    _providers(r, s)
    _privacy(r, s)
    _database(r, s)
    _server(r, s)
    _embeddings(r, s)
    if not skip_mcp:
        _mcp(r)
    _nightly(r, s)
    _teams(r, s)
    _pocket(r, s)
    _notebooklm(r, s)
    _claude_code(r, s)
    _learning(r, s)
    _tokens(r, s)
    _budget(r, s)
    _prompts(r, s)
    _connections(r, s)
    _security(r, s)
    _leftovers(r, s)
    _code_mode(r, s)
    _proactive(r, s)
    _voice(r, s)
    _safety(r, s)
    bad = sum(1 for x in r.rows if x[0] == FAIL)
    warn = sum(1 for x in r.rows if x[0] == WARN)
    print(f"\n{bad} problem(s), {warn} warning(s)." + ("" if bad or warn else " Everything looks healthy."))
    return 1 if r.failed else 0
