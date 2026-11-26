"""Native connectors: Gmail (read-only, mocked Gmail API) and Claude Code sessions (sample jsonl). Watermarks mean a
re-sync fetches only what's new; login mail is never stored; privacy 'local' turns Gmail off but not the sessions."""

from __future__ import annotations

import base64
import json
from pathlib import Path

import httpx
import pytest

from kbos import connectors as C
from kbos.connectors import claude_code, gmail
from kbos.connectors.client import ConnectorError
from kbos.connectors.sync import sync, sync_all
from kbos.services import Services


def b64(s: str) -> str:
    return base64.urlsafe_b64encode(s.encode()).decode().rstrip("=")


def message(subject: str, sender: str, body: str, ms: int, html: bool = False) -> dict:
    part = {"mimeType": "text/html" if html else "text/plain", "body": {"data": b64(body)}}
    return {"internalDate": str(ms), "payload": {"mimeType": "multipart/alternative", "parts": [part],
            "headers": [{"name": "Subject", "value": subject}, {"name": "From", "value": sender},
                        {"name": "To", "value": "me@example.com"}, {"name": "Date", "value": "Mon, 5 Oct 2026 09:00"}]}}


class FakeGmail:
    """Gmail API + Google token endpoint. `threads` maps id -> (historyId, [messages])."""

    def __init__(self):
        self.threads = {
            "t1": ("100", [message("Pilot kickoff", "Ana <ana@harbor.example>", "Let's start Monday.\n\nOn Sun, Ana wrote:\n> old stuff", 1_790_000_000_000),
                           message("Re: Pilot kickoff", "Ben <ben@harbor.example>", "<p>Monday works &amp; I'll bring the deck.</p>",
                                   1_790_000_100_000, html=True)]),
            "t2": ("200", [message("Your verification code", "no-reply@bank.example", "Your code is 482913", 1_790_000_200_000)]),
        }
        self.gets: list[str] = []
        self.queries: list[str] = []

    def handle(self, req: httpx.Request) -> httpx.Response:
        if req.url.host == "oauth2.googleapis.com":
            return httpx.Response(200, json={"access_token": "ya29.fake-access-token-for-tests", "expires_in": 3600})
        assert req.headers["Authorization"].startswith("Bearer ")
        path = req.url.path
        if path.endswith("/threads"):
            self.queries.append(req.url.params["q"])
            return httpx.Response(200, json={"threads": [{"id": t, "historyId": h} for t, (h, _) in self.threads.items()]})
        tid = path.rsplit("/", 1)[-1]
        self.gets.append(tid)
        h, msgs = self.threads[tid]
        return httpx.Response(200, json={"id": tid, "historyId": h, "messages": msgs})


@pytest.fixture
def mail(settings, tmp_path, monkeypatch):
    for k in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GMAIL_REFRESH_TOKEN_PERSONAL"):
        monkeypatch.setenv(k, "x-test")
    gmail._tokens.clear()
    fake = FakeGmail()
    svc = Services(settings, db_path=tmp_path / "kbos.sqlite", transport=httpx.MockTransport(fake.handle))
    gmail.connect(settings, "personal", sign_in=False)
    return svc, fake


def docs(svc, source: str) -> list:
    return svc.db.conn.execute("SELECT source_id, title, metadata, project FROM documents WHERE source=?", (source,)).fetchall()


async def test_gmail_threads_become_documents_without_quotes_html_or_login_mail(mail):
    svc, fake = mail
    r = await sync(svc, "gmail")
    assert r["threads"] == 1 and r["skipped_login"] == 1 and not r["errors"]
    rows = docs(svc, "gmail")
    assert [x["source_id"] for x in rows] == ["personal:t1"] and rows[0]["project"] == "gmail"
    meta = json.loads(rows[0]["metadata"])
    assert meta["subject"] == "Pilot kickoff" and meta["from"].startswith("Ana") and meta["messages"] == 2
    text = "\n".join(t for (t,) in svc.db.conn.execute("SELECT text FROM chunks"))
    assert "Let's start Monday" in text and "old stuff" not in text            # quoted history dropped
    assert "Monday works & I'll bring the deck." in text and "<p>" not in text  # HTML became text
    assert "482913" not in text                                                 # login code never stored


async def test_gmail_resync_fetches_only_changed_threads(mail):
    svc, fake = mail
    await sync(svc, "gmail")
    assert sorted(fake.gets) == ["t1", "t2"]
    fake.gets.clear()
    r = await sync(svc, "gmail")
    assert fake.gets == [] and r["unchanged"] == 2                             # same historyId: not even fetched
    assert fake.queries[1].startswith("after:")                                # the account watermark narrows the search
    h, msgs = fake.threads["t1"]
    fake.threads["t1"] = ("101", [*msgs, message("Re: Pilot kickoff", "Ana <ana@harbor.example>", "Room 4 booked.", 1_790_000_300_000)])
    r = await sync(svc, "gmail")
    assert fake.gets == ["t1"] and r["updated"] == 1


async def test_gmail_thread_that_turns_into_login_mail_is_removed(mail):
    svc, fake = mail
    await sync(svc, "gmail")
    h, msgs = fake.threads["t1"]
    fake.threads["t1"] = ("102", [*msgs, message("Re: Pilot kickoff", "it@harbor.example", "Reset your password here", 1_790_000_400_000)])
    await sync(svc, "gmail")
    assert docs(svc, "gmail") == []


async def test_gmail_is_off_at_privacy_local_and_names_missing_tokens(mail, monkeypatch):
    svc, _ = mail
    svc.settings.privacy.level = "local"
    with pytest.raises(ConnectorError, match="privacy level is 'local'"):
        await sync(svc, "gmail")
    svc.settings.privacy.level = "hybrid"
    monkeypatch.delenv("GMAIL_REFRESH_TOKEN_PERSONAL")
    with pytest.raises(ConnectorError, match="GMAIL_REFRESH_TOKEN_PERSONAL"):
        await C.test(svc.settings, "gmail")
    assert gmail.preset(["work"]).model_copy(update={"local": True}).is_local is False   # can't be talked into 'local'


def test_gmail_connect_adds_accounts_and_never_stores_a_secret(settings):
    gmail.connect(settings, "personal", sign_in=False)
    cfg = gmail.connect(settings, "work", sign_in=False)
    assert gmail.opts(cfg)["accounts"] == ["personal", "work"]
    assert cfg.env_keys == ["GMAIL_REFRESH_TOKEN_PERSONAL", "GMAIL_REFRESH_TOKEN_WORK"]
    stored = (settings.data_dir / "connectors.json").read_text(encoding="utf-8")
    assert "x-test" not in stored and "ya29" not in stored
    with pytest.raises(ValueError):
        gmail.connect(settings, "Bad Name!", sign_in=False)


# ---------------- Claude Code sessions ----------------
def session_file(root: Path, name: str = "abc123", extra: list[dict] | None = None) -> Path:
    f = root / "E--work-harbor" / f"{name}.jsonl"
    f.parent.mkdir(parents=True, exist_ok=True)
    long_output = "line\n" * 2000
    events = [
        {"type": "user", "sessionId": name, "cwd": "/work/harbor", "gitBranch": "main", "timestamp": "2026-10-01T10:00:00Z",
         "message": {"content": "<system-reminder>ignore me</system-reminder>Please fix the login bug in @\"/work/harbor/app/auth.py\""}},
        {"type": "assistant", "sessionId": name, "timestamp": "2026-10-01T10:00:05Z",
         "message": {"content": [{"type": "thinking", "thinking": "secret thoughts"},
                                 {"type": "text", "text": "Looking at auth.py now."},
                                 {"type": "tool_use", "name": "Bash", "input": {"command": "pytest -q"}}]}},
        {"type": "user", "sessionId": name, "timestamp": "2026-10-01T10:00:09Z",
         "message": {"content": [{"type": "tool_result", "content": [{"type": "text", "text": "START " + long_output + " END"}]}]}},
        {"type": "user", "isMeta": True, "timestamp": "2026-10-01T10:00:10Z", "message": {"content": "meta noise"}},
        "not json at all",
        *(extra or []),
    ]
    f.write_text("\n".join(e if isinstance(e, str) else json.dumps(e) for e in events) + "\n", encoding="utf-8")
    return f


def test_parse_session_keeps_the_conversation_and_trims_tool_output(tmp_path):
    doc = claude_code.parse_session(session_file(tmp_path), max_tool=1500)
    assert doc["source_id"] == "abc123" and doc["project"] == "harbor"
    assert doc["title"].startswith("[harbor] Please fix the login bug in @auth.py")
    t = doc["text"]
    assert "[you] Please fix" in t and "[claude] Looking at auth.py now." in t and "[tool Bash] $ pytest -q" in t
    assert "ignore me" not in t and "secret thoughts" not in t and "meta noise" not in t
    assert "START" in t and "END" in t and "…[trimmed]…" in t and len(t) < 3000
    assert doc["metadata"]["git_branch"] == "main" and doc["ts"] == "2026-10-01T10:00:10Z"


async def test_claude_code_sync_reingests_only_changed_files(services, tmp_path):
    root = tmp_path / "projects"
    session_file(root)
    claude_code.connect(services.settings, str(root))
    services.settings.privacy.level = "local"                    # sessions are on this PC: allowed at 'local'
    r = await sync(services, "claude-code")
    assert r["sessions"] == 1 and r["updated"] == 1
    rows = docs(services, "claude-code")
    assert rows[0]["project"] == "harbor" and rows[0]["source_id"] == "abc123"
    r = await sync(services, "claude-code")
    assert r["unchanged"] == 1 and r["sessions"] == 0
    session_file(root, extra=[{"type": "assistant", "sessionId": "abc123", "timestamp": "2026-10-01T11:00:00Z",
                               "message": {"content": [{"type": "text", "text": "Fixed: token expiry was off by one."}]}}])
    r = await sync(services, "claude-code")
    assert r["updated"] == 1
    assert any("off by one" in t for (t,) in services.db.conn.execute("SELECT text FROM chunks"))


async def test_sync_all_includes_native_connectors_and_reports_problems(services, tmp_path):
    root = tmp_path / "projects"
    session_file(root)
    claude_code.connect(services.settings, str(root))
    gmail.connect(services.settings, "personal", sign_in=False)   # no tokens in .env
    out = {r["connector"]: r for r in await sync_all(services)}
    assert out["claude-code"]["sessions"] == 1
    assert "GMAIL_REFRESH_TOKEN_PERSONAL" in out["gmail"]["errors"][0]


def test_retention_hint(tmp_path):
    f = tmp_path / "settings.json"
    assert not claude_code.retention(f)[0]                                       # missing: default 30 days
    f.write_text(json.dumps({"cleanupPeriodDays": 0}), encoding="utf-8")
    fine, what, fix = claude_code.retention(f)
    assert not fine and "0 can stop" in what and "365" in fix
    f.write_text(json.dumps({"cleanupPeriodDays": 30}), encoding="utf-8")
    assert not claude_code.retention(f)[0]
    f.write_text(json.dumps({"cleanupPeriodDays": 365, "theme": "dark"}), encoding="utf-8")
    assert claude_code.retention(f)[0]
