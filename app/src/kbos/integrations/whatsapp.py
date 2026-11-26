"""WhatsApp (Meta Cloud API) → KBOS. Message your own business number from your phone:

  any question            → grounded answer with sources
  /remember <text>        → saved memory
  /today                  → morning briefing
  /research <goal>        → queues a durable research run (watch it in the dashboard)
  /task <title>           → a card in the board Inbox (more lines = brief, "done when: …" = done-state)
  /agent <title>          → a card in Next, agent-ready: an agent starts it
  /board                  → cards waiting on you

Security: every POST is verified with X-Hub-Signature-256 (HMAC-SHA256 of the raw body with the app secret) BEFORE parsing;
only numbers in `whatsapp_allowed_numbers` get answers (empty = nobody); each message id is processed once (idempotency table).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging

import httpx

from ..config import secret
from ..storage import now

log = logging.getLogger("kbos.whatsapp")


def verify_signature(app_secret: str, raw_body: bytes, header: str | None) -> bool:
    if not app_secret or not header or not header.startswith("sha256="):
        return False
    expected = hmac.new(app_secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header.removeprefix("sha256="))


def extract_messages(payload: dict) -> list[dict]:
    out = []
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            for m in (change.get("value") or {}).get("messages", []) or []:
                if m.get("type") == "text":
                    out.append({"id": m["id"], "from": m["from"], "text": m["text"]["body"]})
    return out


async def send_text(svc, to: str, text: str) -> None:
    from ..privacy import outbound
    if why := outbound(svc.settings, "whatsapp"):          # privacy "local" (M64): nothing is sent
        log.warning("whatsapp reply not sent: %s", why)
        return
    i = svc.settings.integrations
    url = f"https://graph.facebook.com/{i.whatsapp_graph_version}/{secret(i.whatsapp_phone_number_id_env)}/messages"
    async with httpx.AsyncClient(transport=svc.transport, timeout=20) as c:
        r = await c.post(url, headers={"Authorization": f"Bearer {secret(i.whatsapp_token_env)}"},
                         json={"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": text[:4096]}})
    if r.status_code >= 400:
        log.warning("whatsapp send failed: %s", r.text[:200])


def _claim(svc, msg_id: str) -> bool:
    """True the first time we see this message id (Meta retries webhooks)."""
    cur = svc.db.conn.execute("INSERT OR IGNORE INTO idempotency VALUES (?,?,?)", (f"wa:{msg_id}", "{}", now()))
    return cur.rowcount == 1


async def handle_message(svc, msg: dict) -> str | None:
    allowed = svc.settings.integrations.whatsapp_allowed_numbers
    if msg["from"] not in allowed:     # an empty list answers nobody: anyone can text a business number
        log.info("ignored message from unlisted number" if allowed else
                 "ignored a WhatsApp message: [integrations] whatsapp_allowed_numbers is empty, so nobody gets answers")
        return None
    if not _claim(svc, msg["id"]):
        return None
    text = msg["text"].strip()
    if text.startswith("/remember "):
        d = svc.memory.remember(text[10:], source=("whatsapp", msg["id"]))
        reply = f"Saved ({d.kind})." if d.action == "accept" else f"{d.action}: {d.reason}"
    elif text.startswith("/today"):
        from ..memory.reports.briefing import render_briefing
        reply = render_briefing(svc.memory.today())
    elif text.startswith(("/task ", "/agent ")):
        reply = _capture(svc, msg["from"], text)
    elif text.startswith("/board"):
        cards = svc.board.waiting_on_owner()
        reply = ("Waiting on you:\n" + "\n".join(f"- {c['title']} ({c['id']})" for c in cards[:15])) if cards else "Nothing is waiting on you."
    elif text.startswith("/research "):
        from ..runtime.scheduler import create_run
        run = create_run(svc, text[10:].strip())
        reply = f"Research queued ({run['id']}). I'll need your OK on the spec in the dashboard." if svc.settings.runtime.require_spec_approval \
            else f"Research queued ({run['id']})."
    else:
        from ..knowledge.answer import answer_stream
        done = {}
        async for ev in answer_stream(svc, text, channel="whatsapp"):
            if ev["type"] in ("done", "error"):
                done = ev
        if done.get("type") == "error":
            reply = f"Sorry — {done['message']}"
        else:
            cites = "\n".join(f"[{c['id']}] {c['title']}" for c in done.get("citations", []))
            reply = done.get("answer", "") + (f"\n\nSources:\n{cites}" if cites else "")
    await send_text(svc, msg["from"], reply)
    return reply


def _capture(svc, sender: str, text: str) -> str:
    """/task → a card in Inbox; /agent → Next + agent-ready (an agent starts it). First line = title, the rest = brief,
    a `done when:` line = the done-state. Sent by a teammate whose contact is this number → added as them."""
    from ..board import AGENT_READY, BoardError
    agent = text.startswith("/agent ")
    lines = text.split(" ", 1)[1].strip().splitlines()
    done = [ln.split(":", 1)[1].strip() for ln in lines[1:] if ln.lower().startswith("done when:")]
    brief = "\n".join(ln for ln in lines[1:] if not ln.lower().startswith("done when:"))
    me = svc.db.conn.execute("SELECT name FROM people WHERE contact=? AND active=1", (sender,)).fetchone()
    try:
        c = svc.board.add(lines[0], brief=brief, done_when=done[0] if done else "", by=me[0] if me else None,
                          labels=[AGENT_READY] if agent else [], status="next" if agent else "inbox")
    except BoardError as exc:
        return f"Not added: {exc}"
    if c["status"] == "doing":
        return f"An agent is on it: {c['title']} ({c['id']})."
    if c["status"] == "waiting":
        return f"Added {c['id']}, but it isn't ready for an agent: {c['comments'][-1]['body'][:500]}"
    return f"Added to {c['status'].capitalize()}: {c['title']} ({c['id']})."


async def handle_webhook(svc, raw_body: bytes, signature: str | None) -> int:
    i = svc.settings.integrations
    from ..privacy import outbound
    if not i.whatsapp_enabled or svc.settings.public or outbound(svc.settings, "whatsapp"):
        return 404
    if not verify_signature(secret(i.whatsapp_app_secret_env), raw_body, signature):
        return 401
    try:
        payload = json.loads(raw_body)
    except json.JSONDecodeError:
        return 400
    for msg in extract_messages(payload):
        try:
            await handle_message(svc, msg)
        except Exception:  # noqa: BLE001 - always 200 to Meta, or it retries forever
            log.exception("whatsapp message failed")
    return 200
