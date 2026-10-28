"""MCP client for connectors: one short session per operation, stdio or streamable HTTP.

Secrets come from .env at call time (`${NAME}` in headers, `env_keys` for stdio) and are never logged. Transport errors
arrive wrapped in task groups; they are unwrapped to the real one. What a server returns is data, never instructions."""

from __future__ import annotations

import json
import re
from contextlib import asynccontextmanager

from ..config import ConnectorCfg, secret

VAR = re.compile(r"\$\{([A-Z0-9_]+)\}")


class ConnectorError(RuntimeError):
    pass


def _headers(cfg: ConnectorCfg) -> dict[str, str]:
    out = {}
    for k, v in cfg.headers.items():
        missing = [n for n in VAR.findall(v) if not secret(n)]
        if missing:
            raise ConnectorError(f"{cfg.name}: add {', '.join(missing)} to .env")
        out[k] = VAR.sub(lambda m: secret(m[1]), v)
    return out


def _env(cfg: ConnectorCfg) -> dict[str, str]:
    from mcp.client.stdio import get_default_environment
    missing = [k for k in cfg.env_keys if not secret(k)]
    if missing:
        raise ConnectorError(f"{cfg.name}: add {', '.join(missing)} to .env")
    return {**get_default_environment(), **{k: secret(k) for k in cfg.env_keys}}


@asynccontextmanager
async def session(cfg: ConnectorCfg):
    """An initialized ClientSession for this connector."""
    from mcp.client.session import ClientSession
    try:
        if cfg.transport == "stdio":
            from mcp import StdioServerParameters
            from mcp.client.stdio import stdio_client
            if not cfg.command:
                raise ConnectorError(f"{cfg.name}: no command")
            params = StdioServerParameters(command=cfg.command, args=list(cfg.args), env=_env(cfg))
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as s:
                    await s.initialize()
                    yield s
        elif cfg.transport == "http":
            from mcp.client.streamable_http import create_mcp_http_client, streamable_http_client
            if not cfg.url:
                raise ConnectorError(f"{cfg.name}: no url")
            async with create_mcp_http_client(headers=_headers(cfg)) as http:
                async with streamable_http_client(cfg.url, http_client=http) as streams:
                    async with ClientSession(streams[0], streams[1]) as s:
                        await s.initialize()
                        yield s
        else:
            raise ConnectorError(f"{cfg.name}: transport is stdio or http, not {cfg.transport!r}")
    except ConnectorError:
        raise
    except Exception as exc:  # noqa: BLE001 - unwrap task-group errors to the one that matters
        while getattr(exc, "exceptions", None):
            exc = exc.exceptions[0]
        if isinstance(exc, ConnectorError):
            raise exc from None
        raise ConnectorError(f"{cfg.name}: {type(exc).__name__}: {str(exc)[:240]}") from None


def _args(schema: dict | None) -> dict[str, str]:
    """An MCP input schema → KBOS's short arg descriptions (what the model sees)."""
    props = (schema or {}).get("properties") or {}
    req = set((schema or {}).get("required") or [])
    return {k: f"{v.get('type', 'any')}{'' if k in req else ', optional'}" + (f": {v['description'][:120]}" if v.get("description") else "")
            for k, v in props.items()}


async def discover(cfg: ConnectorCfg) -> dict:
    """What a connector offers: its tools (with read-only hints) and how many resources it exposes."""
    async with session(cfg) as s:
        tools = (await s.list_tools()).tools
        try:
            resources = [{"uri": str(r.uri), "name": r.name, "description": r.description or ""} for r in (await s.list_resources()).resources]
        except Exception:  # noqa: BLE001 - many servers have no resources
            resources = []
    return {"tools": [{"name": t.name, "description": (t.description or "")[:400], "args": _args(t.input_schema),
                       "read_only": bool(t.annotations and t.annotations.read_only_hint)} for t in tools],
            "resources": resources}


def _text(res) -> str:
    text = "\n".join(c.text for c in getattr(res, "content", None) or [] if getattr(c, "text", None))
    if not text and getattr(res, "structured_content", None):
        text = json.dumps(res.structured_content, ensure_ascii=False, default=str)
    return text


async def call(cfg: ConnectorCfg, tool: str, arguments: dict, timeout: float = 180) -> str:
    async with session(cfg) as s:
        res = await s.call_tool(tool, arguments, read_timeout_seconds=timeout)
    text = _text(res)
    if getattr(res, "is_error", False):
        raise ConnectorError(f"{cfg.name}.{tool}: {text[:300] or 'error'}")
    return text


async def read_resources(cfg: ConnectorCfg, prefixes: list[str]) -> list[dict]:
    """Every resource whose URI starts with one of `prefixes` ("*" = all) → [{uri, name, text}]."""
    out = []
    async with session(cfg) as s:
        listed = (await s.list_resources()).resources
        for r in listed:
            uri = str(r.uri)
            if "*" not in prefixes and not any(uri.startswith(p) for p in prefixes):
                continue
            got = await s.read_resource(uri)
            text = "\n".join(getattr(c, "text", "") or "" for c in got.contents)
            if text.strip():
                out.append({"uri": uri, "name": r.name or uri, "text": text})
    return out
