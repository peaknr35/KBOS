"""M27: phone alerts through the owner's Telegram bot — each alert once, edited when handled, buttons that answer the
right item, nothing from another chat or with a forged signature."""

from __future__ import annotations

from datetime import datetime

import pytest

from kbos import notify
from kbos.runtime import scheduler, teams
from tests.unit.runtime.test_teams import TEAM, _svc

CHAT = "123456"


class FakeTelegram:
    def __init__(self):
        self.sent, self.edits, self.answers, self.n = [], [], [], 100

    def send_message(self, text, buttons=None, chat="", reply_to=None):
        self.n += 1
        self.sent.append({"id": self.n, "text": text, "buttons": buttons})
        return self.n

    def edit_message(self, message_id, text, chat=""):
        self.edits.append((message_id, text))
        return True

    def answer_callback(self, callback_id, text=""):
        self.answers.append(text)


@pytest.fixture
def svc(tmp_path, monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:fake-token-for-tests")
    monkeypatch.setenv("TELEGRAM_CHANNEL_ID", CHAT)
    return _svc(tmp_path, team=TEAM)


def _tool_question(svc):
    """A run with a worker waiting for a tool approval (what the Inbox shows)."""
    run = teams.launch(svc, "mini", {"topic": "plumbers"})
    t = scheduler.claim_next(svc, "w")
    svc.db.conn.execute("UPDATE tasks SET status='awaiting_input', question=? WHERE id=?",
                        ("Approve running this on your computer: `dir`? (approve / deny)", t["id"]))
    return run, t


def _press(sent, label, chat=CHAT):
    btn = next(b for row in sent["buttons"] for b in row if b["text"] == label)
    return {"update_id": 1, "callback_query": {"id": "cb1", "data": btn["callback_data"],
                                               "message": {"message_id": sent["id"], "chat": {"id": int(chat)}}}}


def test_enabled_needs_the_bot_and_a_chat(svc, monkeypatch):
    assert notify.enabled(svc.settings)
    svc.settings.notify.telegram = "off"
    assert not notify.enabled(svc.settings)
    svc.settings.notify.telegram = "auto"
    monkeypatch.delenv("TELEGRAM_CHANNEL_ID")
    assert not notify.enabled(svc.settings)


def test_each_alert_once_then_handled(svc):
    tg = FakeTelegram()
    run, t = _tool_question(svc)
    assert notify.pass_once(svc, tg)["sent"] == 1
    assert "Approve running this" in tg.sent[0]["text"] and [b["text"] for b in tg.sent[0]["buttons"][0]] == ["Approve", "Deny"]
    assert notify.pass_once(svc, tg)["sent"] == 0                                # once
    scheduler.answer_task(svc, run["id"], "approve", task_id=t["id"])          # answered in the dashboard instead
    assert notify.pass_once(svc, tg)["settled"] == 1 and tg.edits[-1][0] == tg.sent[0]["id"]


def test_a_button_answers_the_right_item(svc):
    tg = FakeTelegram()
    run, t = _tool_question(svc)
    notify.pass_once(svc, tg)
    assert notify.handle(svc, tg, _press(tg.sent[0], "Approve")).startswith("answered task:")
    row = svc.db.conn.execute("SELECT status, answer FROM tasks WHERE id=?", (t["id"],)).fetchone()
    assert row[0] == "queued" and row[1] == "approve"
    assert notify.handle(svc, tg, _press(tg.sent[0], "Approve")) == "ignored: unknown or handled"   # pressed twice


def test_forged_chats_and_signatures_are_ignored(svc):
    tg = FakeTelegram()
    _tool_question(svc)
    notify.pass_once(svc, tg)
    assert notify.handle(svc, tg, _press(tg.sent[0], "Approve", chat="999")) == "ignored: not your chat"
    forged = _press(tg.sent[0], "Approve")
    forged["callback_query"]["data"] = "approve|0000000000000000"
    assert notify.handle(svc, tg, forged) == "ignored: unknown or handled"
    wrong = _press(tg.sent[0], "Approve")
    wrong["callback_query"]["data"] = "yes|" + wrong["callback_query"]["data"].split("|")[1]
    assert notify.handle(svc, tg, wrong) == "ignored: bad action"


def test_the_test_message_button_answers_and_changes_nothing(svc, monkeypatch):
    tg = FakeTelegram()
    monkeypatch.setattr(notify, "client", lambda settings: tg)
    notify.test_message(svc)
    assert notify.handle(svc, tg, _press(tg.sent[0], "Tap to test")) == "test tap"
    assert tg.answers[-1].startswith("KBOS got your tap") and tg.edits[-1][0] == tg.sent[0]["id"]
    forged = _press(tg.sent[0], "Tap to test")
    forged["callback_query"]["data"] = "ping|0000000000000000"
    assert notify.handle(svc, tg, forged) == "ignored: unknown or handled"


def test_reply_to_a_question_answers_it(svc):
    tg = FakeTelegram()
    teams.launch(svc, "mini", {"topic": "plumbers"})
    t = scheduler.claim_next(svc, "w")
    svc.db.conn.execute("UPDATE tasks SET status='awaiting_input', question='Which city?' WHERE id=?", (t["id"],))
    notify.pass_once(svc, tg)
    assert "Reply to this message" in tg.sent[0]["text"]
    msg = {"update_id": 2, "message": {"text": "Leeds", "chat": {"id": int(CHAT)}, "reply_to_message": {"message_id": tg.sent[0]["id"]}}}
    assert notify.handle(svc, tg, msg).endswith(": text")
    assert svc.db.conn.execute("SELECT answer FROM tasks WHERE id=?", (t["id"],)).fetchone()[0] == "Leeds"


def test_quiet_hours_hold_alerts(svc):
    svc.settings.notify.quiet = "23:00-07:00"
    assert notify.quiet(svc.settings, datetime(2026, 10, 29, 2, 0)) and not notify.quiet(svc.settings, datetime(2026, 10, 29, 9))
    tg = FakeTelegram()
    _tool_question(svc)
    assert notify.pass_once(svc, tg, at=datetime(2026, 10, 29, 2, 0))["sent"] == 0
    assert notify.pass_once(svc, tg, at=datetime(2026, 10, 29, 8, 0))["sent"] == 1


def test_turning_alerts_on_never_floods_old_runs(svc):
    run = teams.launch(svc, "mini", {"topic": "plumbers"})
    scheduler._finish_run(svc, run["id"], "done", "ok", None)
    tg = FakeTelegram()
    assert notify.pass_once(svc, tg)["sent"] == 0                                # first pass: old news marked, not sent
    run2 = teams.launch(svc, "mini", {"topic": "leeds"})
    scheduler._finish_run(svc, run2["id"], "done", "ok", None)
    assert notify.pass_once(svc, tg)["sent"] == 1 and "team mini finished" in tg.sent[-1]["text"]
