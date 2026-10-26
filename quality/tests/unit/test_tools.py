"""Tools + integrations: calendar idempotency, sandbox client, HTML artifacts, SSRF guard, Docs export, Notion, WhatsApp."""

from __future__ import annotations

import hashlib
import hmac
import json

import httpx
import pytest

from kbos.services import Services
from kbos.tools.calendar import create_event
from kbos.tools.gdocs import export_report, markdown_to_html
from kbos.tools.html_artifact import sanitize_html
from kbos.tools.sandbox import run_code
from kbos.tools.web_search import _block_private
from tests.conftest import Recorder


async def test_calendar_create_is_idempotent(services):
    a = await create_event(services, "Dentist", "2026-11-05T09:00")
    b = await create_event(services, "dentist ", "2026-11-05T09:00")
    assert b["duplicate"] and a["id"] == b["id"]
    assert services.db.conn.execute("SELECT COUNT(*) FROM calendar_events").fetchone()[0] == 1


async def test_sandbox_client_posts_code(settings, tmp_path):
    settings.sandbox.url = "http://sandbox:8790"
    rec = Recorder(lambda r: httpx.Response(200, json={"exit_code": 0, "stdout": "2\n", "stderr": "", "timed_out": False}))
    svc = Services(settings, db_path=tmp_path / "k.sqlite", transport=rec.transport)
    out = await run_code(svc, "print(1+1)")
    assert out["stdout"] == "2\n" and json.loads(rec.requests[0].content)["code"] == "print(1+1)"


def test_html_artifacts_strip_external_code():
    html = sanitize_html('<html><head><script src="https://evil.example/x.js"></script>'
                         '<link rel="stylesheet" href="https://cdn.example/a.css"></head><body><script>1</script></body></html>', "t")
    assert "evil.example" not in html and "cdn.example" not in html and "<script>1</script>" in html


@pytest.mark.parametrize("url", ["http://127.0.0.1/admin", "http://localhost:8787/api/memory", "http://169.254.169.254/latest", "http://10.0.0.5/"])
def test_fetch_blocks_internal_addresses(url):
    with pytest.raises(ValueError):
        _block_private(url)


def test_markdown_to_docs_html_keeps_structure_and_links():
    html = markdown_to_html("# Title\n\nIntro with **bold** [S1].\n\n- one\n- two\n\n## Sources\n- **[S1]** [Paper](https://arxiv.org/abs/1)", "Title")
    assert "<h1>Title</h1>" in html and "<ul><li>one</li>" in html.replace("\n", "")
    assert '<a href="https://arxiv.org/abs/1">Paper</a>' in html and "<sup>[S1]</sup>" in html


async def test_gdocs_export_falls_back_to_html_without_google(services):
    out = await export_report(services, "Report", "Body [S1]")
    assert out["url"] is None and "<h1>Report</h1>" in out["html"]


async def test_gdocs_export_uploads_when_connected(settings, tmp_path, monkeypatch):
    for k in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN"):
        monkeypatch.setenv(k, "x")
    from kbos.integrations import google
    google._cache.clear()

    def handler(r: httpx.Request):
        if r.url.host == "oauth2.googleapis.com":
            return httpx.Response(200, json={"access_token": "at", "expires_in": 3600})
        assert b"application/vnd.google-apps.document" in r.content
        return httpx.Response(200, json={"id": "doc1", "webViewLink": "https://docs.google.com/document/d/doc1/edit"})
    svc = Services(settings, db_path=tmp_path / "k.sqlite", transport=Recorder(handler).transport)
    out = await export_report(svc, "Report", "Body")
    assert out["url"].endswith("/doc1/edit")


async def test_notion_ingest(settings, tmp_path, monkeypatch):
    monkeypatch.setenv("NOTION_TOKEN", "secret_x")

    def handler(r: httpx.Request):
        assert r.headers["Notion-Version"] == "2022-06-28"
        if r.url.path == "/v1/search":
            return httpx.Response(200, json={"results": [{"id": "p1", "url": "https://notion.so/p1", "last_edited_time": "2026-10-01T10:00:00.000Z",
                                                           "properties": {"Name": {"type": "title", "title": [{"plain_text": "Roadmap"}]}}}],
                                             "has_more": False})
        return httpx.Response(200, json={"results": [
            {"type": "heading_2", "heading_2": {"rich_text": [{"plain_text": "Q4"}]}, "has_children": False},
            {"type": "bulleted_list_item", "bulleted_list_item": {"rich_text": [{"plain_text": "Ship the Obsidian plugin"}]}, "has_children": False}],
            "has_more": False})
    from kbos.integrations.notion import ingest_notion
    svc = Services(settings, db_path=tmp_path / "k.sqlite", transport=Recorder(handler).transport)
    stats = await ingest_notion(svc)
    assert stats["added"] == 1
    assert svc.knowledge.search("obsidian plugin")[0].source == "notion"


def _signed(secret: str, payload: dict) -> tuple[bytes, str]:
    raw = json.dumps(payload).encode()
    return raw, "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()


def _wa_payload(msg_id: str, text: str, sender: str = "351900000000") -> dict:
    return {"entry": [{"changes": [{"value": {"messages": [{"id": msg_id, "from": sender, "type": "text", "text": {"body": text}}]}}]}]}


async def test_whatsapp_signature_dedupe_and_allowlist(settings, tmp_path, monkeypatch):
    monkeypatch.setenv("WHATSAPP_APP_SECRET", "appsecret")
    monkeypatch.setenv("WHATSAPP_TOKEN", "tok")
    monkeypatch.setenv("WHATSAPP_PHONE_NUMBER_ID", "123")
    settings.integrations.whatsapp_enabled = True
    settings.integrations.whatsapp_allowed_numbers = ["351900000000"]
    rec = Recorder(lambda r: httpx.Response(200, json={"messages": [{"id": "out"}]}))
    svc = Services(settings, db_path=tmp_path / "k.sqlite", transport=rec.transport)
    from kbos.integrations.whatsapp import handle_webhook

    raw, sig = _signed("appsecret", _wa_payload("wamid.1", "/remember I prefer answers under 100 words"))
    assert await handle_webhook(svc, raw, "sha256=bad") == 401
    assert await handle_webhook(svc, raw, sig) == 200
    assert await handle_webhook(svc, raw, sig) == 200            # Meta retry
    assert len(rec.requests) == 1                                 # answered once
    assert "graph.facebook.com/v23.0/123/messages" in str(rec.requests[0].url)
    assert svc.memory.list()[0]["content"] == "I prefer answers under 100 words"

    raw2, sig2 = _signed("appsecret", _wa_payload("wamid.2", "hello", sender="999"))
    await handle_webhook(svc, raw2, sig2)
    assert len(rec.requests) == 1                                 # stranger ignored
