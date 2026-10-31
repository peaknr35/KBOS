"""KBOS speaks up on its own (M47): what is worth saying, when, and where.

Every minute `pass_once` asks the collectors (collect.py) what could be said: promises coming due, work waiting on you,
a meeting about to start, patterns sleep noticed. Each candidate becomes one `nudges` row (its fingerprint makes sure
nothing is said twice), ranked by urgency, how soon it's due and how you reacted to that kind before. Then:
- urgent ones are said now; others follow `[proactive] mode` (few = at most max_per_day, digests = held for the
  morning/evening digest, all = no cap); quiet hours (`[notify] quiet`) hold everything but an imminent meeting;
- every nudge shows on the home screen; urgent ones also go to your Telegram and the browser (`route`).
Each nudge carries actions with a tier (after OpenJarvis's approval store): trivial work (meeting prep on a local
model) runs by itself when `act = "local"`; a low-tier action asks until you tap "Always"; a high-tier one (anything
that spends money) always waits for your tap. "Less of this" lowers that kind's weight; acting raises it. KBOS only
ever messages you.
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timedelta, timezone

from ..storage import activity, now, row, rows
from .collect import Candidate, gather, prep_brief

log = logging.getLogger("kbos.proactive")
BASE = {"promise": 3.0, "meeting": 3.0, "waiting": 2.5, "pattern": 1.0, "digest": 0.0}
SILENT_BELOW = 0.3                  # a kind you've turned down this often isn't said at all
OPEN = ("new", "held", "shown", "later")
VERBS = ("do", "done", "later", "less", "always")


class NudgeError(ValueError):
    pass


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


def _local(at: datetime | None) -> datetime:
    return (at or datetime.now()).astimezone()


def _nudge(r: dict | None) -> dict | None:
    if r is None:
        return None
    r["actions"] = json.loads(r.pop("action") or "[]")
    r["channels"] = json.loads(r.get("channels") or "[]")
    r["urgent"] = bool(r["urgent"])
    return r


def get(conn, nid: int) -> dict | None:
    return _nudge(row(conn.execute("SELECT * FROM nudges WHERE id=?", (nid,)).fetchone()))


def listing(conn, status: tuple[str, ...] = ("shown", "later")) -> list[dict]:
    marks = ",".join("?" * len(status))
    return [_nudge(r) for r in rows(conn.execute(
        f"SELECT * FROM nudges WHERE status IN ({marks}) ORDER BY urgent DESC, COALESCE(shown_at, created_at) DESC, score DESC LIMIT 50",
        status).fetchall())]


# ---------------- what you taught it ----------------

def weight(conn, kind: str) -> float:
    r = conn.execute("SELECT weight FROM nudge_prefs WHERE key=?", (f"kind:{kind}",)).fetchone()
    return float(r[0]) if r else 1.0


def _set_weight(conn, kind: str, factor: float) -> None:
    w = max(0.1, min(2.0, weight(conn, kind) * factor))
    conn.execute("INSERT INTO nudge_prefs (key, weight, updated_at) VALUES (?,?,?) ON CONFLICT(key) DO UPDATE SET weight=?, updated_at=?",
                 (f"kind:{kind}", w, now(), w, now()))


def allowed(conn, action_type: str) -> str:
    r = conn.execute("SELECT decision FROM nudge_prefs WHERE key=?", (f"allow:{action_type}",)).fetchone()
    return r[0] if r else "ask"


def _allow(conn, action_type: str, decision: str) -> None:
    conn.execute("INSERT INTO nudge_prefs (key, decision, updated_at) VALUES (?,?,?) ON CONFLICT(key) DO UPDATE SET decision=?, updated_at=?",
                 (f"allow:{action_type}", decision, now(), decision, now()))


def score(conn, c: Candidate, at: datetime) -> float:
    s = BASE.get(c.kind, 1.0) + (2.0 if c.urgent else 0.0)
    if c.due_at:
        try:
            due = datetime.fromisoformat(c.due_at)
            hours = ((due if due.tzinfo else due.astimezone()) - at).total_seconds() / 3600 if "T" in c.due_at else 0
            s += 1.0 if hours <= 2 else 0.5 if hours <= 24 else 0.0
        except ValueError:
            pass
    return round(s * weight(conn, c.kind), 3)


# ---------------- offering, deciding, delivering ----------------

def offer(conn, c: Candidate, at: datetime) -> int | None:
    """Store a candidate once (by fingerprint). Returns its id when new."""
    sc = score(conn, c, at)
    actions = c.action if isinstance(c.action, list) else ([c.action] if c.action else [])
    cur = conn.execute(
        "INSERT INTO nudges (kind, title, body, urgent, due_at, action, source, fingerprint, status, score, created_at, updated_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(fingerprint) DO NOTHING",
        (c.kind, c.title[:300], c.body[:4000], int(c.urgent), c.due_at, json.dumps(actions), c.source, c.fingerprint,
         "dismissed" if weight(conn, c.kind) < SILENT_BELOW and not c.urgent else "new", sc, _iso(at), _iso(at)))
    return cur.lastrowid if cur.rowcount else None


def _midnight(at: datetime) -> str:
    return _iso(at.replace(hour=0, minute=0, second=0, microsecond=0))


def said_today(conn, at: datetime) -> int:
    """Non-urgent nudges said today (urgent ones and digests never use up the day's cap)."""
    return conn.execute("SELECT COUNT(*) FROM nudges WHERE kind != 'digest' AND urgent=0 AND shown_at >= ? AND channels NOT LIKE '%\"digest\"%'",
                        (_midnight(at),)).fetchone()[0]


def channels_for(svc, n: dict) -> list[str]:
    s = svc.settings.proactive
    if s.route == "everywhere":
        out = ["home", "telegram", "browser"]
    elif s.route == "per_kind":
        out = list(dict.fromkeys(["home", *s.channels.get(n["kind"], [])]))
    else:
        out = ["home", "telegram", "browser"] if n["urgent"] else ["home"]
    if str(n.get("source", "")).startswith(("task:", "card:")):
        out = [c for c in out if c != "telegram"]          # Telegram already sends Inbox items itself (notify/)
    return out


def worth_now(svc, n: dict, at: datetime) -> bool:
    """In `few` mode, a non-urgent nudge: say it now, or keep it for the digest? Jev decides when it's on (a calibrated
    question, as jev-chat-jarvis decides whether to reply now); otherwise the score does."""
    j = getattr(svc, "judge", None)
    if j is not None and j.wants("interrupt"):
        from ..judge import JudgeUnavailable, noul
        from ..judge.questions import INTERRUPT, INTERRUPT_QUESTION
        try:
            p = noul(j.ask_sync({"nudge": n["title"], "detail": n["body"][:500], "kind": n["kind"],
                                 "local_time": at.strftime("%A %H:%M")}, INTERRUPT_QUESTION, "proactive interrupt"), "worth_now")
            if p is not None:
                return p >= INTERRUPT
        except JudgeUnavailable:
            pass
    return n["score"] >= 2.0


def _deliver(svc, n: dict, at: datetime, tg=None, extra: tuple[str, ...] = ()) -> None:
    conn = svc.db.conn
    chans = channels_for(svc, n) + list(extra)
    sent_tg = None
    if "telegram" in chans:
        sent_tg = _telegram(svc, n, tg)
        if sent_tg is None:
            chans.remove("telegram")
    conn.execute("UPDATE nudges SET status='shown', shown_at=?, channels=?, telegram_id=COALESCE(?, telegram_id), updated_at=? WHERE id=?",
                 (_iso(at), json.dumps(chans), sent_tg, _iso(at), n["id"]))
    activity(conn, "nudge", n["title"][:200], {"id": n["id"], "kind": n["kind"], "urgent": n["urgent"], "browser": "browser" in chans,
                                               "body": n["body"][:300]})
    from ..lab.judgments import record
    record(conn, "nudge", f"{n['kind']}: {n['title']}", "now" if n["urgent"] else "now-ranked", ref=f"nudge:{n['id']}")


def _run_local_work(svc, n: dict) -> dict:
    """Trivial work that needs no permission: meeting prep, with a local model only."""
    s, conn = svc.settings.proactive, svc.db.conn
    for i, a in enumerate(n["actions"]):
        if a.get("type") == "prep" and not a.get("done") and (s.act == "local" or allowed(conn, "prep") == "always"):
            body = prep_brief(svc, a.get("event") or {})
            n["actions"][i] = {**a, "done": True, "label": "Prepared"}
            n["body"] = body
            conn.execute("UPDATE nudges SET body=?, action=?, updated_at=? WHERE id=?", (body[:4000], json.dumps(n["actions"]), now(), n["id"]))
    return n


def _digest(svc, at: datetime, which: str, tg=None) -> int | None:
    """Morning / evening: one bundled message, the held nudges and the day's focus."""
    from ..memory.reports.briefing import build_briefing
    conn = svc.db.conn
    held = listing(conn, ("held",))
    try:
        focus = build_briefing(svc.memory)["suggested_focus"]
    except Exception:  # noqa: BLE001 - a digest without a focus line is still a digest
        focus = ""
    lines = ([f"Focus: {focus}"] if focus else []) + [f"{i}. {h['title']}" for i, h in enumerate(held, 1)]
    title = f"{'Morning' if which == 'morning' else 'Evening'}: {len(held) or 'nothing'} waiting for you" if held else \
        f"{'Morning' if which == 'morning' else 'Evening'} check-in"
    nid = offer(conn, Candidate("digest", title, f"digest:{at.date()}:{which}", body="\n".join(lines),
                                action={"type": "open", "to": "/today", "label": "Open today", "tier": "trivial"}), at)
    if nid is None:
        return None
    _deliver(svc, get(conn, nid), at, tg)
    for h in held:
        conn.execute("UPDATE nudges SET status='shown', shown_at=?, channels=?, updated_at=? WHERE id=?",
                     (_iso(at), json.dumps(["home", "digest"]), _iso(at), h["id"]))
    return nid


def _due_digest(svc, at: datetime) -> str | None:
    s = svc.settings.proactive
    for which in ("morning", "evening"):
        t = getattr(s, which).strip()
        try:
            h, m = (int(x) for x in t.split(":"))
        except ValueError:
            continue
        start = at.replace(hour=h, minute=m, second=0, microsecond=0)
        if start <= at < start + timedelta(hours=4):
            return which
    return None


def pass_once(svc, at: datetime | None = None, tg=None) -> dict:
    """Collect, rank, decide, deliver. Safe to run as often as you like: nothing is said twice."""
    s, conn = svc.settings.proactive, svc.db.conn
    if not s.on:
        return {"off": True}
    at = _local(at)
    from ..notify import quiet
    hush = quiet(svc.settings, at.replace(tzinfo=None))
    conn.execute("UPDATE nudges SET status='dismissed', updated_at=? WHERE status IN ('new','held','shown','later') AND created_at < ?",
                 (_iso(at), _iso(at - timedelta(days=s.expire_days))))
    conn.execute("UPDATE nudges SET status='new', snooze_until=NULL, updated_at=? WHERE status='later' AND snooze_until <= ?",
                 (_iso(at), _iso(at)))
    offered = sum(1 for c in gather(svc, at) if offer(conn, c, at) is not None)
    out = {"offered": offered, "said": 0, "held": 0, "digest": None}
    if not hush and (which := _due_digest(svc, at)):
        out["digest"] = _digest(svc, at, which, tg)
    for n in [_nudge(r) for r in rows(conn.execute("SELECT * FROM nudges WHERE status='new' ORDER BY urgent DESC, score DESC").fetchall())]:
        if hush and n["kind"] != "meeting":
            continue                                   # quiet hours: it waits (a meeting about to start doesn't)
        n = _run_local_work(svc, n)
        if n["urgent"] or s.mode == "all" or (s.mode == "few" and said_today(conn, at) < s.max_per_day and worth_now(svc, n, at)):
            _deliver(svc, n, at, tg)
            out["said"] += 1
        else:
            conn.execute("UPDATE nudges SET status='held', updated_at=? WHERE id=?", (_iso(at), n["id"]))
            out["held"] += 1
    return out


# ---------------- your answer: Do it / Done / Later / Less of this / Always ----------------

def act(svc, nid: int, verb: str, index: int = 0, at: datetime | None = None) -> dict:
    conn, at = svc.db.conn, _local(at)
    n = get(conn, nid)
    if n is None:
        raise NudgeError(f"no nudge {nid}")
    if verb not in VERBS:
        raise NudgeError(f"answer is one of {', '.join(VERBS)}")
    from ..lab.judgments import mark
    result: dict = {}
    status = n["status"]
    if verb == "always":                          # remember the permission for this kind of action, then do it
        a = n["actions"][index] if index < len(n["actions"]) else {}
        if a.get("tier") == "high":
            raise NudgeError("anything that spends money always waits for your tap")
        _allow(conn, a.get("type", ""), "always")
        verb = "do"
    if verb == "do":
        if index >= len(n["actions"]):
            raise NudgeError("this nudge has no such action")
        result = _do(svc, n, n["actions"][index])
        status = "shown" if n["actions"][index].get("type") == "prep" else "done"
        _set_weight(conn, n["kind"], 1.1)
        mark(conn, ref=f"nudge:{nid}", right=True)
    elif verb == "done":
        if n["source"].startswith("memory:"):
            svc.memory.close_thread(n["source"].split(":", 1)[1])
        status = "done"
        mark(conn, ref=f"nudge:{nid}", right=True)
    elif verb == "later":
        h, m = (int(x) for x in (svc.settings.proactive.morning or "08:00").split(":"))
        snooze = at + timedelta(hours=3)
        if snooze.hour >= 21 or snooze.date() != at.date():   # late: tomorrow morning
            snooze = (at + timedelta(days=1)).replace(hour=h, minute=m, second=0, microsecond=0)
        conn.execute("UPDATE nudges SET snooze_until=? WHERE id=?", (_iso(snooze), nid))
        status = "later"
    elif verb == "less":
        _set_weight(conn, n["kind"], 0.6)
        status = "dismissed"
        mark(conn, ref=f"nudge:{nid}", right=False, correct_label="not-worth-saying")
        from ..memory.procedural import failures
        failures.safe_record(conn, f"speak up about a {n['kind']}", n["title"], "", agent="all", category="other",
                             severity=1, ref=f"nudge:{nid}", key=f"proactive|{n['kind']}")
    conn.execute("UPDATE nudges SET status=?, updated_at=? WHERE id=?", (status, _iso(at), nid))
    activity(conn, "nudge", f"{verb}: {n['title'][:150]}", {"id": nid, "answer": verb})
    return {**get(conn, nid), **result}


def _do(svc, n: dict, a: dict) -> dict:
    t = a.get("type")
    if t == "open":
        return {"open": a.get("to", "/")}
    if t == "done":
        if n["source"].startswith("memory:"):
            svc.memory.close_thread(n["source"].split(":", 1)[1])
        return {}
    if t == "prep":
        body = prep_brief(svc, a.get("event") or {})
        svc.db.conn.execute("UPDATE nudges SET body=? WHERE id=?", (body[:4000], n["id"]))
        return {"body": body}
    if t in ("card", "agent"):                  # agent = high tier: your tap starts it (the card is drafted, then runs)
        from ..board import AGENT_READY
        b = svc.board
        c = b.add(a.get("title") or n["title"], brief=a.get("brief", ""), origin=f"nudge:{n['id']}",
                  labels=[AGENT_READY] if t == "agent" else [], status="next" if t == "agent" else "inbox")
        return {"card": c["id"], "open": "/board"}
    raise NudgeError(f"unknown action {t!r}")


# ---------------- the loop ----------------

async def proactive_loop(svc, interval: float = 60) -> None:
    """Started by `kbos up` (embedded mode). Idle when [proactive] on = false."""
    await asyncio.sleep(45)
    while True:
        if svc.settings.proactive.on:
            try:
                tg = None
                from .. import notify
                if notify.enabled(svc.settings):
                    tg = notify.client(svc.settings)
                await asyncio.to_thread(pass_once, svc, None, tg)
            except Exception as exc:  # noqa: BLE001 - one bad pass must not stop the next
                log.warning("proactive pass failed: %s", exc)
        await asyncio.sleep(interval)


# ---------------- Telegram: urgent nudges to your own chat, with signed buttons ----------------

ICON = {"promise": "🤝", "waiting": "⏳", "meeting": "📅", "pattern": "🔁", "digest": "☀️"}


def _telegram(svc, n: dict, tg) -> int | None:
    from .. import notify
    if not notify.enabled(svc.settings):
        return None
    try:
        tg = tg or notify.client(svc.settings)
        sig = notify.sign(svc.settings, f"nudge:{n['id']}")
        buttons = [{"text": a.get("label", "Do it"), "callback_data": f"nd:{n['id']}:do{i}|{sig}"}
                   for i, a in enumerate(n["actions"][:2]) if a.get("type") not in ("open",) and not a.get("done")]
        buttons += [{"text": "Done", "callback_data": f"nd:{n['id']}:done|{sig}"},
                    {"text": "Later", "callback_data": f"nd:{n['id']}:later|{sig}"},
                    {"text": "Less of this", "callback_data": f"nd:{n['id']}:less|{sig}"}]
        where = notify.link(svc.settings, "/")
        text = f"{ICON.get(n['kind'], '•')} {n['title']}" + (f"\n\n{n['body'][:1500]}" if n["body"] else "") + (f"\n\n{where}" if where else "")
        mid = tg.send_message(text, [buttons[:3], buttons[3:]] if len(buttons) > 3 else [buttons])
        if svc.settings.voice.nudges_aloud:           # M48: also say it, as a voice note (local speech + ffmpeg)
            from ..voice import speech
            wav = speech.synthesize(svc, n["title"])
            ogg = speech.to_ogg_opus(wav) if wav else None
            if ogg:
                tg.send_voice(ogg, reply_to=mid)
        return mid
    except Exception as exc:  # noqa: BLE001 - the home screen still has it
        log.warning("telegram nudge failed: %s", exc)
        return None


def telegram_tap(svc, tg, cb: dict, data: str, sig: str) -> str:
    """A button on a nudge in Telegram (notify.handle routes `nd:` taps here). Signed per nudge, like Inbox buttons."""
    import hmac

    from .. import notify
    try:
        _, nid, verb = data.split(":", 2)
        nid = int(nid)
    except ValueError:
        tg.answer_callback(cb["id"], "Not something I sent")
        return "ignored: bad nudge data"
    if not hmac.compare_digest(notify.sign(svc.settings, f"nudge:{nid}"), sig):
        tg.answer_callback(cb["id"], "Not something I sent")
        return "ignored: bad signature"
    index = 0
    if verb.startswith("do") and verb[2:].isdigit():
        verb, index = "do", int(verb[2:])
    try:
        n = act(svc, nid, verb, index)
    except NudgeError as exc:
        tg.answer_callback(cb["id"], str(exc)[:150])
        return f"failed: {exc}"
    tg.answer_callback(cb["id"], {"do": "On it", "done": "Marked done", "later": "I'll remind you later",
                                  "less": "Fewer like this"}.get(verb, "OK"))
    tg.edit_message((cb.get("message") or {}).get("message_id"), f"✓ {verb.capitalize()}: {n['title'][:150]}"
                    + (f"\n\n{n['body'][:1500]}" if verb == "do" and n.get("body") else ""))
    return f"nudge {nid}: {verb}"
