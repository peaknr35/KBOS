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


def _budget(r: Report, s) -> None:
    from ..budget import spent
    from ..storage import Database
    try:
        db = Database(s.db_path)
        sp = spent(db.conn)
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
    _budget(r, s)
    _connections(r, s)
    bad = sum(1 for x in r.rows if x[0] == FAIL)
    warn = sum(1 for x in r.rows if x[0] == WARN)
    print(f"\n{bad} problem(s), {warn} warning(s)." + ("" if bad or warn else " Everything looks healthy."))
    return 1 if r.failed else 0
