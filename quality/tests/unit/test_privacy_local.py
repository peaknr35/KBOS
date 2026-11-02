"""Local really means local (M64): under privacy "local" no connection sends anything off this computer unless you named
it in [privacy] local_allow, and the privacy notice lists every connection that does."""

import asyncio

import pytest

from kbos import notify
from kbos.integrations import google, whatsapp
from kbos.privacy import leaves_machine, notice, outbound
from kbos.storage_remote import archive
from kbos.storage_remote.store import RemoteStore, StorageDisabled, enabled


@pytest.fixture
def telegram_keys(monkeypatch):
    from cryptography.fernet import Fernet  # noqa: F401 - the storage key format is checked by load_key
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:fake")
    monkeypatch.setenv("TELEGRAM_CHANNEL_ID", "-100123")
    monkeypatch.setattr("kbos.storage_remote.store.load_key", lambda: b"k" * 32)


def test_local_turns_every_connection_off(services, telegram_keys):
    s = services.settings
    s.privacy.level = "local"
    assert outbound(s, "telegram") and outbound(s, "whatsapp") and outbound(s, "google") and outbound(s, "calendar")
    assert not notify.enabled(s) and not enabled(s)
    with pytest.raises(StorageDisabled, match="local"):
        RemoteStore(services.db, s.data_dir, settings=s)._require()
    assert archive.backup_db(services) is None
    assert leaves_machine(s) == [] and "nothing leaves this computer" in notice(s)


def test_a_named_exception_works_and_the_notice_says_so(services, telegram_keys):
    s = services.settings
    s.privacy.level, s.privacy.local_allow = "local", ["telegram"]
    assert outbound(s, "telegram") is None and enabled(s)
    assert any("Telegram" in x for x in leaves_machine(s))
    assert "nothing leaves" not in notice(s).split("Right now:")[1].split("\n")[0]
    assert outbound(s, "google")                                   # only what you named


def test_whatsapp_and_google_send_nothing_under_local(services, monkeypatch):
    s = services.settings
    s.privacy.level = "local"
    s.integrations.whatsapp_enabled = True
    sent = []
    monkeypatch.setattr("httpx.AsyncClient.post", lambda *a, **k: sent.append(a))
    asyncio.run(whatsapp.send_text(services, "+10000000000", "hi"))
    assert sent == []
    assert asyncio.run(whatsapp.handle_webhook(services, b"{}", None)) == 404
    with pytest.raises(google.GoogleNotConfigured, match="local"):
        asyncio.run(google.access_token(services))


def test_hybrid_keeps_todays_rules(services, telegram_keys):
    s = services.settings
    s.privacy.level = "hybrid"
    assert outbound(s, "telegram") is None and enabled(s)
