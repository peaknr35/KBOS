"""Connected data becomes knowledge: a connector's resources and chosen read-only tools are saved as documents
(source "connector:<name>", project <name>), so search, the wiki, board context and sleep see your business systems.
Native presets (gmail, claude-code) and notebooklm sync through their own modules.
Unchanged content is skipped by ingest_text's own hash check, so a re-sync is cheap."""

from __future__ import annotations

import json

from . import NATIVE, blocked, cached, get, native, offered
from .client import ConnectorError, call, read_resources


def check_sync_tools(settings, name: str) -> list[str]:
    """Problems with a connector's sync_tools: only read-only tools may be synced (a sync never changes anything)."""
    cfg = get(settings, name)
    ro = {t["name"]: t["read_only"] for t in offered(cfg, cached(settings, name))}
    out = []
    for st in cfg.sync_tools:
        t = st.get("tool", "")
        if t not in ro:
            out.append(f"{t}: not offered by {name} (kbos connect test {name})")
        elif not ro[t]:
            out.append(f"{t}: changes things, so it can't be a sync tool")
    return out


async def sync(svc, name: str) -> dict:
    s = svc.settings
    cfg = get(s, name)
    if cfg.preset == "notebooklm":                 # walks notebooks → sources instead of fixed sync_tools
        from .notebooklm import sync as notebooklm_sync
        return await notebooklm_sync(svc, name)
    if cfg.preset in NATIVE:                      # gmail, claude-code: KBOS reads them itself, with their own watermarks
        return await native(cfg).sync(svc, name)
    why = blocked(s, cfg)
    if why:
        raise ConnectorError(f"{name}: {why}")
    problems = check_sync_tools(s, name)
    if problems:
        raise ConnectorError("; ".join(problems))
    k = svc.knowledge
    done = {"connector": name, "resources": 0, "tools": 0, "updated": 0, "errors": []}

    def save(title: str, text: str, source_id: str) -> None:
        r = k.ingest_text(title, text, source=f"connector:{name}", source_id=source_id, location=f"connector://{name}/{source_id}",
                          project=name)
        done["updated"] += r["result"] != "unchanged"

    if cfg.sync_resources:
        try:
            for res in await read_resources(cfg, cfg.sync_resources):
                save(f"{name}: {res['name']}", res["text"], res["uri"])
                done["resources"] += 1
        except ConnectorError as exc:
            done["errors"].append(str(exc))
    for st in cfg.sync_tools:
        args = st.get("args") or {}
        try:
            text = await call(cfg, st["tool"], args)
        except ConnectorError as exc:
            done["errors"].append(str(exc))
            continue
        save(f"{name}: {st.get('title') or st['tool']}", text, f"tool:{st['tool']}:{json.dumps(args, sort_keys=True)}")
        done["tools"] += 1
    from ..storage import activity
    activity(svc.db.conn, "ingest", f"{name}: synced {done['resources']} resource(s), {done['tools']} tool result(s)", done)
    return done


async def sync_all(svc) -> list[dict]:
    """Every usable connector that has something to sync (part of `kbos sync`)."""
    from . import all_connectors
    out = []
    for c in all_connectors(svc.settings):
        if (c.sync_resources or c.sync_tools or c.preset) and not blocked(svc.settings, c):
            try:
                out.append(await sync(svc, c.name))
            except ConnectorError as exc:
                out.append({"connector": c.name, "errors": [str(exc)]})
    return out
