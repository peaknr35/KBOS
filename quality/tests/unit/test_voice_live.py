"""The cloud realtime voice (M48, voice/live.py) with a fake Live API socket, no network: it runs only with cloud
privacy, a key and budget room; it is only the voice (the model's own words are never played); a replaced version or
an utterance you already followed with another is never spoken; talking over it stops speech, never work; every
minute is metered into the usage ledger the daily cap reads."""

from __future__ import annotations

import asyncio
import base64
import json

import pytest

from kbos import budget
from kbos.voice import ledger as L
from kbos.voice import live


class FakeLive:
    """Stands in for the Live API socket: we push what Google would say, it records what KBOS sent."""

    def __init__(self, script=()):
        self.sent: list[dict] = []
        self.q: asyncio.Queue = asyncio.Queue()
        self.closed = False
        for m in script:
            self.q.put_nowait(m)

    async def send(self, msg):
        self.sent.append(msg)

    async def recv(self):
        return await self.q.get()

    async def close(self):
        self.closed = True

    def push(self, *msgs):
        for m in msgs:
            self.q.put_nowait(m)

    def says(self) -> list[str]:
        return [m["realtimeInput"]["text"] for m in self.sent if "text" in m.get("realtimeInput", {})]


def heard(text):
    return {"serverContent": {"inputTranscription": {"text": text}}}


def audio(seconds=0.1):
    pcm = b"\x01\x00" * int(live.RATE_OUT * seconds)
    return {"serverContent": {"modelTurn": {"parts": [{"inlineData": {"mimeType": "audio/pcm;rate=24000", "data": base64.b64encode(pcm).decode()}}]}}}


DONE = {"serverContent": {"turnComplete": True}}


@pytest.fixture
def cloud(services, monkeypatch):
    s = services.settings
    s.voice.engine = "gemini_live"
    s.privacy.level = "hybrid"
    s.budget.daily_usd = 1.0
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    budget.forget_cache()
    return services


def test_it_refuses_unless_privacy_key_and_budget_all_allow_it(cloud, monkeypatch):
    assert live.refuse(cloud) is None
    cloud.settings.privacy.level = "local"
    assert "privacy level" in live.refuse(cloud) and "privacy level" in live.refuse(cloud, compare=True)
    cloud.settings.privacy.level = "cloud"
    monkeypatch.delenv("GEMINI_API_KEY")
    assert "GEMINI_API_KEY" in live.refuse(cloud)
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    cloud.settings.budget.daily_usd = 0
    assert "daily budget" in live.refuse(cloud)
    cloud.settings.budget.daily_usd = 1.0
    from kbos.storage import activity
    activity(cloud.db.conn, "usage", "earlier runs", {"cost_usd": 0.999})
    assert "no room" in live.refuse(cloud)
    cloud.settings.voice.engine = "local"
    assert "engine" in live.refuse(cloud)


def test_the_owner_default_keeps_it_off(services):
    services.settings.privacy.level = "local"           # the owner's level today
    services.settings.voice.engine = "gemini_live"
    assert live.refuse(services)


async def test_setup_pins_the_model_and_tells_it_to_be_only_the_voice(cloud):
    t = FakeLive([{"setupComplete": {}}])
    s = live.LiveSession(cloud, t)
    await s.start()
    setup = t.sent[0]["setup"]
    assert setup["model"] == "models/gemini-3.8-live" and setup["generationConfig"]["responseModalities"] == ["AUDIO"]
    assert "inputAudioTranscription" in setup and "never" in setup["systemInstruction"]["parts"][0]["text"]
    await s.audio(b"\x00\x00" * 1600)
    blob = t.sent[-1]["realtimeInput"]["audio"]
    assert blob["mimeType"] == "audio/pcm;rate=16000" and abs(s.sec_in - 0.1) < 1e-9


async def run_relay(svc, t, steps):
    """Run a relay over a fake socket; `steps` are (what Google says) lists, with time for turns to finish between."""
    got: list = []

    async def send(m):
        got.append(m)
    s = live.LiveSession(svc, t)
    relay = live.Relay(svc, s, send)
    pump = asyncio.create_task(relay.pump())
    for msgs in steps:
        if callable(msgs):
            await msgs(relay)
        else:
            t.push(*msgs)
        for _ in range(500):
            await asyncio.sleep(0.01)
            if t.q.empty() and not relay.tasks:
                break
    t.push(None)
    await pump
    await relay.close()
    return got, s


async def test_a_question_goes_through_the_ledger_and_only_kbos_words_are_spoken(cloud):
    cloud.knowledge.ingest_text("Atlas", "# Atlas\n\nWe picked Postgres for the ledger.")
    t = FakeLive()
    got, s = await run_relay(cloud, t, [
        [heard("what did we pick "), heard("for the Atlas ledger?"), audio(), DONE],  # the model answering on its own
        [audio(0.2), DONE],                                                            # the reply KBOS asked it to say
    ])
    events = [g for g in got if isinstance(g, dict)]
    turn = next(e for e in events if e["type"] == "turn")
    assert turn["op"] == "talk" and "Postgres" in turn["reply"]
    assert t.says() and t.says()[0].startswith("SAY: ") and "Postgres" in t.says()[0]
    pcm = [g for g in got if isinstance(g, bytes)]
    assert len(pcm) == 1                                          # its own answer was dropped, KBOS's reply played
    spoken = next(e for e in events if e["type"] == "spoken")
    assert spoken["task"]["id"] == turn["task"]["id"]             # the dashboard sends the receipt after playback
    row = L.latest(cloud.db.conn, turn["task"]["id"])
    assert row["delivered"] == 0                                  # generated is not delivered: only a playback receipt is


async def test_talking_over_it_stops_speech_but_not_the_work(cloud):
    t = FakeLive()
    got, _ = await run_relay(cloud, t, [
        [heard("research the best CRM for a small bakery"), DONE],
        [audio(), {"serverContent": {"interrupted": True}}, audio(), DONE],
    ])
    events = [g for g in got if isinstance(g, dict)]
    assert [e for e in events if e["type"] == "turn"] and next(e for e in events if e["type"] == "turn")["op"] == "new", events
    assert {"type": "stop", "why": "interrupted"} in events
    assert len([g for g in got if isinstance(g, bytes)]) == 1    # nothing after the interruption
    live_tasks = L.live(cloud.db.conn)
    assert live_tasks and live_tasks[0]["status"] == "live"      # the work goes on


async def test_saying_stop_stops_speech_and_cancels_nothing(cloud):
    t = FakeLive()
    got, _ = await run_relay(cloud, t, [
        [heard("research the best CRM for a small bakery"), DONE],
        [heard("stop"), DONE],
    ])
    turns = [e for e in got if isinstance(e, dict) and e["type"] == "turn"]
    assert [x["op"] for x in turns] == ["new", "stop"]
    assert len(t.says()) == 1                                    # "stop" is never answered out loud
    assert L.live(cloud.db.conn)                                 # still running


async def test_a_reply_to_an_utterance_you_already_followed_is_never_spoken(cloud, monkeypatch):
    from kbos.voice import turn as T
    release = asyncio.Event()
    real = T.turn

    async def slow(svc, text, channel="web"):
        if text.startswith("first"):
            await release.wait()
        return await real(svc, text, channel)
    monkeypatch.setattr(T, "turn", slow)
    t = FakeLive()

    async def let_go(_relay):
        release.set()
    got, _ = await run_relay(cloud, t, [[heard("first question about nothing"), DONE], [heard("hello there"), DONE], let_go])
    turns = [e["transcript"] for e in got if isinstance(e, dict) and e["type"] == "turn"]
    assert set(turns) == {"first question about nothing", "hello there"}
    assert len(t.says()) == 1                                    # only the newer one was said


async def test_a_replaced_version_is_never_spoken_and_stops_mid_sentence(cloud):
    conn = cloud.db.conn
    task = L.open_task(conn, "draft the plan", "run")
    L.finish(conn, task["id"], 1, "Here is the old plan.")
    t = FakeLive()
    got: list = []

    async def send(m):
        got.append(m)
    s = live.LiveSession(cloud, t)
    relay = live.Relay(cloud, s, send)
    await relay.client({"type": "play", "task_id": task["id"], "version": 1})
    assert t.says() == ["SAY: Here is the old plan."]
    conn.execute("UPDATE task_ledger SET status='replaced' WHERE id=?", (task["id"],))   # a correction came in
    L.open_task(conn, "draft the plan\nCorrection: read-only", "run", task_id=task["id"], version=2)
    t.push(audio(), DONE, None)
    await relay.pump()
    assert not [g for g in got if isinstance(g, bytes)] and {"type": "stop", "why": "replaced"} in got
    await relay.client({"type": "play", "task_id": task["id"], "version": 1})             # asked again: refused
    assert got[-1]["type"] == "refused" and len(t.says()) == 1


async def test_the_stop_button_hushes_without_cancelling(cloud):
    t = FakeLive()
    got: list = []

    async def send(m):
        got.append(m)
    s = live.LiveSession(cloud, t)
    relay = live.Relay(cloud, s, send)
    await s.say("A long answer.")
    await relay.client({"type": "stop"})
    t.push(audio(), DONE, None)
    await relay.pump()
    assert not [g for g in got if isinstance(g, bytes)]
    assert not any(isinstance(g, dict) and g.get("type") == "turn" for g in got)


async def test_every_minute_is_metered_into_the_usage_ledger(cloud):
    t = FakeLive()
    s = live.LiveSession(cloud, t)
    await s.audio(b"\x00\x00" * live.RATE_IN * 60)                # a minute of you talking
    t.push(audio(60), DONE, None)                                 # a minute of it talking (even dropped audio is paid)
    async for _ in s.events():
        pass
    ev = json.loads(cloud.db.conn.execute("SELECT data FROM events WHERE type='usage' ORDER BY id DESC LIMIT 1").fetchone()[0])
    assert ev["role"] == "voice" and ev["provider"] == "gemini" and ev["minutes"] == 2.0
    assert ev["cost_usd"] == pytest.approx(0.0045 + 0.018, abs=1e-6)          # 25 tokens/s at $3 in, $12 out per 1M
    assert budget.spent(cloud.db.conn)["cost_usd"] == pytest.approx(0.0225, abs=1e-6)
    assert s.record() == 0.0                                                  # nothing new: nothing counted twice


def test_a_session_ends_before_the_budget_could_run_out(cloud):
    from kbos.storage import activity
    assert live.max_seconds(cloud) == 600                                     # [voice] live_max_minutes
    activity(cloud.db.conn, "usage", "earlier runs", {"cost_usd": 0.977})     # $0.023 left: about a minute
    assert 50 <= live.max_seconds(cloud) <= 61


def test_compare_hears_a_recording_through_the_live_api(cloud, tmp_path, monkeypatch):
    import io
    import wave
    from kbos.voice import compare as C
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)  # noqa: E702
        w.writeframes(b"\x00\x00" * 8000)
    (tmp_path / "a.wav").write_bytes(buf.getvalue())
    (tmp_path / "a.txt").write_text("cancel the research", encoding="utf-8")
    (tmp_path / "a.op").write_text("cancel", encoding="utf-8")
    fake = FakeLive([{"setupComplete": {}}, heard("cancel the "), heard("research"), DONE])

    real = live.hear_async
    monkeypatch.setattr(live, "hear_async", lambda svc, audio, suffix=".wav": real(svc, audio, suffix, transport=fake))
    monkeypatch.setattr(C, "engines", lambda svc: {"local": lambda a, s: "cancel the research",
                                                  "gemini_live": lambda a, s: live.hear(svc, a, s)})
    both = C.compare_all(cloud, str(tmp_path))
    assert [r["engine"] for r in both] == ["local", "gemini_live"]
    cloud_row = both[1]
    assert cloud_row["wer"] == 0.0 and cloud_row["rows"][0]["heard"] == "cancel the research"
    assert fake.sent[-1] == {"realtimeInput": {"audioStreamEnd": True}} and fake.closed
    cloud.settings.privacy.level = "local"
    assert "privacy" in C.compare_all(cloud, str(tmp_path))[1]["refused"]
    with pytest.raises(ValueError, match="can't run"):
        C.compare(cloud, str(tmp_path), "gemini_live")


def test_the_dashboard_socket_needs_your_token_and_this_site(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from kbos.api.app import create_app
    from kbos.services import Services
    from tests.conftest import make_settings
    monkeypatch.setenv("KBOS_API_TOKEN", "owner-secret")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    s = make_settings(tmp_path)
    s.voice.engine, s.budget.daily_usd = "gemini_live", 1.0
    svc = Services(s, db_path=tmp_path / "k.sqlite")
    fake = FakeLive([{"setupComplete": {}}])

    async def fake_connect(_svc):
        return fake
    monkeypatch.setattr(live, "connect", fake_connect)
    c = TestClient(create_app(svc))
    with c.websocket_connect("/api/voice/live") as ws:
        ws.send_text(json.dumps({"type": "hello", "token": "wrong"}))
        assert ws.receive_json()["reason"] == "missing or invalid API token"
    with c.websocket_connect("/api/voice/live", headers={"origin": "https://evil.example"}) as ws:
        assert ws.receive_json()["type"] == "refused"
    with c.websocket_connect("/api/voice/live") as ws:
        ws.send_text(json.dumps({"type": "hello", "token": "owner-secret"}))
        assert ws.receive_json()["type"] == "ready"
        ws.send_bytes(b"\x00\x00" * 160)
        ws.send_text(json.dumps({"type": "stop"}))
        assert ws.receive_json() == {"type": "stop", "why": "stop button"}
    assert any("audio" in m.get("realtimeInput", {}) for m in fake.sent)
    h = {"Authorization": "Bearer owner-secret"}
    assert c.get("/api/voice", headers=h).json()["realtime"]["ready"] is True
    svc.settings.privacy.level = "local"
    r = c.get("/api/voice", headers=h).json()["realtime"]
    assert r["ready"] is False and "privacy" in r["why"]
