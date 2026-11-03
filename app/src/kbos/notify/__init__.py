"""Alerts on your phone (M27, Pocket Mission Control): your own Telegram bot tells you when something waits on you, and
you can answer from Telegram.

What's sent (each once, then edited to "handled" when it's resolved anywhere):
- every Inbox item — tool approvals, plan approvals, worker questions, held reports, council boards, board cards;
- runs, teams, loops and councils that finished (with the files count and your phone link), and ones that failed;
- the daily budget cap pausing background work.

Replies: Approve / Deny / Accept / Reject buttons, or *reply* to a question's message with your answer. Button data is
an HMAC of the item, and only updates from your own chat are read; updates are fetched by long polling, so nothing on
this PC is exposed and no webhook is needed. Quiet hours hold new alerts until they end.

On when [notify] telegram = "on", or "auto" (the default) with TELEGRAM_BOT_TOKEN + a chat in .env.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ..config import secret
from ..storage import now, rows

log = logging.getLogger("kbos.notify")
TOKEN_ENV, CHAT_ENV = "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHANNEL_ID"
ACTIONS = {"approve_tool": [("Approve", "approve"), ("Deny", "deny")],
           "approve_spec": [("Approve the plan", "approve")],
           "accept_report": [("Accept", "yes"), ("Reject", "no")],
           "council_board": [("Seat the board", "yes")]}
ICON = {"approve_tool": "✋", "approve_spec": "📝", "accept_report": "📄", "question": "❓", "council_board": "⚖️",
        "board": "📌"}
TEST_KEY = "test:button"        # the "Tap to test" button on test_message: answers, changes nothing
FINISHED_WINDOW_H = 6          # never announce runs that finished long before alerts were turned on
STATE: dict = {"replies_off": ""}   # set when another program already polls the same bot (Telegram allows one)


def chat(settings) -> str:
    return settings.notify.chat or secret(CHAT_ENV)


def enabled(settings) -> bool:
    if str(settings.notify.telegram).lower() in ("off", "false", "no", "0") or settings.public:
        return False
    from ..privacy import outbound
    if outbound(settings, "telegram"):                 # privacy "local" without the exception (M64)
        return False
    return bool(secret(TOKEN_ENV) and chat(settings))


def client(settings, transport=None):
    from ..storage_remote.telegram import TelegramClient
    return TelegramClient(secret(TOKEN_ENV), chat(settings), transport=transport, send_interval=1.0,
                          read_interval=0.2, retries=3, timeout=40.0)


def _key_bytes(settings) -> bytes:
    f = Path(settings.data_dir) / "notify-secret"
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(os.urandom(32))
    return f.read_bytes()


def sign(settings, key: str) -> str:
    return hmac.new(_key_bytes(settings), key.encode(), hashlib.sha256).hexdigest()[:16]


def link(settings, path: str = "") -> str:
    host = settings.remote.tailnet_host
    return f"https://{host}{path}" if host else ""


def quiet(settings, at: datetime | None = None) -> bool:
    q = settings.notify.quiet.strip()
    if "-" not in q:
        return False
    try:
        (h1, m1), (h2, m2) = (tuple(int(x) for x in part.strip().split(":")) for part in q.split("-", 1))
    except ValueError:
        return False
    at = at or datetime.now()
    t, a, b = at.hour * 60 + at.minute, h1 * 60 + m1, h2 * 60 + m2
    return a <= t < b if a < b else (t >= a or t < b)


# ---------------- the ledger: what was sent, so each alert goes once ----------------

def _sent(conn, key: str) -> dict | None:
    r = conn.execute("SELECT * FROM notify_sent WHERE key=?", (key,)).fetchone()
    return dict(r) if r else None


def _record(conn, key: str, message_id: int | None, chat_id: str, item: dict | None = None,
            resolved: bool = False) -> None:
    conn.execute("INSERT INTO notify_sent (key, message_id, chat, item, sent_at, resolved_at) VALUES (?,?,?,?,?,?) "
                 "ON CONFLICT(key) DO NOTHING",
                 (key, message_id, chat_id, json.dumps(item) if item else None, now(), now() if resolved else None))


def _open(conn) -> list[dict]:
    return rows(conn.execute("SELECT * FROM notify_sent WHERE resolved_at IS NULL AND item IS NOT NULL").fetchall())


# ---------------- one pass: send what's new, settle what's resolved ----------------

def _item_text(settings, item: dict) -> str:
    kind, body = item["kind"], (item.get("text") or "").strip()
    if kind == "question":
        body += "\n\nReply to this message with your answer."
    where = link(settings, "/pocket")
    return (f"{ICON.get(kind, '•')} {kind.replace('_', ' ').capitalize()}: {item['title'][:150]}\n\n{body[:1500]}"
            + (f"\n\n{where}" if where else ""))


def _buttons(settings, item: dict) -> list[list[dict]] | None:
    acts = ACTIONS.get(item["kind"])
    if not acts:
        return None
    sig = sign(settings, item["key"])
    return [[{"text": label, "callback_data": f"{answer}|{sig}"} for label, answer in acts]]


def _finished(svc, since: str) -> list[dict]:
    from ..runtime.teams import team_of
    out = []
    for r in rows(svc.db.conn.execute("SELECT * FROM runs WHERE finished_at >= ? AND status IN ('done','failed') "
                                      "ORDER BY finished_at", (since,)).fetchall()):
        d = Path(svc.settings.data_dir) / "runs" / r["id"] / "files"
        n = sum(1 for f in d.rglob("*") if f.is_file() and f.name != "work.sqlite") if d.is_dir() else 0
        what = f"team {team_of(r)}" if team_of(r) else r["kind"]
        if r["status"] == "failed":
            text = f"✗ {what} failed: {r['goal'].splitlines()[0][:120]}\n{(r['error'] or '')[:300]}"
        else:
            text = (f"✓ {what} finished: {r['goal'].splitlines()[0][:120]}\n"
                    + (f"{n} file(s) · " if n else "") + f"${r['cost_usd'] or 0:.2f}")
        if link(svc.settings):
            text += f"\n{link(svc.settings, '/research')}"
        out.append({"key": f"run:{r['id']}:{r['status']}", "text": text})
    return out


def pass_once(svc, tg, at: datetime | None = None) -> dict:
    """Send new alerts, mark resolved ones handled. Returns counts. Safe to call as often as you like."""
    from ..runtime.scheduler import inbox
    conn, s, chat_id = svc.db.conn, svc.settings, chat(svc.settings)
    sent = settled = 0
    first = conn.execute("SELECT COUNT(*) FROM notify_sent").fetchone()[0] == 0
    current = {i["key"]: i for i in inbox(svc)}
    hold = quiet(s, at)
    for key, item in current.items():
        if _sent(conn, key) or hold:
            continue
        mid = tg.send_message(_item_text(s, item), _buttons(s, item))
        _record(conn, key, mid, chat_id, {k: item.get(k) for k in ("key", "kind", "run_id", "task_id", "title")})
        sent += 1
    for row_ in _open(conn):                       # dealt with elsewhere (dashboard, CLI, another reply)
        if row_["key"] not in current:
            item = json.loads(row_["item"])
            tg.edit_message(row_["message_id"], f"✓ Handled: {item.get('title', '')[:150]}")
            conn.execute("UPDATE notify_sent SET resolved_at=? WHERE key=?", (now(), row_["key"]))
            settled += 1
    if s.notify.finished:
        since = (datetime.now(timezone.utc) - timedelta(hours=FINISHED_WINDOW_H)).isoformat(timespec="seconds")
        for f in _finished(svc, since):
            if _sent(conn, f["key"]):
                continue
            if first or hold:                       # turning alerts on never floods you with old news
                if first:
                    _record(conn, f["key"], None, chat_id, resolved=True)
                continue
            _record(conn, f["key"], tg.send_message(f["text"]), chat_id, resolved=True)
            sent += 1
    paused = conn.execute("SELECT id, message FROM events WHERE run_id='_system' AND message LIKE 'Background work paused%' "
                          "ORDER BY id DESC LIMIT 1").fetchone()
    if paused and not _sent(conn, f"evt:{paused[0]}") and not hold:
        if first:
            _record(conn, f"evt:{paused[0]}", None, chat_id, resolved=True)
        else:
            _record(conn, f"evt:{paused[0]}", tg.send_message(f"⏸ {paused[1][:300]}"), chat_id, resolved=True)
            sent += 1
    return {"sent": sent, "settled": settled}


# ---------------- replies ----------------

def _from_me(settings, update: dict) -> bool:
    msg = update.get("message") or (update.get("callback_query") or {}).get("message") or {}
    return str((msg.get("chat") or {}).get("id", "")) == str(chat(settings))


def handle(svc, tg, update: dict) -> str:
    """One Telegram update → an answer to the right Inbox item. Returns what happened (for logs and tests)."""
    from ..runtime.scheduler import answer_task
    if not _from_me(svc.settings, update):
        return "ignored: not your chat"
    conn = svc.db.conn
    cb = update.get("callback_query")
    if cb:
        answer, _, sig = str(cb.get("data", "")).partition("|")
        if answer.startswith("nd:"):                   # a button on a nudge (proactive/, M47)
            from ..proactive import telegram_tap
            return telegram_tap(svc, tg, cb, answer, sig)
        if answer == "ping" and hmac.compare_digest(sign(svc.settings, TEST_KEY), sig):   # test_message's button
            tg.answer_callback(cb["id"], "KBOS got your tap: buttons work")
            tg.edit_message((cb.get("message") or {}).get("message_id"), "✓ Button test: KBOS got your tap.")
            return "test tap"
        target = next((r for r in _open(conn) if hmac.compare_digest(sign(svc.settings, r["key"]), sig)), None)
        if target is None:
            tg.answer_callback(cb["id"], "Already handled, or not something I sent")
            return "ignored: unknown or handled"
        item = json.loads(target["item"])
        allowed = {a for _, a in ACTIONS.get(item["kind"], [])}
        if answer not in allowed:
            tg.answer_callback(cb["id"], "That button doesn't fit this item")
            return "ignored: bad action"
        try:
            answer_task(svc, item["run_id"], answer, task_id=item.get("task_id"))
        except LookupError as exc:
            tg.answer_callback(cb["id"], str(exc)[:150])
            return f"failed: {exc}"
        conn.execute("UPDATE notify_sent SET resolved_at=? WHERE key=?", (now(), target["key"]))
        tg.answer_callback(cb["id"], f"Done: {answer}")
        tg.edit_message(target["message_id"], f"✓ {answer.capitalize()} — {item.get('title', '')[:150]}")
        return f"answered {item['key']}: {answer}"
    msg = update.get("message") or {}
    if msg.get("voice") or msg.get("audio"):           # a voice note from your own chat (voice/, M48)
        from ..features import on
        if not on(svc.settings, "voice"):             # KBOS Slim Core (M68): voice is an add-on
            return "ignored: voice is off"
        from ..voice.telegram import voice_note
        return voice_note(svc, tg, msg)
    text = (msg.get("text") or "").strip()
    reply_to = (msg.get("reply_to_message") or {}).get("message_id")
    if reply_to and text:
        target = next((r for r in _open(conn) if r["message_id"] == reply_to), None)
        if target is None:
            return "ignored: reply to nothing open"
        item = json.loads(target["item"])
        if item["kind"] not in ("question", "council_board", "accept_report", "approve_spec"):
            tg.send_message("Use the buttons on that one.", reply_to=reply_to)
            return "ignored: needs a button"
        answer_task(svc, item["run_id"], text, task_id=item.get("task_id"))
        conn.execute("UPDATE notify_sent SET resolved_at=? WHERE key=?", (now(), target["key"]))
        tg.edit_message(target["message_id"], f"✓ Answered — {item.get('title', '')[:150]}")
        return f"answered {item['key']}: text"
    if text.lower() in ("/inbox", "inbox", "/start", "/status"):
        from ..runtime.scheduler import inbox
        items = inbox(svc)
        tg.send_message("Waiting on you:\n" + "\n".join(f"{ICON.get(i['kind'], '•')} {i['title'][:90]}" for i in items[:12])
                        if items else "Nothing is waiting on you.")
        return "sent inbox"
    return "ignored: nothing to do"


def _offset_file(settings) -> Path:
    return Path(settings.data_dir) / "notify-offset.json"


def poll_replies(svc, tg, timeout: int = 20) -> list[str]:
    if STATE["replies_off"]:
        return []
    f = _offset_file(svc.settings)
    try:
        offset = json.loads(f.read_text(encoding="utf-8")).get("offset", 0) if f.exists() else 0
    except ValueError:
        offset = 0
    from ..storage_remote.telegram import TelegramError
    try:
        updates = tg.get_updates(offset, timeout)
    except TelegramError as exc:
        if "Conflict" in str(exc) or "webhook" in str(exc).lower():   # another program reads this bot's updates
            STATE["replies_off"] = str(exc)[:200]
            log.warning("Telegram replies off: another program polls this bot (%s). Alerts still go out.", exc)
        return []
    done = []
    for u in updates:
        offset = max(offset, int(u.get("update_id", 0)) + 1)
        try:
            done.append(handle(svc, tg, u))
        except Exception as exc:  # noqa: BLE001 - one odd update must not stop replies
            done.append(f"error: {exc}")
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"offset": offset}), encoding="utf-8")
    return done


async def notify_loop(svc, interval: float = 15) -> None:
    """Started by `kbos up` (embedded mode). Idle unless alerts are on."""
    await asyncio.sleep(20)
    tg = None
    while True:
        if enabled(svc.settings):
            try:
                tg = tg or client(svc.settings)
                await asyncio.to_thread(pass_once, svc, tg)
                await asyncio.to_thread(poll_replies, svc, tg, 20)    # long poll: replies arrive within seconds
                if STATE["replies_off"]:                              # no long poll to pace us: wait instead
                    await asyncio.sleep(interval)
            except Exception as exc:  # noqa: BLE001 - a network hiccup must not stop alerts
                log.warning("notify pass failed: %s", exc)
                await asyncio.sleep(interval)
        else:
            await asyncio.sleep(interval * 4)


def test_message(svc) -> int:
    tg = client(svc.settings)
    where = link(svc.settings, "/pocket")
    return tg.send_message("👋 KBOS alerts are on. You'll hear from me when something waits on you, and when a team, "
                           "loop or run finishes. Buttons answer right here; reply to a question to answer it."
                           + (f"\n\nYour phone link: {where}" if where else ""),
                           [[{"text": "Tap to test", "callback_data": f"ping|{sign(svc.settings, TEST_KEY)}"}]])
