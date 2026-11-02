"""M67 context packs: needles copied word for word, the five-section pack, a pack only past half the model's window,
the manifest saying so, and routing by task shape (seat model → [routes] → [roles] → run → persona → default)."""

from __future__ import annotations

import json
from types import SimpleNamespace

from kbos.context import needles, pack
from kbos.runtime import scheduler, teams
from kbos.runtime.worker import worker_main
from kbos.services import Services
from tests.conftest import make_settings

NOISY = """We talked about the launch and how it felt.
Commit 7f3a9c2e1b8d fixed the importer.
The config lives at /etc/app/config.yaml for now.
It listens on port 8080 behind the proxy.
Never push to the remote from the build box.
Never give up on the idea.
Revenue and/or growth matter a lot."""


def test_each_needle_kind_is_kept_verbatim_and_plain_prose_is_not():
    got = needles.extract(NOISY)
    assert "Commit 7f3a9c2e1b8d fixed the importer." in got
    assert "The config lives at /etc/app/config.yaml for now." in got
    assert "It listens on port 8080 behind the proxy." in got
    assert not any("Never give up" in g or "launch and how it felt" in g or "and/or" in g for g in got)


def test_a_negation_without_a_load_bearing_token_is_not_a_needle():
    assert needles.extract("Never push to the remote from the build box.") == []
    assert needles.extract("Never push to /srv/build from the build box.") == ["Never push to /srv/build from the build box."]


def test_false_positives_stay_bounded_on_ordinary_prose():
    prose = "\n".join(["The team met on Monday and agreed the plan was sound and ready."] * 30
                      + ["Decided in 2026 to keep things simple."])
    assert len(needles.extract(prose)) <= 1           # only the line with a 4-digit year


def test_the_pack_has_five_sections_in_order_keeps_needles_and_fits():
    long = ("filler words about the market " * 400) + "\nPort 8080 must not be exposed.\n" + ("more filler " * 400)
    text = pack.build("Write the brief.", [{"id": "S1", "title": "Notes", "location": "notes/a.md", "body": long}], 600)
    heads = ["## Decode header", "## Task", "## Needles (verbatim)", "## Gist", "## File index"]
    assert [text.index(h) for h in heads] == sorted(text.index(h) for h in heads)
    assert "[S1] Port 8080 must not be exposed." in text and "notes/a.md" in text
    from kbos.tokens import count
    assert count(text) <= 600


def test_window_comes_from_models_then_provider_then_32k(tmp_path):
    s = make_settings(tmp_path, models={"default": "stub", "context_windows": {"stub/big": 100000}})
    assert pack.window_for(s, "stub", "big") == 100000
    s.providers["stub"].context_window = 8000
    assert pack.window_for(s, "stub", "") == 8000
    assert pack.window_for(s, "openai", "") == pack.DEFAULT_WINDOW


def test_no_pack_under_half_the_window_and_a_pack_past_it(tmp_path):
    s = make_settings(tmp_path)
    ctx = SimpleNamespace(svc=SimpleNamespace(settings=s), provider_name="stub", model="")
    items = [{"id": "S1", "title": "Note", "location": "a.md", "date": "", "passage": "Short passage, id 7f3a9c2e1b8d."}]
    text, applied = pack.fit(ctx, "task", items, lambda its: its[0]["passage"])
    assert not applied and text == "Short passage, id 7f3a9c2e1b8d." and not getattr(ctx, "pack_applied", False)
    s.providers["stub"].context_window = 200                 # a tiny window: the same material is now too big
    items[0]["passage"] = "word " * 400 + "id 7f3a9c2e1b8d"
    text, applied = pack.fit(ctx, "task", items, lambda its: its[0]["passage"])
    assert applied and ctx.pack_applied and "## Needles (verbatim)" in text and "7f3a9c2e1b8d" in text


async def test_manifest_records_prompt_tokens_and_whether_a_pack_went(services):
    run = scheduler.create_run(services, "What do my notes say about pricing?")
    for _ in range(20):
        await worker_main(services, once=True, poll=0.01, worker_id="t")
        if scheduler.get_run(services, run["id"])["status"] in ("done", "failed", "blocked", "awaiting_input"):
            break
    mans = [services.artifacts.read_json(a["id"]) for a in services.artifacts.for_run(run["id"], "manifest")]
    assert mans and all(isinstance(m["prompt_tokens"], int) and m["prompt_tokens"] > 0 for m in mans)
    assert all(m["pack_applied"] is False for m in mans)   # a short run never needs a pack


TEAM = """key: shapes
name: Shapes
mission: "Notes about {topic}"
vars:
  topic: what it's about
max_workers: 3
seats:
  - label: coder
    role: researcher
    shape: heavy-code
    brief: Look at {topic}.
  - label: pinned
    role: analyst
    shape: heavy-code
    model: stub/stub-1
    after: [coder]
    brief: Sum up {topic}.
"""


async def test_a_route_owns_its_shape_but_a_seat_model_still_wins(tmp_path):
    from kbos.config import RoleCfg
    s = make_settings(tmp_path)
    s.routes = {"heavy-code": "stub/stub-route"}
    s.roles = {"researcher": RoleCfg(provider="stub", model="stub-role")}
    s.teams_dir.mkdir(parents=True, exist_ok=True)
    (s.teams_dir / "shapes.yaml").write_text(TEAM, encoding="utf-8")
    svc = Services(s, db_path=tmp_path / "k.sqlite")
    svc.knowledge.ingest_text("Plumbing", "# Plumbing\n\nMost plumbers book jobs by phone.")
    run = teams.launch(svc, "shapes", {"topic": "plumbers"})
    first = json.loads(svc.db.conn.execute("SELECT input FROM tasks WHERE run_id=? ORDER BY created_at", (run["id"],))
                       .fetchone()[0])
    assert first["shape"] == "heavy-code"
    for _ in range(8):
        await worker_main(svc, once=True, poll=0.01, worker_id="t")
        if scheduler.get_run(svc, run["id"])["status"] in ("done", "failed", "blocked"):
            break
    routed = {r[0]: r[1] for r in svc.db.conn.execute("SELECT role, routed FROM tasks WHERE run_id=?", (run["id"],))}
    assert routed["researcher"].endswith("stub/stub-route (route heavy-code)")      # route beats [roles.researcher]
    assert routed["analyst"].endswith("stub/stub-1 (seat model)")                 # the seat's own model wins
