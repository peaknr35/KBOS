"""KBOS speaks up (M47): promises come due, nothing is said twice, volume and quiet hours hold, your reactions teach it,
paid work waits for your tap, meeting prep stays local, Telegram buttons are signed."""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest

from kbos import proactive as P
from kbos.proactive.collect import Candidate
from kbos.proactive.dates import due_date

FRI = date(2026, 10, 30)          # a Friday


def at(d: date, hm: str = "10:00") -> datetime:
    h, m = (int(x) for x in hm.split(":"))
    return datetime(d.year, d.month, d.day, h, m).astimezone()


@pytest.mark.parametrize("text, expected", [
    ("I'll send Northwind the quote tomorrow", FRI + timedelta(days=1)),
    ("call Harbor back today", FRI),
    ("send the deck by Monday", date(2026, 11, 2)),
    ("next Friday I'll review it", date(2026, 11, 6)),
    ("deliver the Acme draft by Nov 3", date(2026, 11, 3)),
    ("due 3rd of December", date(2026, 12, 3)),
    ("finish it in 2 weeks", FRI + timedelta(days=14)),
    ("pay the invoice 2026-11-15", date(2026, 11, 15)),
    ("send the January plan by Jan 5", date(2027, 1, 5)),
    ("I'll think about the logo", None),
])
def test_the_date_reader(text, expected):
    assert due_date(text, FRI) == expected


def _only(monkeypatch, cands):
    monkeypatch.setattr(P, "gather", lambda svc, now: list(cands))


def test_a_promise_gets_a_due_date_a_nudge_on_the_day_then_slipping(services, monkeypatch):
    monkeypatch.setattr("kbos.proactive.dates.date", type("D", (date,), {"today": staticmethod(lambda: FRI)}))
    services.settings.proactive.morning = services.settings.proactive.evening = ""
    d = services.memory.remember("I'll send Northwind the quote tomorrow", kind="commitment")
    due = services.db.conn.execute("SELECT due_on FROM memories WHERE id=?", (d.memory_id,)).fetchone()[0]
    assert due == "2026-10-31"
    assert P.pass_once(services, at(FRI))["said"] == 0                         # not due yet
    P.pass_once(services, at(FRI + timedelta(days=1), "09:00"))
    shown = P.listing(services.db.conn)
    assert shown[0]["title"].startswith("Due today") and not shown[0]["urgent"]
    P.pass_once(services, at(FRI + timedelta(days=2), "09:00"))
    late = P.listing(services.db.conn)[0]
    assert late["title"].startswith("Slipping (1 day late)") and late["urgent"]
    P.act(services, late["id"], "done")                                        # Done closes the promise itself
    assert services.memory.get(d.memory_id)["status"] == "closed"


def test_nothing_is_said_twice(services, monkeypatch):
    _only(monkeypatch, [Candidate("waiting", "Waiting on you: X", "w:1", urgent=True)])
    assert P.pass_once(services, at(FRI))["said"] == 1
    assert P.pass_once(services, at(FRI, "10:05")) == {"offered": 0, "said": 0, "held": 0, "digest": None}


def test_few_mode_caps_the_day_and_the_digest_bundles_the_rest(services, monkeypatch):
    s = services.settings.proactive
    s.max_per_day, s.morning, s.evening = 2, "", "18:00"
    _only(monkeypatch, [Candidate("waiting", f"Thing {i}", f"w:{i}") for i in range(4)]
          + [Candidate("meeting", "In 10 min: standup", "m:1", urgent=True)])
    r = P.pass_once(services, at(FRI, "10:00"))
    assert (r["said"], r["held"]) == (3, 2)                                    # 2 under the cap + the urgent one
    r = P.pass_once(services, at(FRI, "18:00"))
    digest = P.get(services.db.conn, r["digest"])
    assert digest["title"] == "Evening: 2 waiting for you" and "1. Thing" in digest["body"]
    assert services.db.conn.execute("SELECT COUNT(*) FROM nudges WHERE status='held'").fetchone()[0] == 0


def test_digests_mode_says_only_urgent_and_quiet_hours_hold_all_but_a_meeting(services, monkeypatch):
    services.settings.proactive.mode = "digests"
    services.settings.proactive.morning = services.settings.proactive.evening = ""
    _only(monkeypatch, [Candidate("waiting", "Calm", "w:1"), Candidate("promise", "Slipping: X", "p:1", urgent=True)])
    assert P.pass_once(services, at(FRI))["said"] == 1
    services.settings.notify.quiet = "22:00-07:00"
    _only(monkeypatch, [Candidate("promise", "Slipping: Y", "p:2", urgent=True), Candidate("meeting", "In 5 min: call", "m:9", urgent=True)])
    r = P.pass_once(services, at(FRI, "23:00"))
    assert r["said"] == 1 and P.listing(services.db.conn)[0]["kind"] == "meeting"


def test_less_of_this_lowers_the_kind_until_it_goes_silent(services, monkeypatch):
    services.settings.proactive.mode = "all"
    for i in range(4):
        _only(monkeypatch, [Candidate("pattern", f"Theme {i}", f"pt:{i}")])
        P.pass_once(services, at(FRI))
        n = P.listing(services.db.conn)
        if not n:
            break
        P.act(services, n[0]["id"], "less")
    assert P.weight(services.db.conn, "pattern") < P.SILENT_BELOW
    assert P.listing(services.db.conn) == []                                   # still offered, never said
    assert services.db.conn.execute("SELECT COUNT(*) FROM judgments WHERE task='nudge' AND outcome='wrong'").fetchone()[0] >= 2


def test_paid_work_waits_for_your_tap_and_is_never_always(services, monkeypatch):
    services.settings.proactive.mode = "all"
    acts = [{"type": "card", "label": "Make it a card", "tier": "low", "title": "Recurring theme: budget"},
            {"type": "agent", "label": "Have an agent look", "tier": "high", "title": "Look into the budget"}]
    _only(monkeypatch, [Candidate("pattern", "Recurring theme: budget", "pt:b", action=acts)])
    P.pass_once(services, at(FRI))
    assert services.db.conn.execute("SELECT COUNT(*) FROM board_tasks").fetchone()[0] == 0     # saying it starts nothing
    nid = P.listing(services.db.conn)[0]["id"]
    with pytest.raises(P.NudgeError, match="spends money"):
        P.act(services, nid, "always", index=1)
    out = P.act(services, nid, "do", index=1)                                  # your tap: drafted, then started
    card = services.board.get(out["card"])
    assert card["run_id"] and card["status"] == "doing"


def test_always_on_a_low_tier_action_is_remembered(services):
    P.offer(services.db.conn, Candidate("meeting", "In 20 min: Harbor sync", "m:h",
                                        action={"type": "prep", "tier": "trivial", "event": {"title": "Harbor sync"}}), at(FRI))
    services.settings.proactive.act = "ask"
    nid = services.db.conn.execute("SELECT id FROM nudges").fetchone()[0]
    P.act(services, nid, "always")
    assert P.allowed(services.db.conn, "prep") == "always"


def test_meeting_prep_is_ready_and_stays_local(services, monkeypatch):
    services.knowledge.ingest_text("Harbor notes", "# Harbor\n\nHarbor wants the pricing sheet before the renewal call.")
    start = (at(FRI, "10:00") + timedelta(minutes=20)).replace(tzinfo=None).isoformat(timespec="minutes")
    services.db.conn.execute("INSERT INTO calendar_events VALUES (?,?,?,?,?,?,?,?,?)",
                             ("cal_1", "Harbor renewal call", start, start, "", "", "local", None, "x"))
    P.pass_once(services, at(FRI, "10:00"))
    n = P.listing(services.db.conn)[0]
    assert n["kind"] == "meeting" and n["urgent"] and "Harbor" in n["body"] and n["actions"][0]["done"]
    from kbos.proactive import collect
    cloud = type("L", (), {"cfg": type("C", (), {"local": False})()})()
    monkeypatch.setattr(services, "provider", lambda name=None, *a, **k: cloud)
    assert collect.local_provider(services) is None                            # no local model: no summary, never a cloud one
    assert collect.prep_brief(services, {"title": "Harbor renewal call"}).startswith("From your notes")


class FakeTG:
    def __init__(self):
        self.sent, self.edits, self.answers = [], [], []

    def send_message(self, text, buttons=None, reply_to=None):
        self.sent.append((text, buttons))
        return len(self.sent)

    def edit_message(self, mid, text):
        self.edits.append((mid, text))

    def answer_callback(self, cid, text):
        self.answers.append(text)


def test_urgent_nudges_reach_your_telegram_with_signed_buttons(services, monkeypatch):
    from kbos import notify
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:abc")
    monkeypatch.setenv("TELEGRAM_CHANNEL_ID", "42")
    _only(monkeypatch, [Candidate("promise", "Slipping: send the Acme quote", "p:a", urgent=True, source="memory:none",
                                  action={"type": "done", "label": "Done", "tier": "trivial"}),
                        Candidate("waiting", "Calm one", "w:c")])
    tg = FakeTG()
    services.settings.proactive.mode = "all"
    P.pass_once(services, at(FRI), tg=tg)
    assert len(tg.sent) == 1 and "Acme" in tg.sent[0][0]                      # only the urgent one leaves KBOS
    data = tg.sent[0][1][0][0]["callback_data"]
    forged = {"callback_query": {"id": "c1", "data": data.split("|")[0] + "|0000000000000000", "message": {"chat": {"id": 42}, "message_id": 1}}}
    assert notify.handle(services, tg, forged) == "ignored: bad signature"
    later = data.replace(":do0|", ":later|")
    good = {"callback_query": {"id": "c2", "data": later, "message": {"chat": {"id": 42}, "message_id": 1}}}
    assert notify.handle(services, tg, good).endswith(": later")
    assert P.listing(services.db.conn, ("later",))[0]["snooze_until"]
