"""Plugins (M12): each folder in `app/plugins/` adds tools. A plugin turns on only when every key in its manifest's `env`
is set in `.env`. Tools marked `"side_effect": true` pause the worker for your approval before they run.

    app/plugins/<name>/manifest.json   {"name", "description", "env": [...], "tools": [{"name", "description", "args": {...},
                                    "side_effect": bool}]}
    app/plugins/<name>/plugin.py       async def <tool>(args: dict, env: dict, http: httpx.AsyncClient) -> str | dict

Tool names become `<plugin>_<tool>` (e.g. `github_list_issues`). Hot-reloaded: a changed manifest or plugin.py is
picked up on the next tool listing, without restarting.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import httpx

from ..config import secret
from ..paths import PLUGINS_DIR

PLUGIN_DIR = PLUGINS_DIR
_cache: dict[str, tuple[float, dict]] = {}


def _mtime(folder: Path) -> float:
    return max((f.stat().st_mtime for f in folder.glob("*") if f.is_file()), default=0.0)


def _load(folder: Path) -> dict | None:
    mf = folder / "manifest.json"
    if not mf.exists():
        return None
    m = _mtime(folder)
    hit = _cache.get(str(folder))
    if hit and hit[0] == m:
        return hit[1]
    manifest = json.loads(mf.read_text(encoding="utf-8"))
    spec = importlib.util.spec_from_file_location(f"kbos_plugin_{folder.name}", folder / "plugin.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)   # plugin code is the owner's own, from their KBOS folder (like any local config)
    info = {"manifest": manifest, "module": module, "folder": str(folder)}
    _cache[str(folder)] = (m, info)
    return info


def scan(directory: Path | None = None) -> list[dict]:
    """Every plugin with its status: enabled, or which `.env` keys are missing."""
    out = []
    base = directory or PLUGIN_DIR
    for folder in sorted(p for p in base.glob("*") if p.is_dir() and not p.name.startswith((".", "_"))):
        try:
            info = _load(folder)
        except Exception as exc:  # noqa: BLE001 - a broken plugin must not break the others
            out.append({"name": folder.name, "enabled": False, "error": str(exc)[:200], "tools": []})
            continue
        if not info:
            continue
        m = info["manifest"]
        missing = [k for k in m.get("env", []) if not secret(k)]
        out.append({"name": m.get("name", folder.name), "description": m.get("description", ""), "enabled": not missing,
                    "missing_env": missing, "tools": [{"name": f"{m.get('name', folder.name)}_{t['name']}", "description": t.get("description", ""),
                                                       "side_effect": bool(t.get("side_effect"))} for t in m.get("tools", [])],
                    "_info": info})
    return out


def plugin_tools(directory: Path | None = None):
    """Registry Tools for every ENABLED plugin."""
    from . import Tool
    tools = []
    for p in scan(directory):
        if not p["enabled"]:
            continue
        info, m = p["_info"], p["_info"]["manifest"]
        env = {k: secret(k) for k in m.get("env", [])} | {k: secret(k) for k in m.get("optional_env", [])}
        for t in m.get("tools", []):
            fn = getattr(info["module"], t["name"], None)
            if fn is None:
                continue
            tools.append(Tool(f"{m['name']}_{t['name']}", f"[{m['name']}] {t.get('description', '')}", t.get("args", {}),
                              _wrap(fn, env, m["name"], t["name"]), requires_approval=bool(t.get("side_effect")), network=True,
                              personal_data=True))
    return tools


def _wrap(fn, env: dict, plugin: str, tool: str):
    async def call(svc, args, ctx) -> dict:
        async with httpx.AsyncClient(transport=svc.transport, timeout=30) as http:
            result = await fn(args, env, http)
        if isinstance(result, dict) and ("content" in result or "evidence" in result):
            return {"summary": result.get("summary", f"{plugin}.{tool} done"), **result}
        text = result if isinstance(result, str) else json.dumps(result, default=str)
        return {"summary": f"{plugin}.{tool} done", "content": text[:6000]}
    return call


def listing() -> list[dict]:
    return [{k: v for k, v in p.items() if k != "_info"} for p in scan()]
