"""Google (Calendar + Docs export) via OAuth refresh token. Optional; nothing here runs unless configured.

One-time setup: create an OAuth client (Desktop app) in Google Cloud, put GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET in .env,
run `kbos google-auth`, and paste the printed GOOGLE_REFRESH_TOKEN into .env.
Scopes are the narrowest that work: calendar.events (read/write your events) + drive.file (only files KBOS creates).
"""

from __future__ import annotations

import time
import urllib.parse
from datetime import date, datetime, time as dtime, timezone

import httpx

from ..config import Settings, secret

SCOPES = "https://www.googleapis.com/auth/calendar.events https://www.googleapis.com/auth/drive.file"
TOKEN_URL = "https://oauth2.googleapis.com/token"
_cache: dict[str, tuple[str, float]] = {}


class GoogleNotConfigured(Exception):
    pass


def configured(settings: Settings) -> bool:
    i = settings.integrations
    return all(secret(x) for x in (i.google_client_id_env, i.google_client_secret_env, i.google_refresh_token_env))


async def access_token(svc) -> str:
    s = svc.settings
    from ..privacy import outbound
    if why := outbound(s, "google"):                       # privacy "local" (M64): no Google call at all
        raise GoogleNotConfigured(why)
    if not configured(s):
        raise GoogleNotConfigured("Google isn't connected — run `kbos google-auth` (see docs in integrations/CONTEXT.md)")
    tok, exp = _cache.get("token", ("", 0.0))
    if tok and exp > time.time() + 60:
        return tok
    i = s.integrations
    async with httpx.AsyncClient(transport=svc.transport, timeout=20) as c:
        r = await c.post(TOKEN_URL, data={"client_id": secret(i.google_client_id_env), "client_secret": secret(i.google_client_secret_env),
                                          "refresh_token": secret(i.google_refresh_token_env), "grant_type": "refresh_token"})
    r.raise_for_status()
    data = r.json()
    _cache["token"] = (data["access_token"], time.time() + int(data.get("expires_in", 3600)))
    return data["access_token"]


async def google_events(svc, day: date) -> list[dict]:
    tok = await access_token(svc)
    start = datetime.combine(day, dtime.min).astimezone().isoformat()
    end = datetime.combine(day, dtime.max).astimezone().isoformat()
    async with httpx.AsyncClient(transport=svc.transport, timeout=20) as c:
        r = await c.get("https://www.googleapis.com/calendar/v3/calendars/primary/events",
                        params={"timeMin": start, "timeMax": end, "singleEvents": "true", "orderBy": "startTime"},
                        headers={"Authorization": f"Bearer {tok}"})
    r.raise_for_status()
    out = []
    for e in r.json().get("items", []):
        s, en = e.get("start", {}), e.get("end", {})
        out.append({"id": e.get("id"), "title": e.get("summary", ""), "start": s.get("dateTime") or s.get("date", ""),
                    "end": en.get("dateTime") or en.get("date", ""), "location": e.get("location", ""), "source": "google"})
    return out


async def google_create_event(svc, title, start, end, location, notes, request_id: str) -> str:
    """Event id is derived from the idempotency key, so a retried create can't duplicate (Google returns 409)."""
    tok = await access_token(svc)
    event_id = request_id.split(":")[-1][:32].lower()  # hex ⊂ base32hex alphabet Google requires
    body = {"id": event_id, "summary": title, "location": location, "description": notes,
            "start": {"dateTime": _with_tz(start)}, "end": {"dateTime": _with_tz(end)}}
    async with httpx.AsyncClient(transport=svc.transport, timeout=20) as c:
        r = await c.post("https://www.googleapis.com/calendar/v3/calendars/primary/events", json=body,
                         headers={"Authorization": f"Bearer {tok}"})
    if r.status_code == 409:
        return event_id  # already created by an earlier attempt
    r.raise_for_status()
    return r.json()["id"]


def _with_tz(value: str) -> str:
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.astimezone()
    return dt.isoformat()


async def upload_doc(svc, title: str, html: str) -> str:
    """Create a Google Doc from HTML (Drive converts it, keeping headings, lists, links). Returns the doc URL."""
    tok = await access_token(svc)
    boundary = "kbos-boundary-7d1f"
    meta = '{"name": %s, "mimeType": "application/vnd.google-apps.document"}' % _json_str(title)
    body = (f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{meta}\r\n"
            f"--{boundary}\r\nContent-Type: text/html; charset=UTF-8\r\n\r\n{html}\r\n--{boundary}--").encode()
    async with httpx.AsyncClient(transport=svc.transport, timeout=60) as c:
        r = await c.post("https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&fields=id,webViewLink", content=body,
                         headers={"Authorization": f"Bearer {tok}", "Content-Type": f"multipart/related; boundary={boundary}"})
    r.raise_for_status()
    data = r.json()
    return data.get("webViewLink") or f"https://docs.google.com/document/d/{data['id']}/edit"


def _json_str(s: str) -> str:
    import json
    return json.dumps(s)


def interactive_auth(settings: Settings) -> None:
    """Installed-app OAuth with a loopback redirect. Prints the refresh token for .env."""
    i = settings.integrations
    token = authorize(settings, SCOPES, "Calendar events + files KBOS creates in Drive")
    print(f"\nAdd this line to .env, then set [calendar] google_enabled = true if you want Calendar:\n"
          f"{i.google_refresh_token_env}={token or '(none returned — revoke access and retry)'}")


def authorize(settings: Settings, scope: str, what: str) -> str:
    """Installed-app OAuth with a loopback redirect: opens the browser, returns the refresh token ('' if none)."""
    import http.server
    import threading
    import webbrowser

    from ..privacy import outbound
    if (why := outbound(settings, "google")):          # M68: no sign-in traffic to Google under "local"
        raise SystemExit(f"Not connecting to Google: {why}.")
    i = settings.integrations
    cid, csec = secret(i.google_client_id_env), secret(i.google_client_secret_env)
    if not cid or not csec:
        raise SystemExit(f"Set {i.google_client_id_env} and {i.google_client_secret_env} in .env first (OAuth client type: Desktop app).")
    result: dict = {}

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            result["code"] = q.get("code", [""])[0]
            self.send_response(200); self.end_headers()
            self.wfile.write(b"KBOS is connected to Google. You can close this tab.")

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    redirect = f"http://127.0.0.1:{srv.server_port}"
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": cid, "redirect_uri": redirect, "response_type": "code", "scope": scope,
        "access_type": "offline", "prompt": "consent"})
    threading.Thread(target=srv.handle_request, daemon=True).start()
    print(f"Opening your browser to authorize KBOS ({what})...\n" + url)
    webbrowser.open(url)
    while "code" not in result:
        time.sleep(0.3)
    r = httpx.post(TOKEN_URL, data={"code": result["code"], "client_id": cid, "client_secret": csec,
                                    "redirect_uri": redirect, "grant_type": "authorization_code"}, timeout=20)
    r.raise_for_status()
    return r.json().get("refresh_token", "")
