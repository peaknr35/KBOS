"""Memory you own (M60): everything memory holds, in plain files you can read, keep, or take elsewhere.

    to_json(conn)            one dict: memories (every status, so history comes too), their sources, the decision
                             history (memory_events), approved claims and approved answers
    write(conn, path, fmt)   "json": one file · "md": a folder, one Markdown file per memory, grouped by kind, with
                             YAML frontmatter (id, kind, status, trust, confidence, dates, sources, history)
    restore(conn, data)      the other way: a KBOS export back into a KBOS database, exactly as it was (ids, statuses,
                             history). Re-running is safe: rows that already exist are left alone.

`kbos import-memory <file or folder>` recognises both formats (memory/semantic/importers.py). Secrets were never
stored, so none are exported; your settings and .env are not part of it.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

from ..storage import now, rows, tx

FORMAT = "kbos-memory"
VERSION = 1
MARKER = "kbos-memory.md"              # the index file that marks a Markdown export folder
FRONT = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?", re.S)


def _table(conn, name: str) -> list[dict]:
    try:
        return rows(conn.execute(f"SELECT * FROM {name}").fetchall())
    except Exception:  # noqa: BLE001 - a table from a later migration
        return []


def to_json(conn) -> dict:
    claims = [c for c in _table(conn, "claims") if c.get("status") == "approved"]
    return {"format": FORMAT, "version": VERSION, "exported_at": now(),
            "memories": _table(conn, "memories"), "sources": _table(conn, "memory_sources"),
            "history": _table(conn, "memory_events"), "claims": claims,
            "approved_answers": [a for a in _table(conn, "approved_answers") if a.get("status") == "approved"]}


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:50] or "memory"


def write(conn, path: str | Path, fmt: str = "json") -> dict:
    data = to_json(conn)
    p = Path(path)
    if fmt == "json":
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    else:
        _write_md(p, data)
    return {"path": str(p), "memories": len(data["memories"]), "sources": len(data["sources"]), "events": len(data["history"])}


def _write_md(folder: Path, data: dict) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    srcs: dict[str, list] = {}
    for s in data["sources"]:
        srcs.setdefault(s["memory_id"], []).append({k: s[k] for k in ("source_type", "source_id", "excerpt", "created_at")})
    hist: dict[str, list] = {}
    for e in data["history"]:
        hist.setdefault(e["memory_id"], []).append({k: e.get(k) for k in ("id", "event", "related_id", "actor", "note", "at")})
    counts: dict[str, int] = {}
    for m in data["memories"]:
        kind = m.get("kind") or "note"
        counts[kind] = counts.get(kind, 0) + 1
        front = {k: v for k, v in m.items() if k not in ("content", "norm") and v not in (None, "")}
        front["sources"], front["history"] = srcs.get(m["id"], []), hist.get(m["id"], [])
        d = folder / kind
        d.mkdir(exist_ok=True)
        body = f"---\n{yaml.safe_dump(front, allow_unicode=True, sort_keys=False)}---\n\n{m['content']}\n"
        (d / f"{_slug(m['content'])}-{m['id'][-8:]}.md").write_text(body, encoding="utf-8")
    index = [f"# Memory export ({data['exported_at'][:10]})", "",
             "Exported from KBOS. One file per memory, by kind; the frontmatter holds its status, trust, dates, sources and",
             "history. Bring it back with `kbos import-memory <this folder>`.", ""]
    index += [f"- {k}: {n}" for k, n in sorted(counts.items())]
    extra = {"format": FORMAT, "version": VERSION, "exported_at": data["exported_at"],
             "claims": data["claims"], "approved_answers": data["approved_answers"]}
    (folder / MARKER).write_text(f"---\n{yaml.safe_dump(extra, allow_unicode=True, sort_keys=False)}---\n\n" + "\n".join(index) + "\n",
                                 encoding="utf-8")


def read_md(folder: str | Path) -> dict:
    """A Markdown export folder back into the JSON shape."""
    folder = Path(folder)
    head = FRONT.match((folder / MARKER).read_text(encoding="utf-8"))
    extra = yaml.safe_load(head.group(1)) if head else {}
    data = {"format": FORMAT, "version": extra.get("version", VERSION), "memories": [], "sources": [], "history": [],
            "claims": extra.get("claims") or [], "approved_answers": extra.get("approved_answers") or []}
    for f in sorted(folder.rglob("*.md")):
        if f.name == MARKER:
            continue
        raw = f.read_text(encoding="utf-8")
        m = FRONT.match(raw)
        if not m:
            continue
        front = yaml.safe_load(m.group(1)) or {}
        content = raw[m.end():].strip()
        for s in front.pop("sources", []) or []:
            data["sources"].append({"memory_id": front["id"], **s})
        for e in front.pop("history", []) or []:
            data["history"].append({"memory_id": front["id"], **e})
        data["memories"].append({**front, "content": content})
    return data


def _columns(conn, table: str) -> list[str]:
    return [r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]


def _insert(conn, table: str, items: list[dict]) -> int:
    cols = _columns(conn, table)
    if not cols:
        return 0
    n = 0
    for it in items:
        keys = [k for k in it if k in cols]
        vals = [json.dumps(it[k]) if isinstance(it[k], (dict, list)) else it[k] for k in keys]
        cur = conn.execute(f"INSERT OR IGNORE INTO {table} ({','.join(keys)}) VALUES ({','.join('?' * len(keys))})", vals)
        n += cur.rowcount
    return n


def restore(conn, data: dict) -> dict:
    """A KBOS export back into this database, unchanged: same ids, statuses and history."""
    from .metamemory.admission import normalize, search_words
    if data.get("format") != FORMAT:
        raise ValueError("not a KBOS memory export")
    mems = [{**m, "norm": m.get("norm") or normalize(m["content"])} for m in data["memories"]]
    with tx(conn):
        added = _insert(conn, "memories", mems)
        for m in mems:
            if m.get("status") in ("active", "proposed", "conflict") and not conn.execute(
                    "SELECT 1 FROM memories_fts WHERE id=?", (m["id"],)).fetchone():
                conn.execute("INSERT INTO memories_fts (id, content, subject) VALUES (?,?,?)",
                             (m["id"], m["content"], search_words(m.get("subject") or "")))
        sources = _insert(conn, "memory_sources", data.get("sources") or [])
        events = _insert(conn, "memory_events", data.get("history") or [])
        answers = _insert(conn, "approved_answers", data.get("approved_answers") or [])
    return {"memories": added, "sources": sources, "events": events, "approved_answers": answers,
            "claims_note": "claims are rebuilt from memories: kbos claims build"}
