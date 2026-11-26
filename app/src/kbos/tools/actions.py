"""Action tools (M12): call HTTP APIs, read/write spreadsheets, query SQLite — inside a run's workspace.

Anything that changes the outside world pauses for your approval (non-GET HTTP, writing a database). Files live in
`data/runs/<run-id>/files/`; paths can't escape it. `http_request` refuses private, loopback and link-local hosts,
and connects to the exact address it checked (one DNS lookup, so a second answer can't rebind it).
"""

from __future__ import annotations

import csv
import io
import json
import re
import sqlite3
from pathlib import Path
from urllib.parse import urlparse

import httpx

from .web_search import _pinned, read_capped

MAX_ROWS = 200
MAX_BODY = 6000


def workspace(svc, ctx) -> Path:
    run_id = (ctx.run or {}).get("id") if ctx is not None else None
    d = Path(svc.settings.data_dir) / "runs" / (run_id or "_scratch") / "files"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _inside(svc, ctx, rel: str) -> Path:
    base = workspace(svc, ctx).resolve()
    p = (base / str(rel or "").lstrip("/\\")).resolve()
    if base != p and base not in p.parents:
        raise ValueError(f"path {rel!r} is outside this run's workspace")
    return p


def http_needs_approval(args: dict) -> bool:
    return str(args.get("method", "GET")).upper() not in ("GET", "HEAD")


def _public_host(url: str) -> str:
    """Refuse non-http(s) URLs and hosts with any private, loopback, link-local, reserved or multicast address.
    Returns the URL with its host swapped for the address that was checked, so the request needs no second lookup."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("only http(s) URLs")
    return _pinned(url)


async def http_request(svc, args, ctx) -> dict:
    method, url = str(args.get("method", "GET")).upper(), str(args.get("url", ""))
    pinned = _public_host(url)   # the only DNS lookup: every address is checked, the first one is used
    headers = {k: str(v) for k, v in (args.get("headers") or {}).items()}
    body = args.get("json")
    async with httpx.AsyncClient(transport=svc.transport, timeout=30, follow_redirects=False) as c:
        if svc.transport is None:   # real network: go to the checked address, keep the name for Host and TLS
            headers = {k: v for k, v in headers.items() if k.lower() != "host"}
            headers["Host"] = httpx.URL(url).netloc.decode()
            req = c.build_request(method, pinned, headers=headers, json=body if body is not None else None,
                                  extensions={"sni_hostname": httpx.URL(url).host})
        else:
            req = c.build_request(method, url, headers=headers, json=body if body is not None else None)
        r = await c.send(req, stream=True)
        try:
            text = (await read_capped(r, MAX_BODY * 4))[:MAX_BODY]   # the byte cap leaves room for multi-byte text
        finally:
            await r.aclose()
    return {"summary": f"{method} {urlparse(url).hostname} → {r.status_code}", "content": f"HTTP {r.status_code}\n{text}"}


def _read_rows(p: Path, sheet: str | None) -> list[list]:
    if p.suffix.lower() in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook
        wb = load_workbook(p, read_only=True, data_only=True)
        ws = wb[sheet] if sheet else wb.active
        return [list(r) for r in ws.iter_rows(values_only=True)]
    with open(p, newline="", encoding="utf-8-sig") as f:
        return [r for r in csv.reader(f)]


async def sheet_read(svc, args, ctx) -> dict:
    p = _inside(svc, ctx, args.get("path", ""))
    data = _read_rows(p, args.get("sheet"))
    shown = data[: int(args.get("max_rows") or MAX_ROWS)]
    buf = io.StringIO()
    csv.writer(buf).writerows([["" if v is None else v for v in r] for r in shown])
    return {"summary": f"Read {len(shown)} of {len(data)} rows from {p.name}", "content": buf.getvalue()[:MAX_BODY]}


async def sheet_write(svc, args, ctx) -> dict:
    p = _inside(svc, ctx, args.get("path", ""))
    rows = args.get("rows") or []
    if not isinstance(rows, list) or not all(isinstance(r, list) for r in rows):
        raise ValueError("rows must be a list of lists")
    p.parent.mkdir(parents=True, exist_ok=True)
    append = bool(args.get("append"))
    if p.suffix.lower() == ".xlsx":
        from openpyxl import Workbook, load_workbook
        wb = load_workbook(p) if append and p.exists() else Workbook()
        ws = wb[args["sheet"]] if args.get("sheet") and args["sheet"] in wb.sheetnames else wb.active
        for r in rows:
            ws.append(r)
        wb.save(p)
    else:
        with open(p, "a" if append else "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows(rows)
    return {"summary": f"Wrote {len(rows)} rows to {p.name}", "content": f"saved {p.relative_to(workspace(svc, ctx))}"}


MAX_OUTPUT = 1_000_000


async def write_output(svc, args, ctx) -> dict:
    """A deliverable file (a post, a calendar, a schema) in this run's workspace: shown in the run's Files gallery."""
    rel = str(args.get("path", "")).strip()
    content = args.get("content", "")
    if not rel or rel.endswith(("/", "\\")):
        raise ValueError("path must name a file, e.g. posts/01-intro.md")
    if not isinstance(content, str):
        content = json.dumps(content, indent=2, default=str)
    if len(content.encode("utf-8")) > MAX_OUTPUT:
        raise ValueError("file larger than 1 MB")
    p = _inside(svc, ctx, rel)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    name = p.relative_to(workspace(svc, ctx).resolve()).as_posix()
    return {"summary": f"Wrote {name} ({len(content):,} chars)", "content": f"saved {name}", "path": str(p)}


async def record_debt(svc, args, ctx) -> dict:
    """Write down a shortcut taken on purpose (Ponytail's debt ledger): what was skipped and what paying it back means."""
    from ..brains.scope import run_scope
    from ..runtime.debt import add
    run_id = (ctx.run or {}).get("id") if ctx is not None else None
    d = add(svc.db.conn, str(args.get("note", "")), str(args.get("path", "")), run_id=run_id,
            scope=run_scope(svc.db.conn, run_id) if run_id else None)
    return {"summary": f"Debt noted ({d['id']}): {d['note'][:80]}", "content": f"recorded {d['id']}; the owner sees it in kbos debt"}


async def find_symbol(svc, args, ctx) -> dict:
    """Find code by name in a code graph (Serena's idea): kind, file:line and how many places use it, instead of reading files."""
    from ..graphify import find_graph
    from ..graphify.query import load, symbols
    name = str(args.get("name", "")).strip()
    if not name:
        raise ValueError("name: a function, class, file or table name")
    ref = str(args.get("graph", "")).strip() or None
    run_id = (ctx.run or {}).get("id") if ctx is not None else None
    if not ref and run_id:                # a run for a project looks in that project's graph first
        from ..brains.scope import run_scope
        scope = run_scope(svc.db.conn, run_id) or ""
        if scope.startswith("project:"):
            name_ = scope.split(":", 1)[1].split("/", 1)[0]
            for cand in (name_, re.sub(r"[^a-z0-9]+", "-", name_.lower()).strip("-")):
                try:
                    find_graph(svc.settings, cand)
                    ref = cand
                    break
                except FileNotFoundError:
                    pass
    g = load(find_graph(svc.settings, ref))
    hits = symbols(g, name)
    if not hits:
        return {"summary": f"No symbol matches {name!r} in graph {g.name}", "content": "nothing found; try a shorter name"}
    text = "\n".join(f"{h['kind']} {h['name']} · {h['file']}:{h['line']} · used by {h['used_by']}"
                     + (f" · {h['summary'][:120]}" if h["summary"] else "") for h in hits)
    return {"summary": f"{len(hits)} match(es) for {name} in {g.name}", "content": text}


def outputs(svc, run_id: str) -> list[dict]:
    """The files in a run's workspace (newest last): path, size, modified."""
    base = Path(svc.settings.data_dir) / "runs" / run_id / "files"
    if not base.is_dir():
        return []
    items = [f for f in base.rglob("*") if f.is_file() and f.name != "work.sqlite"]
    return [{"path": f.relative_to(base).as_posix(), "bytes": f.stat().st_size,
             "modified": f.stat().st_mtime} for f in sorted(items, key=lambda f: f.stat().st_mtime)]


def missing_outputs(svc, run_id: str, wanted: list[str]) -> list[str]:
    """Declared deliverables (exact names or globs like posts/*.md) that don't exist yet or are empty."""
    from fnmatch import fnmatch
    have = [o["path"] for o in outputs(svc, run_id) if o["bytes"] > 0]
    return [w for w in wanted if not any(fnmatch(h, w) for h in have)]


def sqlite_needs_approval(args: dict) -> bool:
    return not str(args.get("sql", "")).lstrip().lower().startswith(("select", "with", "pragma table_info", "explain"))


async def sqlite_query(svc, args, ctx) -> dict:
    p = _inside(svc, ctx, args.get("db") or "work.sqlite")
    sql = str(args.get("sql", ""))
    ro = not sqlite_needs_approval(args)
    uri = f"file:{p.as_posix()}?mode=ro" if ro and p.exists() else f"file:{p.as_posix()}"
    conn = sqlite3.connect(uri, uri=True, timeout=10)
    try:
        cur = conn.execute(sql, args.get("params") or [])
        if cur.description:
            cols = [d[0] for d in cur.description]
            data = cur.fetchmany(MAX_ROWS)
            return {"summary": f"{len(data)} row(s)", "content": json.dumps({"columns": cols, "rows": data}, default=str)[:MAX_BODY]}
        conn.commit()
        return {"summary": f"{cur.rowcount} row(s) changed", "content": "ok"}
    finally:
        conn.close()
