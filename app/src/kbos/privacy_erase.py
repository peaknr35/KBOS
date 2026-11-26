"""Erase everything about one person (M65): a preview first, then a delete, then a receipt that holds no personal data.

    find(svc, name)                 everything that mentions the name, per kind: memories, conversations, documents
                                    (incl. wiki pages), decisions, approved answers, cached answers, board, episodes,
                                    voice turns, calendar, phone, activity lines, board people
    erase(svc, name, documents=…)   deletes all of it; documents only the ones you name (a meeting note that mentions
                                    someone is often yours to keep), or "all"
    receipt                         data/erasure/<id>.json: what kinds and how many, the ids, the name only as a salted
                                    hash, and what it could not reach (backups, the original files in your folders)

Only you erase: a CLI command and an API route with the preview's token. No MCP tool, agent or worker can.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from .storage import new_id, now

# kind -> (table, id column, label column, text columns searched)
KINDS = {
    "memories": ("memories", "id", "content", ("content",)),
    "decisions": ("decisions", "id", "title", ("title", "question", "conclusion", "outcome")),
    "approved answers": ("approved_answers", "id", "question", ("question", "answer")),
    "cached answers": ("answer_cache", "key", "question", ("question", "answer")),
    "board cards": ("board_tasks", "id", "title", ("title", "brief")),
    "board comments": ("board_comments", "id", "body", ("body",)),
    "board people": ("people", "id", "name", ("name", "contact")),
    "episodes": ("episodes", "id", "task", ("task", "outcome", "feedback")),
    "voice turns": ("voice_turns", "id", "transcript", ("transcript", "reply")),
    "calendar events": ("calendar_events", "id", "title", ("title", "notes", "location")),
    "phone suggestions": ("phone_outbox", "id", "title", ("title", "notes")),
    "activity lines": ("events", "id", "message", ("message",)),
    "standing questions": ("standing_questions", "id", "question", ("question", "answer", "proposed_answer")),
    "capsules": ("capsules", "id", "title", ("title", "items")),
}


def _like(name: str) -> str:
    return "%" + name.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def _rows(conn, table: str, idc: str, label: str, cols: tuple[str, ...], name: str) -> list[dict]:
    try:
        have = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
    except Exception:  # noqa: BLE001
        return []
    cols = tuple(c for c in cols if c in have)
    if not cols or idc not in have:
        return []
    where = " OR ".join(f"{c} LIKE ? ESCAPE '\\'" for c in cols)
    q = f"SELECT {idc}, {label if label in have else idc} FROM {table} WHERE {where} LIMIT 5000"
    return [{"id": str(r[0]), "label": str(r[1] or "")[:80]} for r in conn.execute(q, [_like(name)] * len(cols))]


def find(svc, name: str) -> dict:
    name = " ".join((name or "").split())
    if len(name) < 3:
        raise ValueError("give the person's name (at least 3 characters)")
    conn, out = svc.db.conn, {}
    for kind, (table, idc, label, cols) in KINDS.items():
        found = _rows(conn, table, idc, label, cols, name)
        if found:
            out[kind] = found
    convs = {r[0]: r[1] for r in conn.execute(
        "SELECT DISTINCT c.id, c.title FROM conversations c JOIN messages m ON m.conversation_id=c.id "
        "WHERE m.content LIKE ? ESCAPE '\\' LIMIT 5000", (_like(name),))}
    try:
        convs |= {r[0]: r[1] for r in conn.execute(
            "SELECT s.conversation_id, c.title FROM conversation_summaries s JOIN conversations c ON c.id=s.conversation_id "
            "WHERE s.summary LIKE ? ESCAPE '\\'", (_like(name),))}
    except Exception:  # noqa: BLE001 - before migration 0037
        pass
    if convs:
        out["conversations"] = [{"id": k, "label": (v or "")[:80]} for k, v in convs.items()]
    docs = {r[0]: (r[1], r[2], r[3]) for r in conn.execute(
        "SELECT DISTINCT d.id, d.title, d.source, d.source_id FROM documents d LEFT JOIN chunks c ON c.document_id=d.id "
        "WHERE d.title LIKE ? ESCAPE '\\' OR c.text LIKE ? ESCAPE '\\' LIMIT 5000", (_like(name), _like(name)))}
    if docs:
        out["documents"] = [{"id": k, "label": v[0][:80], "source": v[1], "source_id": v[2]} for k, v in docs.items()]
    return {"name": name, "found": out, "total": sum(len(v) for v in out.values()), "token": token(name, out)}


def token(name: str, found: dict) -> str:
    """The preview you saw: an erase only goes ahead with the token of an unchanged preview."""
    ids = sorted(f"{k}:{x['id']}" for k, v in found.items() for x in v)
    return hashlib.sha256(("\n".join([name.lower(), *ids])).encode()).hexdigest()[:16]


def erase(svc, name: str, confirm: str, documents: list[str] | str = ()) -> dict:
    """Delete what the preview found. documents: ids to delete, or "all"; the rest are kept and listed."""
    pre = find(svc, name)
    if confirm != pre["token"]:
        raise ValueError("the preview changed (or the token is wrong): run the preview again")
    conn, f = svc.db.conn, pre["found"]
    done: dict[str, list[str]] = {}
    for m in f.get("memories", []):
        svc.memory.forget(m["id"], purge=True)
    done["memories"] = [m["id"] for m in f.get("memories", [])]
    for c in f.get("conversations", []):
        delete_conversation(conn, c["id"])
    done["conversations"] = [c["id"] for c in f.get("conversations", [])]
    picked = [d for d in f.get("documents", []) if documents == "all" or d["id"] in documents]
    for d in picked:
        if d.get("source") == "wiki" and getattr(svc, "wiki", None) is not None:
            svc.wiki.delete_page(d["source_id"])            # the vault page and its index entry
        else:
            svc.knowledge.delete_document(d["id"])
    done["documents"] = [d["id"] for d in picked]
    if f.get("capsules"):                                   # M68: their share links and grants end with them
        from . import capsules
        for c in f["capsules"]:
            capsules.revoke(conn, c["id"], purge=True)
    for kind, (table, idc, _l, _c) in KINDS.items():
        if kind == "memories" or kind not in f:
            continue
        ids = [x["id"] for x in f[kind]]
        conn.executemany(f"DELETE FROM {table} WHERE {idc}=?", [(i,) for i in ids])
        done[kind] = ids
    kept = [d for d in f.get("documents", []) if d not in picked]
    return _receipt(svc, name, done, kept)


def delete_conversation(conn, conversation_id: str) -> None:
    """A whole conversation and everything derived from it: its messages (cascade) and its rolling summary."""
    try:
        conn.execute("DELETE FROM conversation_summaries WHERE conversation_id=?", (conversation_id,))
    except Exception:  # noqa: BLE001 - before migration 0037
        pass
    conn.execute("DELETE FROM conversations WHERE id=?", (conversation_id,))


def _receipt(svc, name: str, done: dict, kept: list[dict]) -> dict:
    salt = os.urandom(8).hex()
    data_dir = Path(svc.settings.data_dir)
    backups = sorted(p.name for p in (data_dir / "backups").glob("*.sqlite*")) if (data_dir / "backups").is_dir() else []
    rec = {"id": new_id("erase"), "at": now(), "name_sha256": hashlib.sha256((salt + name.lower()).encode()).hexdigest(),
           "salt": salt, "removed": {k: len(v) for k, v in done.items() if v}, "ids": {k: v for k, v in done.items() if v},
           "documents_kept": [d["id"] for d in kept],
           "not_reached": {"local backups": backups,
                           "telegram backups": "your encrypted Telegram backups, until they age out (kbos store list)",
                           "original files": "the files in your synced folders that documents were imported from"}}
    out = data_dir / "erasure"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{rec['id']}.json").write_text(json.dumps(rec, indent=1), encoding="utf-8")
    rec["path"] = str(out / f"{rec['id']}.json")
    return rec
