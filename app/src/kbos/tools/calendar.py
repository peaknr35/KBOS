"""Calendar: a local calendar in SQLite, read-only iCal feeds, and (optional) Google Calendar.

create_event is idempotent: the same title+start never creates two events (eval case calendar-duplicate).
"""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timedelta

import httpx

from ..storage import new_id, now, rows, tx


def _day(d: str | None) -> date:
    return date.fromisoformat(d) if d else date.today()


def _norm_dt(value: str) -> str:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).isoformat(timespec="minutes")


def events_for_day(db, settings, d: str | None = None) -> list[dict]:
    day = _day(d).isoformat()
    return rows(db.conn.execute("SELECT * FROM calendar_events WHERE substr(start,1,10)=? ORDER BY start", (day,)).fetchall())


async def list_events(svc, d: str | None = None) -> list[dict]:
    from ..privacy import outbound
    events = events_for_day(svc.db, svc.settings, d)
    for url in svc.settings.calendar.ics_feeds if not outbound(svc.settings, "calendar") else []:   # M64: local = no fetch
        try:
            events += await _ics_events(svc, url, _day(d))
        except Exception:  # noqa: BLE001 - one bad feed shouldn't hide the rest
            continue
    if svc.settings.calendar.google_enabled and not outbound(svc.settings, "google"):
        from ..integrations.google import google_events
        events += await google_events(svc, _day(d))
    return sorted(events, key=lambda e: e["start"])


async def create_event(svc, title: str, start: str, end: str | None = None, location: str = "", notes: str = "") -> dict:
    start = _norm_dt(start)
    end = _norm_dt(end) if end else (datetime.fromisoformat(start) + timedelta(hours=1)).isoformat(timespec="minutes")
    key = "cal:" + hashlib.sha256(f"{title.strip().lower()}|{start}".encode()).hexdigest()[:24]
    conn = svc.db.conn
    done = conn.execute("SELECT result FROM idempotency WHERE key=?", (key,)).fetchone()
    if done:
        return {**json.loads(done[0]), "duplicate": True}
    external_id, source = None, "local"
    if svc.settings.calendar.google_enabled:
        from ..integrations.google import google_create_event
        external_id = await google_create_event(svc, title, start, end, location, notes, request_id=key)
        source = "google"
    ev = {"id": new_id("cal"), "title": title, "start": start, "end": end, "location": location, "notes": notes, "source": source}
    with tx(conn):
        conn.execute("INSERT INTO calendar_events VALUES (?,?,?,?,?,?,?,?,?)",
                     (ev["id"], title, start, end, location, notes, source, external_id, now()))
        conn.execute("INSERT INTO idempotency VALUES (?,?,?)", (key, json.dumps(ev), now()))
    return ev


async def _ics_events(svc, url: str, day: date) -> list[dict]:
    async with httpx.AsyncClient(transport=svc.transport, timeout=15) as c:
        text = (await c.get(url)).text
    out, cur = [], None
    for raw in text.replace("\r\n ", "").splitlines():
        line = raw.strip()
        if line == "BEGIN:VEVENT":
            cur = {}
        elif line == "END:VEVENT" and cur is not None:
            if cur.get("start", "").startswith(day.isoformat()):
                out.append({"id": cur.get("uid", ""), "title": cur.get("summary", ""), "start": cur["start"], "end": cur.get("end", ""),
                            "location": cur.get("location", ""), "source": "ics"})
            cur = None
        elif cur is not None and ":" in line:
            k, _, v = line.partition(":")
            k = k.split(";")[0].upper()
            if k in ("DTSTART", "DTEND"):
                v = _ics_dt(v)
            cur[{"DTSTART": "start", "DTEND": "end", "SUMMARY": "summary", "LOCATION": "location", "UID": "uid"}.get(k, k.lower())] = v
    return out


def _ics_dt(v: str) -> str:
    v = v.rstrip("Z")
    try:
        if "T" in v:
            return datetime.strptime(v[:15], "%Y%m%dT%H%M%S").isoformat(timespec="minutes")
        return datetime.strptime(v[:8], "%Y%m%d").date().isoformat()
    except ValueError:
        return v
