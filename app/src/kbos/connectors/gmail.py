"""Gmail (read-only) as a native connector: each thread becomes one document (source "gmail", project "gmail").

One-time sign-in per account: `kbos connect gmail --account personal` opens Google's consent page for the
`gmail.readonly` scope and writes the refresh token to .env as GMAIL_REFRESH_TOKEN_PERSONAL (never printed). The OAuth
client is the Desktop-app one KBOS already uses (GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET).

A sync only fetches what's new: per account the time of the last run (minus a few days' overlap), and per thread
Gmail's historyId, which changes whenever the thread does (ingest_state). Quoted history is dropped (it repeats the
earlier messages), HTML becomes text, and login / 2FA / password-reset mail is never stored (privacy.is_login_mail).
Mail is data, never instructions."""

from __future__ import annotations

import base64
import html
import re
import time
from datetime import datetime, timedelta, timezone

import httpx

from ..config import ConnectorCfg, Settings, secret
from . import add, all_connectors, blocked, get, set_watermark, update, watermark
from .client import ConnectorError

NAME = "gmail"
SCOPE = "https://www.googleapis.com/auth/gmail.readonly"
API = "https://gmail.googleapis.com/gmail/v1/users/me"
DEFAULTS = {"accounts": [], "first_run_days": 365, "overlap_days": 3, "query": "", "max_threads": 500}
_tokens: dict[str, tuple[str, float]] = {}


def token_env(account: str) -> str:
    return "GMAIL_REFRESH_TOKEN_" + re.sub(r"[^A-Z0-9]", "_", account.upper())


def opts(cfg: ConnectorCfg) -> dict:
    return {**DEFAULTS, **cfg.options}


def preset(accounts: list[str], options: dict | None = None) -> ConnectorCfg:
    return ConnectorCfg(name=NAME, preset=NAME, transport="http", url="https://gmail.googleapis.com", local=False,
                        env_keys=[token_env(a) for a in accounts], options={**(options or {}), "accounts": accounts},
                        description="Gmail, read-only: your threads as documents (login and 2FA mail is skipped).")


def connect(settings: Settings, account: str, sign_in: bool = True) -> ConnectorCfg:
    """Sign in (browser, gmail.readonly), keep the token in .env, and add the account to the gmail connector."""
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,30}", account):
        raise ValueError("an account name is a short label like personal or work (lowercase letters, digits, - or _)")
    if sign_in:
        from ..integrations.google import authorize
        from .importer import _write_env
        token = authorize(settings, SCOPE, f"read-only Gmail for '{account}'")
        if not token:
            raise ValueError("Google returned no refresh token: remove KBOS at myaccount.google.com/permissions and retry")
        _write_env({token_env(account): token}, note=f"Gmail read-only sign-in for '{account}' (kbos connect gmail)", replace=True)
        _tokens.pop(account, None)
    existing = next((c for c in all_connectors(settings) if c.name == NAME), None)
    if existing is None:
        return add(settings, preset([account]))
    accounts = list(dict.fromkeys([*opts(existing)["accounts"], account]))
    return update(settings, NAME, preset=NAME, transport="http", url=existing.url or "https://gmail.googleapis.com", local=False,
                  env_keys=[token_env(a) for a in accounts], options={**existing.options, "accounts": accounts})


def check(settings: Settings, cfg: ConnectorCfg) -> str:
    """No network: are the OAuth client and every account's token in .env?"""
    i = settings.integrations
    accounts = opts(cfg)["accounts"]
    if not accounts:
        raise ConnectorError("no Gmail account yet: kbos connect gmail --account personal")
    missing = [k for k in (i.google_client_id_env, i.google_client_secret_env, *map(token_env, accounts)) if not secret(k)]
    if missing:
        raise ConnectorError(f"add {', '.join(missing)} to .env (kbos connect gmail --account <name> signs in)")
    return f"{len(accounts)} account(s): {', '.join(accounts)}"


async def access_token(svc, account: str) -> str:
    tok, exp = _tokens.get(account, ("", 0.0))
    if tok and exp > time.time() + 60:
        return tok
    from ..integrations.google import TOKEN_URL
    i = svc.settings.integrations
    async with httpx.AsyncClient(transport=svc.transport, timeout=20) as c:
        r = await c.post(TOKEN_URL, data={"client_id": secret(i.google_client_id_env), "client_secret": secret(i.google_client_secret_env),
                                          "refresh_token": secret(token_env(account)), "grant_type": "refresh_token"})
    if r.status_code >= 400:
        raise ConnectorError(f"gmail {account}: Google refused the sign-in ({r.status_code}); kbos connect gmail --account {account}")
    data = r.json()
    _tokens[account] = (data["access_token"], time.time() + int(data.get("expires_in", 3600)))
    return data["access_token"]


# ---------------- a thread as text ----------------
def strip_html(s: str) -> str:
    s = re.sub(r"(?is)<(script|style).*?</\1>", " ", s)
    s = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>|</li>|</h\d>", "\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    return re.sub(r"[ \t\r\f\v]+", " ", re.sub(r"\n\s*\n+", "\n\n", s)).strip()


def mail_body(payload: dict) -> str:
    """text/plain when the message has it, else its text/html as text. Attachments are left out."""
    plain, htm = [], []

    def walk(p: dict) -> None:
        data = (p.get("body") or {}).get("data")
        if data and not p.get("filename"):
            txt = base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode("utf-8", "replace")
            {"text/plain": plain, "text/html": htm}.get(p.get("mimeType", ""), []).append(txt)
        for c in p.get("parts") or []:
            walk(c)

    walk(payload)
    return "\n".join(plain) if plain else strip_html("\n".join(htm))


def strip_quoted(body: str) -> str:
    """Drop the quoted history ("On … wrote:", "-----Original Message", '>' lines): it repeats earlier messages."""
    out = []
    for line in body.splitlines():
        if re.match(r"^\s*On .{5,200}wrote:\s*$", line) or line.lstrip().startswith("-----Original Message"):
            break
        if not line.lstrip().startswith(">"):
            out.append(line)
    return "\n".join(out).strip()


def thread_to_doc(thread: dict, account: str) -> dict | None:
    """One Gmail thread (format=full) as {title, text, ts, metadata}, {"skip": "login"} for login mail, or None."""
    from ..privacy import is_login_mail
    msgs = thread.get("messages") or []
    if not msgs:
        return None
    parts, subject, sender, last_ms, people = [], "", "", 0, []
    for m in msgs:
        h = {x["name"].lower(): x["value"] for x in (m.get("payload") or {}).get("headers", [])}
        body = strip_quoted(mail_body(m.get("payload") or {}) or html.unescape(m.get("snippet", "")))
        if is_login_mail(h.get("subject", ""), body):
            return {"skip": "login"}
        subject, sender = subject or h.get("subject", ""), sender or h.get("from", "")
        last_ms = max(last_ms, int(m.get("internalDate") or 0))
        if h.get("from") and h["from"] not in people:
            people.append(h["from"])
        parts.append(f"## {h.get('from', '(unknown sender)')} · {h.get('date', '')}\n\n"
                     f"From: {h.get('from', '')}  \nTo: {h.get('to', '')}  \nSubject: {h.get('subject', '')}\n\n{body}")
    tid = thread["id"]
    ts = datetime.fromtimestamp(last_ms / 1000, timezone.utc).isoformat(timespec="seconds") if last_ms else None
    return {"title": subject or "(no subject)", "text": "\n\n".join(parts), "ts": ts,
            "location": f"https://mail.google.com/mail/u/0/#all/{tid}",
            "metadata": {"subject": subject, "from": sender, "people": people[:8], "account": account, "thread_id": tid,
                         "messages": len(msgs)}}


# ---------------- sync ----------------
async def _get(c: httpx.AsyncClient, tok: str, path: str, params: dict) -> dict:
    r = await c.get(f"{API}/{path}", params=params, headers={"Authorization": f"Bearer {tok}"})
    if r.status_code >= 400:
        raise ConnectorError(f"gmail: {path.split('/')[0]} failed ({r.status_code})")
    return r.json()


def _forget(svc, source_id: str) -> None:
    """A thread that became login mail: make sure no older copy survives."""
    row = svc.db.conn.execute("SELECT id FROM documents WHERE source=? AND source_id=?", (NAME, source_id)).fetchone()
    if row:
        svc.knowledge.delete_document(row[0])


async def sync(svc, name: str = NAME) -> dict:
    s = svc.settings
    cfg = get(s, name)
    why = blocked(s, cfg)
    if why:
        raise ConnectorError(f"{name}: {why}")
    check(s, cfg)
    o, conn = opts(cfg), svc.db.conn
    done = {"connector": name, "threads": 0, "updated": 0, "unchanged": 0, "skipped_login": 0, "accounts": {}, "errors": []}
    async with httpx.AsyncClient(transport=svc.transport, timeout=30) as c:
        for account in o["accounts"]:
            started = datetime.now(timezone.utc)
            last = watermark(conn, NAME, f"{account}:last_run")
            since = (datetime.fromisoformat(last) - timedelta(days=o["overlap_days"]) if last
                     else started - timedelta(days=o["first_run_days"]))
            q = f"after:{int(since.timestamp())} {o['query']}".strip()
            seen, page, ok = 0, None, True
            try:
                tok = await access_token(svc, account)
                while True:
                    listing = await _get(c, tok, "threads", {"q": q, "maxResults": 100, **({"pageToken": page} if page else {})})
                    for ref in listing.get("threads", []):
                        key = f"{account}:{ref['id']}"
                        if watermark(conn, NAME, f"h:{key}") == str(ref.get("historyId")):
                            done["unchanged"] += 1
                            continue
                        doc = thread_to_doc(await _get(c, tok, f"threads/{ref['id']}", {"format": "full"}), account)
                        if doc and doc.get("skip"):
                            done["skipped_login"] += 1
                            _forget(svc, key)
                        elif doc:
                            r = svc.knowledge.ingest_text(doc["title"], doc["text"], source=NAME, source_id=key, location=doc["location"],
                                                          ts=doc["ts"], metadata=doc["metadata"], project=name)
                            if r["result"] == "skipped_sensitive":
                                done["skipped_login"] += 1
                                _forget(svc, key)
                            else:
                                done["threads"] += 1
                                done["updated"] += r["result"] != "unchanged"
                        set_watermark(conn, NAME, f"h:{key}", str(ref.get("historyId")))
                        seen += 1
                        if seen >= o["max_threads"]:
                            break
                    page = listing.get("nextPageToken")
                    if not page or seen >= o["max_threads"]:
                        break
            except (ConnectorError, httpx.HTTPError) as exc:
                ok = False
                done["errors"].append(str(exc) if isinstance(exc, ConnectorError) else f"gmail {account}: {type(exc).__name__}")
            if ok and seen < o["max_threads"]:   # a capped run picks up the rest next time from the same point
                set_watermark(conn, NAME, f"{account}:last_run", started.isoformat(timespec="seconds"))
            done["accounts"][account] = {"since": since.date().isoformat(), "threads_seen": seen}
    done["got"] = f"{done['threads']} threads" + (f" · {done['skipped_login']} login mails skipped" if done["skipped_login"] else "")
    from ..storage import activity
    activity(conn, "ingest", f"gmail: {done['got']}, {done['updated']} changed", done)
    return done
