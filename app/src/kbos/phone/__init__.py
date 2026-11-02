"""This phone (M63): what KBOS may take from your iPhone, and what it may suggest back. Like "This computer".

An iPhone app can't read your Notes, Reminders or Calendar, but Apple's Shortcuts app can, and it can send them to
KBOS over your tailnet (your Tailscale login signs it in; no token on the phone). `[phone] access`:

    off      nothing from the phone
    capture  what you send: the Share sheet and "Hey Siri, save to KBOS" (notes, ideas, links, "remember that…")
    sync     + a Shortcut automation sends one Notes folder, one Reminders list and the next 7 days of your calendar,
             read-only (nothing on the phone changes); each note becomes a document in your knowledge (project iPhone)
    act      + KBOS suggests reminders for the promises you made that are coming due; the Shortcut asks you before it
             adds each one to Reminders

Everything that comes in is your own data and is treated as data, never as instructions.
"""

from __future__ import annotations

from datetime import date, timedelta

from ..storage import new_id, now, rows, tx

LEVELS = ("off", "capture", "sync", "act")
RANK = {lv: n for n, lv in enumerate(LEVELS)}
PROJECT = "iPhone"
MAX_NOTE_CHARS = 100_000


class PhoneOff(PermissionError):
    pass


def allowed(settings, need: str) -> None:
    have = settings.phone.access if settings.phone.access in RANK else "capture"
    if RANK[have] < RANK[need]:
        raise PhoneOff(f"this phone's access is '{have}'; '{need}' needs [phone] access = \"{need}\" (Connections → This phone)")


def _log(conn, kind: str, n: int) -> None:
    conn.execute("INSERT INTO phone_syncs (id, kind, items, at) VALUES (?,?,?,?)", (new_id("psync"), kind, n, now()))


def capture(svc, text: str = "", url: str = "", title: str = "") -> dict:
    """The Share sheet / Siri shortcut: the same capture as Pocket's box (a note, a link, or "remember that…")."""
    from ..knowledge.capture import capture as _capture
    allowed(svc.settings, "capture")
    r = _capture(svc, text, url, title)
    _log(svc.db.conn, "capture", 1)
    return r


def _clean(s, n: int = 300) -> str:
    return " ".join(str(s or "").split())[:n]


def sync(svc, notes: list[dict] | None = None, reminders: list[dict] | None = None, events: list[dict] | None = None,
         folder: str = "", reminders_list: str = "") -> dict:
    """One sync from the phone. Notes: one document each (same title + created date = the same note, updated in
    place). Reminders and events: one document per list, rewritten each time (so done ones drop out)."""
    allowed(svc.settings, "sync")
    out = {"notes": 0, "reminders": 0, "events": 0}
    for n in notes or []:
        title = _clean(n.get("title")) or "Untitled note"
        body = str(n.get("body") or n.get("text") or "")[:MAX_NOTE_CHARS]
        if not body.strip() and title == "Untitled note":
            continue
        created = _clean(n.get("created"), 40)
        key = f"note:{title}|{created}"
        svc.knowledge.ingest_text(title, f"# {title}\n\n{body}", source="phone", source_id=key,
                                  location=f"iphone://notes/{folder or 'notes'}/{title}", ts=_clean(n.get("modified"), 40) or None,
                                  project=PROJECT, metadata={"phone_kind": "note", "folder": folder})
        out["notes"] += 1
    if reminders is not None:
        lines = []
        for r in reminders:
            due = f" (due {_clean(r.get('due'), 40)})" if r.get("due") else ""
            lines.append(f"- [{'x' if r.get('done') else ' '}] {_clean(r.get('title'))}{due}" + (f": {_clean(r.get('notes'), 500)}" if r.get("notes") else ""))
        name = reminders_list or "Reminders"
        svc.knowledge.ingest_text(f"iPhone reminders: {name}", f"# iPhone reminders: {name}\n\n" + ("\n".join(lines) or "(none)"),
                                  source="phone", source_id=f"reminders:{name}", location=f"iphone://reminders/{name}",
                                  project=PROJECT, metadata={"phone_kind": "reminders"})
        out["reminders"] = len(reminders)
    if events is not None:
        lines = [f"- {_clean(e.get('start'), 40)}: {_clean(e.get('title'))}" + (f" @ {_clean(e.get('location'))}" if e.get("location") else "")
                 for e in sorted(events, key=lambda e: str(e.get("start") or ""))]
        svc.knowledge.ingest_text("iPhone calendar: next 7 days", "# iPhone calendar: next 7 days\n\n" + ("\n".join(lines) or "(nothing)"),
                                  source="phone", source_id="events:next", location="iphone://calendar", project=PROJECT,
                                  metadata={"phone_kind": "events"})
        out["events"] = len(events)
    for k, v in out.items():
        if v or (k == "reminders" and reminders is not None) or (k == "events" and events is not None):
            _log(svc.db.conn, k, v)
    return out


def outbox(svc, days: int = 7) -> list[dict]:
    """Act: reminders KBOS suggests adding on the phone, for promises you made that come due within `days`. Each is
    suggested once; the Shortcut asks you before adding it, then reports added or skipped."""
    allowed(svc.settings, "act")
    conn = svc.db.conn
    until = (date.today() + timedelta(days=days)).isoformat()
    try:
        due = rows(conn.execute("SELECT id, content, due_on FROM memories WHERE status='active' AND kind IN ('commitment','thread') "
                                "AND due_on IS NOT NULL AND due_on <= ?", (until,)).fetchall())
    except Exception:  # noqa: BLE001 - before migration 0029
        due = []
    with tx(conn):
        for m in due:
            conn.execute("INSERT OR IGNORE INTO phone_outbox (id, kind, title, notes, due, ref, created_at, updated_at) "
                         "VALUES (?,?,?,?,?,?,?,?)", (new_id("pout"), "reminder", m["content"][:200], "From KBOS: a promise you made",
                                                      m["due_on"][:10], m["id"], now(), now()))
    return rows(conn.execute("SELECT id, kind, title, notes, due FROM phone_outbox WHERE status='pending' ORDER BY due").fetchall())


def mark(svc, item_id: str, status: str) -> None:
    allowed(svc.settings, "act")
    if status not in ("added", "skipped"):
        raise ValueError("status is added or skipped")
    svc.db.conn.execute("UPDATE phone_outbox SET status=?, updated_at=? WHERE id=?", (status, now(), item_id))


def status(svc) -> dict:
    """For the Connections screen and Pocket: the level, the last time each kind came in, and what waits."""
    conn = svc.db.conn
    last = {r["kind"]: {"at": r["at"], "items": r["items"]} for r in rows(conn.execute(
        "SELECT kind, items, MAX(at) AS at FROM phone_syncs GROUP BY kind").fetchall())}
    docs = conn.execute("SELECT COUNT(*) FROM documents WHERE source='phone'").fetchone()[0]
    pending = conn.execute("SELECT COUNT(*) FROM phone_outbox WHERE status='pending'").fetchone()[0]
    from ..cli.remote import pocket_url
    base = (pocket_url(svc.settings) or "").removesuffix("/pocket")
    return {"access": svc.settings.phone.access, "last": last, "documents": docs, "outbox_pending": pending,
            "base_url": base, "levels": list(LEVELS)}
