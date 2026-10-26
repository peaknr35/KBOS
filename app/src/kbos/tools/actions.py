"""Action tools (M12): call HTTP APIs, read/write spreadsheets, query SQLite — inside a run's workspace.

Anything that changes the outside world pauses for your approval (non-GET HTTP, writing a database). Files live in
`data/runs/<run-id>/files/`; paths can't escape it. `http_request` refuses private, loopback and link-local hosts.
"""

from __future__ import annotations

import csv
import io
import ipaddress
import json
import socket
import sqlite3
from pathlib import Path
from urllib.parse import urlparse

import httpx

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


def _public_host(url: str) -> None:
    host = urlparse(url).hostname or ""
    if urlparse(url).scheme not in ("http", "https") or not host:
        raise ValueError("only http(s) URLs")
    for info in socket.getaddrinfo(host, None):
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise ValueError(f"{host} resolves to a private address — refused")


async def http_request(svc, args, ctx) -> dict:
    method, url = str(args.get("method", "GET")).upper(), str(args.get("url", ""))
    _public_host(url)
    body = args.get("json")
    async with httpx.AsyncClient(transport=svc.transport, timeout=30, follow_redirects=False) as c:
        r = await c.request(method, url, headers={k: str(v) for k, v in (args.get("headers") or {}).items()},
                            json=body if body is not None else None)
    text = r.text[:MAX_BODY]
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
