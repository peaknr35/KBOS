"""A client's KBOS shows the client's name and colour ([assistant]); an empty profile is plain KBOS."""

from __future__ import annotations

from fastapi.testclient import TestClient

from kbos.api.app import create_app
from kbos.services import Services
from tests.conftest import make_settings


def brand(tmp_path, monkeypatch, **assistant) -> dict:
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    s = make_settings(tmp_path, assistant=assistant)
    return TestClient(create_app(Services(s, db_path=tmp_path / "kbos.sqlite"))).get("/api/config").json()["brand"]


def test_plain_kbos_has_an_empty_brand(tmp_path, monkeypatch):
    assert brand(tmp_path, monkeypatch) == {"name": "", "organization": "", "accent": ""}


def test_client_name_and_colour(tmp_path, monkeypatch):
    b = brand(tmp_path, monkeypatch, name="Harbor Assistant", organization="Harbor Clinic", accent="#1d4ed8")
    assert b == {"name": "Harbor Assistant", "organization": "Harbor Clinic", "accent": "#1d4ed8"}


def test_only_a_plain_hex_colour_reaches_the_page(tmp_path, monkeypatch):
    assert brand(tmp_path, monkeypatch, accent="red; background:url(x)")["accent"] == ""


def test_client_pitch_and_up_to_three_standouts(tmp_path, monkeypatch):
    b = brand(tmp_path, monkeypatch, organization="Harbor Group", pitch="Ask one question across all your companies.",
              standouts=["Only your word changes a fact", "Companies kept apart", "Says I don't know", "a fourth", " "])
    assert b["pitch"] == "Ask one question across all your companies."
    assert b["standouts"] == ["Only your word changes a fact", "Companies kept apart", "Says I don't know"]


def test_client_examples_replace_the_home_questions(tmp_path, monkeypatch):
    b = brand(tmp_path, monkeypatch, examples=["Who owes us money across both companies?", " ", "a", "b", "c", "d"])
    assert b["examples"] == ["Who owes us money across both companies?", "a", "b", "c"]
    assert "examples" not in brand(tmp_path / "plain", monkeypatch)


def test_answers_say_i_dont_know_and_ask_back():
    from kbos.knowledge.answer import SYSTEM
    assert "I don't know: missing" in SYSTEM and "not specified" in SYSTEM and "ask the user one short question" in SYSTEM
