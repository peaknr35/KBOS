"""Import the MCP servers you already set up in Claude Code (~/.claude.json) and Claude Desktop
(claude_desktop_config.json) as KBOS connectors.

Secrets never land in KBOS settings: an env or header VALUE in those files becomes a variable name in the connector,
and only with move_secrets=True is the value written into .env (never printed or logged). An HTTP server that signs in
with OAuth (no token in the file) is matched to a <NAME>_API_KEY / <NAME>_TOKEN already in .env, or listed as needing one."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

from ..config import ConnectorCfg, Settings, secret
from ..paths import ENV_FILE
from . import all_connectors, is_self, validate
from . import add as add_connector

REF = re.compile(r"^\$\{?([A-Z0-9_]+)\}?$")


def sources() -> list[tuple[str, Path]]:
    out = [("Claude Code", Path.home() / ".claude.json")]
    if sys.platform == "win32":
        out.append(("Claude Desktop", Path(os.environ.get("APPDATA", "")) / "Claude" / "claude_desktop_config.json"))
    elif sys.platform == "darwin":
        out.append(("Claude Desktop", Path.home() / "Library/Application Support/Claude/claude_desktop_config.json"))
    else:
        out.append(("Claude Desktop", Path.home() / ".config/Claude/claude_desktop_config.json"))
    return out


def _servers(path: Path) -> dict[str, dict]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    found = dict(data.get("mcpServers") or {})
    for proj in (data.get("projects") or {}).values():            # Claude Code project-scoped servers
        for name, s in ((proj or {}).get("mcpServers") or {}).items():
            found.setdefault(name, s)
    return found


def _slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9-]+", "-", name.lower()).strip("-")
    return (s if s[:1].isalpha() else f"mcp-{s}")[:31] or "mcp"


def _var(*parts: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "_", "_".join(parts).upper()).strip("_")


def _candidate(name: str, s: dict) -> tuple[ConnectorCfg | None, dict[str, str], str]:
    """(connector, secrets to move into .env, status note)."""
    slug, secrets = _slug(name), {}
    kind = (s.get("type") or s.get("transport") or ("http" if s.get("url") else "stdio")).lower()
    if kind in ("http", "streamable-http", "streamable_http"):
        headers = {}
        for h, v in (s.get("headers") or {}).items():
            v = str(v)
            bearer = v.startswith("Bearer ")
            raw = v[7:] if bearer else v
            ref = REF.match(raw)
            var = ref[1] if ref else _var(slug, h)
            if not ref:
                secrets[var] = raw
            headers[h] = ("Bearer " if bearer else "") + "${" + var + "}"
        note = ""
        if not headers:
            guess = next((k for k in (_var(slug, "API_KEY"), _var(slug, "TOKEN"), _var(name, "API_KEY")) if secret(k)), None)
            if guess:
                headers["Authorization"] = "Bearer ${" + guess + "}"
                note = f"uses {guess} from .env"
            else:
                note = f"signs in with OAuth in Claude; add an API token to .env as {_var(slug, 'API_KEY')} and set its header"
        return ConnectorCfg(name=slug, transport="http", url=str(s.get("url", "")), headers=headers,
                            description=f"imported from Claude ({name})"), secrets, note
    if kind == "sse":
        return None, {}, "SSE servers aren't supported yet (only stdio and streamable HTTP)"
    env_keys = []
    for k, v in (s.get("env") or {}).items():
        ref = REF.match(str(v))
        if ref and ref[1] != k:
            env_keys.append(ref[1])
        else:
            env_keys.append(k)
            if not ref:
                secrets[k] = str(v)
    return ConnectorCfg(name=slug, transport="stdio", command=str(s.get("command", "")), args=[str(a) for a in s.get("args") or []],
                        env_keys=env_keys, description=f"imported from Claude ({name})"), secrets, ""


def preview(settings: Settings) -> list[dict]:
    """What an import would add, without saving anything. Never includes a secret value."""
    have = {c.name for c in all_connectors(settings)}
    rows, seen = [], set()
    for label, path in sources():
        for name, s in _servers(path).items():
            cfg, secrets, note = _candidate(name, s)
            key = cfg.name if cfg else name
            if key in seen:
                continue
            seen.add(key)
            if cfg is None:
                status = "unsupported"
            elif is_self(settings, cfg):
                status, note = "self", "this is KBOS itself (other AIs connect TO KBOS); skipped"
            elif cfg.name in have:
                status, note = "exists", "already a KBOS connector"
            elif note.startswith("signs in with OAuth"):
                status = "needs token"
            else:
                missing = [k for k in [*cfg.env_keys, *re.findall(r"\$\{([A-Z0-9_]+)\}", " ".join(cfg.headers.values()))]
                           if not secret(k) and k not in secrets]
                status = "needs .env" if missing else "ready"
                note = note or (f"add {', '.join(missing)} to .env" if missing else "")
            rows.append({"name": key, "from": label, "transport": cfg.transport if cfg else "", "status": status, "note": note,
                         "target": (cfg.url or " ".join([cfg.command, *cfg.args])) if cfg else "",
                         "secrets_in_file": sorted(secrets), "env_keys": cfg.env_keys if cfg else []})
    return rows


def apply(settings: Settings, names: list[str] | None = None, move_secrets: bool = False) -> list[str]:
    """Add the ready / needs-token / needs-.env servers (or just `names`). Returns the names added."""
    added = []
    pending: dict[str, str] = {}
    for _label, path in sources():
        for name, s in _servers(path).items():
            cfg, secrets, _ = _candidate(name, s)
            if cfg is None or (names and cfg.name not in names) or is_self(settings, cfg):
                continue
            if any(c.name == cfg.name for c in all_connectors(settings)):
                continue
            try:
                validate(settings, cfg)
            except ValueError:
                continue
            add_connector(settings, cfg)
            added.append(cfg.name)
            if move_secrets:
                pending.update({k: v for k, v in secrets.items() if not secret(k)})
    if pending:
        _write_env(pending)
    return added


def _write_env(values: dict[str, str], note: str = "imported from Claude MCP configs (kbos connect import)",
               replace: bool = False) -> None:
    """Append KEY=value lines for keys .env doesn't have yet (replace=True: overwrite those it has). Values are never
    printed or logged."""
    existing = ENV_FILE.read_text(encoding="utf-8") if ENV_FILE.exists() else ""
    have = {ln.split("=", 1)[0].strip() for ln in existing.splitlines() if "=" in ln and not ln.lstrip().startswith("#")}
    if replace and have & values.keys():
        existing = "".join(ln for ln in existing.splitlines(keepends=True)
                           if ln.lstrip().startswith("#") or ln.split("=", 1)[0].strip() not in values)
        have -= values.keys()
    lines = [f"{k}={v}" for k, v in values.items() if k not in have]
    if lines:   # read + atomic rewrite: other keys are untouched, and a crash never leaves half a .env
        from ..storage.atomic import atomic_write_text
        atomic_write_text(ENV_FILE, existing + ("" if existing.endswith("\n") or not existing else "\n")
                          + f"# {note}\n" + "\n".join(lines) + "\n")
        for k, v in values.items():
            if replace:
                os.environ[k] = v
            else:
                os.environ.setdefault(k, v)
