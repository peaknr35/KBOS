"""Email triage and drafts (M73 part 6). Read-only and drafts only: KBOS never sends, never books.

Triage sorts the Gmail threads KBOS has synced (documents with source `gmail`) by sender, using rules learned from the
owner's corrections: `kbos email label <sender or @domain> important|later|ignore` writes a rule, and the next triage
uses it. A sender with no rule is `new`. Senders who are already contacts are marked. The rules live in one JSON file
in the data folder.

A draft is a text file in `<data>/drafts/` with To, Subject and your words, for you to copy into your mail app and
send yourself. There is no code here that sends anything. With `--propose`, an important sender who isn't a contact
becomes a proposed person (source `email`), waiting for your yes.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from email.utils import parseaddr
from pathlib import Path

from ..storage.atomic import atomic_write_text
from . import vocab as V
from .store import NEW_PERSON, World


def _rules(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except ValueError:
        data = {}
    return {"senders": data.get("senders", {}), "domains": data.get("domains", {})}


def learn(path: Path, who: str, label: str) -> dict:
    """The owner's correction becomes a rule: `sam@example.com` or `@example.com`."""
    if label not in V.EMAIL_LABELS:
        raise ValueError(f"label is one of {', '.join(V.EMAIL_LABELS)}")
    who = who.strip().lower()
    if not re.fullmatch(r"([\w.+-]+)?@[\w-]+(\.[\w-]+)+", who):
        raise ValueError("give an address (sam@example.com) or a domain (@example.com)")
    rules = _rules(path)
    (rules["domains"] if who.startswith("@") else rules["senders"])[who.lstrip("@") if who.startswith("@") else who] = label
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(path, json.dumps(rules, indent=2) + "\n")
    return rules


def label_for(rules: dict, address: str) -> str:
    address = address.lower()
    if address in rules["senders"]:
        return rules["senders"][address]
    return rules["domains"].get(address.rsplit("@", 1)[-1], V.NEW_SENDER)


def triage(conn, rules_path: Path, days: int = 7, limit: int = 200) -> dict[str, list[dict]]:
    """{label: [{id, subject, sender, address, ts, contact}]} for synced threads from the last `days` days."""
    rules = _rules(rules_path)
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
    known = {r[0].lower() for r in conn.execute("SELECT value FROM world_identifiers WHERE kind=?", (V.IDENTIFIER_KINDS[0],))}
    out: dict[str, list[dict]] = {k: [] for k in (*V.EMAIL_LABELS, V.NEW_SENDER)}
    for r in conn.execute("SELECT id, title, ts, metadata FROM documents WHERE source='gmail' AND ts >= ? "
                          "ORDER BY ts DESC LIMIT ?", (since, limit)):
        meta = json.loads(r["metadata"] or "{}")
        name, address = parseaddr(meta.get("from", ""))
        out[label_for(rules, address)].append({"id": r["id"], "subject": r["title"], "sender": name or address,
                                               "address": address.lower(), "ts": r["ts"],
                                               "contact": address.lower() in known})
    return out


def propose_senders(world: World, sorted_mail: dict[str, list[dict]]) -> list[str]:
    """Important senders who aren't contacts yet, as proposed people (never added without the owner's yes)."""
    out, seen = [], set()
    for m in sorted_mail.get(V.EMAIL_LABELS[0], []):
        if m["contact"] or not m["address"] or m["address"] in seen:
            continue
        seen.add(m["address"])
        r = world.write(NEW_PERSON, {"name": m["sender"], "emails": [m["address"]]}, source=V.EMAIL_SRC,
                        why=f"wrote to you: {m['subject'][:80]}", source_ref=m["id"])
        out.append(r.proposal)
    return out


def draft(conn, drafts_dir: Path, document_id: str, say: str) -> Path:
    """A reply draft as a text file. It is never sent: you copy it into your mail app."""
    r = conn.execute("SELECT title, metadata FROM documents WHERE id=? AND source='gmail'", (document_id,)).fetchone()
    if not r:
        raise ValueError(f"no synced email {document_id} (kbos email triage lists them)")
    meta = json.loads(r["metadata"] or "{}")
    name, address = parseaddr(meta.get("from", ""))
    subject = r["title"] if r["title"].lower().startswith("re:") else f"Re: {r['title']}"
    first = (name or "").split(" ")[0] or "there"
    body = f"To: {address}\nSubject: {subject}\n\nHi {first},\n\n{say.strip()}\n\nBest,\n"
    drafts_dir.mkdir(parents=True, exist_ok=True)
    path = drafts_dir / f"{document_id}.md"
    atomic_write_text(path, body)
    return path
