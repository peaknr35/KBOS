"""Connectors: any MCP server (stdio or HTTP) plugged into KBOS, the way Claude takes connectors.

Its tools become worker tools named `<connector>_<tool>`; read-only tools run on their own, anything else waits for
your approval (or every call does, with approval = "all"). Its resources and chosen read-only tools can sync into the
knowledge base (connectors/sync.py), so business systems become part of the brain. See connectors/CONTEXT.md.

Where they're defined: `kbos connect add|import` and the Connections screen keep `data/connectors.json` (private,
gitignored); hand-written `[[connectors]]` in settings.toml are read too. Neither ever holds a secret."""

from __future__ import annotations

import json
import re
import time

from ..config import ConnectorCfg, Settings
from ..storage.atomic import atomic_write_json
from .client import ConnectorError, call, discover

NAME = re.compile(r"^[a-z][a-z0-9-]{0,30}$")
NATIVE = ("gmail", "claude-code")   # presets KBOS reads itself (connectors/gmail.py, claude_code.py): no MCP server behind them
CACHE_TTL = 24 * 3600          # tool lists are refreshed by `kbos connect test`, the worker at start, or after a day


def _store(settings: Settings):
    return settings.data_dir / "connectors.json"


def _cache(settings: Settings, name: str):
    return settings.data_dir / "connectors" / f"{name}.json"


def _load_store(settings: Settings) -> list[ConnectorCfg]:
    f = _store(settings)
    if not f.exists():
        return []
    return [ConnectorCfg.model_validate(c) for c in json.loads(f.read_text(encoding="utf-8")).get("connectors", [])]


def _save_store(settings: Settings, items: list[ConnectorCfg]) -> None:
    f = _store(settings)
    f.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(f, {"connectors": [c.model_dump(exclude_defaults=True) | {"name": c.name} for c in items]})


def all_connectors(settings: Settings) -> list[ConnectorCfg]:
    """settings.toml ones first (they win on a name clash), then the ones `kbos connect` manages."""
    seen, out = set(), []
    for c in [*settings.connectors, *_load_store(settings)]:
        if c.name not in seen:
            seen.add(c.name)
            out.append(c)
    return out


def get(settings: Settings, name: str) -> ConnectorCfg:
    for c in all_connectors(settings):
        if c.name == name:
            return c
    raise KeyError(f"no connector {name!r} (kbos connect list)")


def blocked(settings: Settings, cfg: ConnectorCfg) -> str | None:
    """Why this connector can't be used right now, or None."""
    if not cfg.enabled:
        return "turned off"
    if settings.public:
        return "public mode stores and connects nothing"
    if is_self(settings, cfg):
        return "that is KBOS itself (it would call itself in a loop)"
    if not cfg.is_local and settings.privacy.level == "local":
        return "privacy level is 'local' and this connector is on the network"
    if cfg.desktop and settings.computer.access != "full" and not _granted(settings, cfg, "computer-full"):
        return "desktop control needs [computer] access = \"full\" (kbos computer access full, or a grant for one job)"
    if getattr(cfg, "needs_grant", False) and not _granted(settings, cfg):
        return f'needs a grant for one written job: kbos grant connector:{cfg.name} --job "…" --for 30m'
    return None


_GRANT_DB: dict = {}


def _granted(settings: Settings, cfg: ConnectorCfg, kind: str = "connector") -> bool:
    """An open grant (runtime/grants.py, M65) for this connector, or for full computer access."""
    try:
        from ..runtime import grants
        from ..storage import Database
        key = str(settings.db_path)
        if key not in _GRANT_DB and not settings.db_path.is_file():
            return False                     # no database: nothing was granted (and never create one just to look)
        if key not in _GRANT_DB:
            _GRANT_DB[key] = Database(settings.db_path)
        conn = _GRANT_DB[key].conn
        if kind == "computer-full":
            return grants.effective(conn, settings) == "full"
        return grants.connector_open(conn, cfg.name)
    except Exception:  # noqa: BLE001 - no database yet: nothing was granted
        return False


def is_self(settings: Settings, cfg: ConnectorCfg) -> bool:
    """`kbos mcp` (any path to the kbos executable), `python -m kbos mcp`, or KBOS's own /mcp URL."""
    from pathlib import PureWindowsPath
    exe = PureWindowsPath(cfg.command.replace("/", "\\")).stem.lower() if cfg.command else ""
    args = [a.lower() for a in cfg.args]
    module = "-m" in args and args.index("-m") + 1 < len(args) and args[args.index("-m") + 1] == "kbos"
    port = str(settings.server.port)
    return (cfg.name == "kbos" or ((exe == "kbos" or module) and "mcp" in args)
            or bool(cfg.url and re.search(rf"(localhost|127\.0\.0\.1|\[::1\]):{port}/mcp", cfg.url)))


def validate(settings: Settings, cfg: ConnectorCfg, *, new: bool = True) -> None:
    if not NAME.fullmatch(cfg.name):
        raise ValueError("a connector name is lowercase letters, digits and dashes, starting with a letter (max 31)")
    if new and any(c.name == cfg.name for c in all_connectors(settings)):
        raise ValueError(f"{cfg.name} already exists")
    if cfg.preset in NATIVE:
        pass
    elif cfg.transport not in ("stdio", "http") or (cfg.transport == "stdio" and not cfg.command) or (cfg.transport == "http" and not cfg.url):
        raise ValueError("give a --command for a local (stdio) server or a --url for an HTTP one")
    if cfg.approval not in ("auto", "all"):
        raise ValueError("approval is auto or all")
    if is_self(settings, cfg):
        raise ValueError("that is KBOS itself: other AIs connect TO KBOS (kbos mcp); KBOS doesn't connect to itself")


def add(settings: Settings, cfg: ConnectorCfg) -> ConnectorCfg:
    validate(settings, cfg)
    _save_store(settings, [*_load_store(settings), cfg])
    return cfg


def update(settings: Settings, name: str, **fields) -> ConnectorCfg:
    items = _load_store(settings)
    for i, c in enumerate(items):
        if c.name == name:
            items[i] = c.model_copy(update=fields)
            _save_store(settings, items)
            return items[i]
    if any(c.name == name for c in settings.connectors):
        raise ValueError(f"{name} is defined in settings.toml: edit it there")
    raise KeyError(f"no connector {name!r}")


def remove(settings: Settings, name: str) -> None:
    items = _load_store(settings)
    if not any(c.name == name for c in items):
        raise KeyError(f"no connector {name!r} managed by kbos connect")
    _save_store(settings, [c for c in items if c.name != name])
    _cache(settings, name).unlink(missing_ok=True)


def cached(settings: Settings, name: str) -> dict | None:
    f = _cache(settings, name)
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def offered(cfg: ConnectorCfg, info: dict | None) -> list[dict]:
    """The server's tools as KBOS uses them: only the allowlist (`tools`, empty = all), and read-only when the server
    says so or you listed it in `read_only`. `server_read_only` keeps what the server itself said."""
    allow = set(cfg.tools)
    return [{**t, "server_read_only": t["read_only"], "read_only": bool(t["read_only"] or t["name"] in cfg.read_only)}
            for t in (info or {}).get("tools", []) if not allow or t["name"] in allow]


async def test(settings: Settings, name: str) -> dict:
    """Connect, list what it offers, and remember it (the tool list workers see)."""
    cfg = get(settings, name)
    why = blocked(settings, cfg)
    if why:
        raise ConnectorError(f"{name}: {why}")
    try:
        found = {"tools": [], "resources": [], "detail": native(cfg).check(settings, cfg)} if cfg.preset in NATIVE else await discover(cfg)
        info = {**found, "at": time.time(), "error": ""}
    except ConnectorError as exc:
        prev = cached(settings, name) or {"tools": [], "resources": []}
        info = {**prev, "at": time.time(), "error": str(exc)}
    f = _cache(settings, name)
    f.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(f, info)
    if info["error"]:
        raise ConnectorError(info["error"])
    return info


async def refresh_stale(settings: Settings) -> None:
    """Best effort, at worker start: re-list tools for usable connectors whose list is missing or older than a day."""
    for c in all_connectors(settings):
        info = cached(settings, c.name)
        if blocked(settings, c) or (info and time.time() - info.get("at", 0) < CACHE_TTL):
            continue
        try:
            await test(settings, c.name)
        except Exception:  # noqa: BLE001 - one broken connector never stops the others
            continue


def status(settings: Settings) -> list[dict]:
    out = []
    for c in all_connectors(settings):
        info = cached(settings, c.name) or {}
        info = {**info, "tools": offered(c, info)}
        out.append({"name": c.name, "transport": c.transport, "target": c.url or " ".join([c.command, *c.args]).strip(),
                    "enabled": c.enabled, "local": c.is_local, "approval": c.approval, "desktop": c.desktop,
                    "description": c.description, "blocked": blocked(settings, c), "error": info.get("error", ""),
                    "tools": len(info.get("tools", [])), "read_only_tools": sum(t["read_only"] for t in info.get("tools", [])),
                    "resources": len(info.get("resources", [])), "checked_at": info.get("at"),
                    "sync": bool(c.sync_resources or c.sync_tools or c.preset), "preset": c.preset, "managed": c not in settings.connectors,
                    "needs": [*re.findall(r"\$\{([A-Z0-9_]+)\}", " ".join(c.headers.values())), *c.env_keys]})
    return out


def native(cfg: ConnectorCfg):
    """The module behind a native preset: check(settings, cfg) -> str and async sync(svc, name) -> dict."""
    from importlib import import_module
    return import_module(f".{cfg.preset.replace('-', '_')}", __name__)


def watermark(conn, source: str, key: str) -> str | None:
    """Where a native connector got to last time (ingest_state), so a sync only fetches what's new."""
    r = conn.execute("SELECT watermark FROM ingest_state WHERE source=? AND key=?", (source, key)).fetchone()
    return r[0] if r else None


def set_watermark(conn, source: str, key: str, value: str) -> None:
    conn.execute("INSERT INTO ingest_state (source, key, watermark) VALUES (?,?,?) "
                 "ON CONFLICT(source, key) DO UPDATE SET watermark=excluded.watermark", (source, key, value))


def tool_name(connector: str, tool: str) -> str:
    return re.sub(r"[^a-z0-9_]", "_", f"{connector}_{tool}".lower())


def tools(settings: Settings, perms: dict | None = None) -> list:
    """Registry Tools for every usable connector, from its cached tool list."""
    from ..tools import Tool
    perms = perms or {}
    out = []
    for c in all_connectors(settings):
        info = cached(settings, c.name)
        if not info or blocked(settings, c):
            continue
        for t in offered(c, info):
            name = tool_name(c.name, t["name"])
            gate = c.approval == "all" or c.desktop or not t["read_only"]
            p = perms.get(name, {})
            tool = Tool(name, f"[{c.name}] {t['description'][:300]}", t.get("args", {}), _runner(c, t["name"]),
                        requires_approval=bool(p.get("requires_approval", gate)) or c.desktop,   # desktop control: always asked
                        network=not c.is_local, personal_data=True)
            tool.connector = c.name
            out.append(tool)
    return out


def _runner(cfg: ConnectorCfg, tool: str):
    async def run(svc, args, ctx) -> dict:
        try:
            text = await call(cfg, tool, dict(args or {}))
        except ConnectorError as exc:
            return {"summary": f"{cfg.name}.{tool} failed", "content": str(exc)}
        return {"summary": f"{cfg.name}.{tool}: {len(text)} chars", "content": "",
                "evidence": [{"kind": "connector", "title": f"{cfg.name} · {tool}", "location": f"connector://{cfg.name}/{tool}",
                              "date": "", "passage": text[:6000] or "(empty result)"}]}
    return run
