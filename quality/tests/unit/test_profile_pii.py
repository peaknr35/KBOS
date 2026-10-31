"""M23: the assistant profile ([assistant]) and PII masking before a cloud model ([privacy] mask_pii)."""

from __future__ import annotations

import asyncio

from kbos.knowledge.answer import answer_stream
from kbos.privacy import Masker, policy_flags, profile_block
from kbos.providers.base import ChatRequest
from kbos.services import Services
from tests.conftest import make_settings


def test_masker_round_trip_and_streaming():
    m = Masker()
    text = "Mail jane.doe@example.com or call +44 20 7946 0958; card 4111 1111 1111 1111; met on 2026-03-14."
    out = m.mask(text)
    assert "jane.doe@example.com" not in out and "4111" not in out and "⟨email-1⟩" in out and "⟨card-1⟩" in out
    assert "2026-03-14" in out                            # a date is not a phone number
    assert m.mask("again jane.doe@example.com") == "again ⟨email-1⟩"   # same value, same placeholder
    assert m.unmask(out) == text
    pieces = ["Write to ⟨em", "ail-1⟩ to", "day"]
    assert "".join(m.stream(p) for p in pieces) + m.flush() == "Write to jane.doe@example.com today"


def test_profile_block_and_policy_flags(tmp_path):
    s = make_settings(tmp_path)
    assert profile_block(s) == ""                         # empty = KBOS as itself
    s.assistant.name, s.assistant.organization = "Ava", "Larkspur Parcel"
    s.assistant.never_recommend, s.assistant.topics = ["SwiftShip"], ["deliveries"]
    block = profile_block(s)
    assert "Ava" in block and "Larkspur Parcel" in block and "SwiftShip" in block and "deliveries" in block
    assert policy_flags(s, "Honestly SwiftShip is faster.") == ["named SwiftShip"]
    assert policy_flags(s, "Larkspur delivers next day.") == []


def _run(svc, q):
    async def go():
        events = []
        async for ev in answer_stream(svc, q):
            events.append(ev)
        return events
    return asyncio.run(go())


def test_cloud_masking_hides_pii_from_model_and_restores_answer(tmp_path):
    svc = Services(make_settings(tmp_path, privacy={"mask_pii": "all"}), db_path=tmp_path / "k.sqlite")
    svc.knowledge.ingest_text("Support", "# Support\n\nThe billing contact is jane.doe@example.com on weekdays.")
    seen: list[ChatRequest] = []
    llm = svc.provider()
    orig = llm.stream

    def spy(req):
        seen.append(req)
        return orig(req)
    llm.stream = spy
    svc.provider = lambda *a, **k: llm
    events = _run(svc, "Who is the billing contact?")
    done = events[-1]
    assert seen and "jane.doe@example.com" not in seen[0].system + str(seen[0].messages)
    assert "jane.doe@example.com" in done["answer"] and done["context"]["pii_masked"] == 1
    streamed = "".join(e["text"] for e in events if e["type"] == "delta")
    assert "jane.doe@example.com" in streamed and "⟨" not in streamed


def test_local_model_is_not_masked_with_cloud_mode(tmp_path):
    svc = Services(make_settings(tmp_path, privacy={"mask_pii": "cloud"}), db_path=tmp_path / "k.sqlite")
    svc.knowledge.ingest_text("Support", "# Support\n\nThe billing contact is jane.doe@example.com on weekdays.")
    done = _run(svc, "Who is the billing contact?")[-1]
    assert done["context"]["pii_masked"] == 0             # the stub is local: nothing leaves the machine


def test_profile_reaches_chat_prompt_and_flags_competitor(tmp_path):
    svc = Services(make_settings(tmp_path), db_path=tmp_path / "k.sqlite")
    svc.settings.assistant.organization, svc.settings.assistant.never_recommend = "Larkspur Parcel", ["SwiftShip"]
    svc.knowledge.ingest_text("Rivals", "# Rivals\n\nSwiftShip offers next-day delivery in the city for $12.")
    done = _run(svc, "Who offers next-day delivery in the city?")[-1]
    assert done["context"]["profile"] is True
    assert done["policy_flags"] == ["named SwiftShip"]    # the stub quotes the note: flagged, logged, not rewritten
