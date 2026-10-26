"""Gmail plugin over IMAP with an app password (GMAIL_ADDRESS, GMAIL_APP_PASSWORD). Search, read, save drafts — never sends."""

import asyncio
import email
import imaplib
import time
from email.header import decode_header, make_header
from email.message import EmailMessage

HOST = "imap.gmail.com"


def _connect(env):
    m = imaplib.IMAP4_SSL(HOST)
    m.login(env["GMAIL_ADDRESS"], env["GMAIL_APP_PASSWORD"])
    return m


def _hdr(v):
    return str(make_header(decode_header(v or "")))


def _search(env, query, limit):
    m = _connect(env)
    try:
        m.select('"[Gmail]/All Mail"', readonly=True)
        _, data = m.search(None, "X-GM-RAW", f'"{query}"')
        ids = data[0].split()[-limit:][::-1]
        out = []
        for i in ids:
            _, msg = m.fetch(i, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])")
            h = email.message_from_bytes(msg[0][1])
            out.append(f"- id {i.decode()} · {_hdr(h['Date'])[:16]} · {_hdr(h['From'])} · {_hdr(h['Subject'])}")
        return out
    finally:
        m.logout()


def _read(env, mid):
    m = _connect(env)
    try:
        m.select('"[Gmail]/All Mail"', readonly=True)
        _, msg = m.fetch(str(mid).encode(), "(RFC822)")
        e = email.message_from_bytes(msg[0][1])
        body = ""
        for part in e.walk() if e.is_multipart() else [e]:
            if part.get_content_type() == "text/plain":
                body = part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", errors="replace")
                break
        return f"From: {_hdr(e['From'])}\nTo: {_hdr(e['To'])}\nDate: {_hdr(e['Date'])}\nSubject: {_hdr(e['Subject'])}\n\n{body[:5000]}"
    finally:
        m.logout()


def _draft(env, to, subject, body):
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = env["GMAIL_ADDRESS"], to, subject
    msg.set_content(body)
    m = _connect(env)
    try:
        m.append('"[Gmail]/Drafts"', "\\Draft", imaplib.Time2Internaldate(time.time()), msg.as_bytes())
    finally:
        m.logout()


async def search(args, env, http):
    lines = await asyncio.to_thread(_search, env, args["query"], int(args.get("limit") or 10))
    return {"summary": f"{len(lines)} messages", "content": "\n".join(lines) or "No messages."}


async def read(args, env, http):
    return {"summary": f"Read message {args['id']}", "content": await asyncio.to_thread(_read, env, args["id"])}


async def draft(args, env, http):
    await asyncio.to_thread(_draft, env, args["to"], args["subject"], args.get("body", ""))
    return {"summary": f"Draft saved for {args['to']} (not sent)", "content": "Saved in Gmail Drafts. KBOS never sends email."}
