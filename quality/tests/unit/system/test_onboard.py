"""M55 part 2: the setup interview configures KBOS from the owner's answers, and their questions become proof."""

from __future__ import annotations

import asyncio

import pytest

from kbos import onboard as O
from kbos.paths import NEXT_YES_TEMPLATE, SETTINGS_EXAMPLE

ANSWERS = {
    "org": "Harbor Plumbing", "business": "We fix plumbing for homes in town.", "assistant_name": "Harbor Helper",
    "voice": "Warm, brief.", "questions": ["What does a weekend callout cost? -> $180", "Who is the office manager?"],
    "baseline": "10 minutes", "sensitive": "yes", "local_model": "qwen2.5:7b-instruct", "topics": "pricing, warranty",
}


def test_steps_skip_what_does_not_apply():
    ids = lambda a: [s.id for s in O.STEPS if s.when(a)]  # noqa: E731
    sensitive = ids({"sensitive": "yes"})
    assert "cloud" not in sensitive and "daily_usd" not in sensitive and "local_model" in sensitive
    cloud = ids({"sensitive": "no", "cloud": "anthropic"})
    assert "daily_usd" in cloud and "local_model" not in cloud
    assert O.next_step({"org": "x"}).id == "business"
    assert O.next_step({"org": "x"}, skipped={"business"}).id == "assistant_name"


def test_sensitive_data_means_local_only(settings):
    changes = {(c.section, c.key): c.new for c in O.plan_changes(ANSWERS, settings)}
    assert changes[("privacy", "level")] == "local"
    assert changes[("models", "default")] == "ollama"
    assert changes[("providers.ollama", "model")] == "qwen2.5:7b-instruct"
    assert changes[("assistant", "organization")] == "Harbor Plumbing"
    assert changes[("assistant", "topics")] == ["pricing", "warranty"]
    assert ("budget", "daily_usd") not in changes


def test_cloud_answers_set_the_model_and_a_hard_cap(settings, tmp_path):
    a = {"sensitive": "no", "cloud": "anthropic", "daily_usd": "$2", "folder": str(tmp_path)}
    changes = {(c.section, c.key): c.new for c in O.plan_changes(a, settings)}
    assert changes[("models", "default")] == "anthropic"
    assert changes[("budget", "daily_usd")] == 2.0 and changes[("budget", "hard_daily_usd")] == 2.0
    assert changes[("knowledge.sync", "path")] == tmp_path.as_posix()


def test_set_key_keeps_comments_and_touches_only_named_keys():
    text = SETTINGS_EXAMPLE.read_text(encoding="utf-8")
    out = O.set_key(text, "privacy", "level", "local")
    assert 'level = "local"             # local | hybrid | cloud' in out
    assert out.count("\n") == text.count("\n")
    changed = [(a, b) for a, b in zip(text.splitlines(), out.splitlines(), strict=True) if a != b]
    assert len(changed) == 1
    out = O.set_key(out, "assistant", "topics", ["pricing", "warranty"])
    assert 'topics = ["pricing", "warranty"]' in out
    assert O.set_key("[a]\nx = 1\n", "b", "y", True).endswith("[b]\ny = true\n")


def test_apply_writes_a_settings_file_that_loads(tmp_path):
    from kbos.config import load_settings
    p = tmp_path / "settings.toml"
    p.write_text(SETTINGS_EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
    a = dict(ANSWERS, folder=str(tmp_path))
    O.apply(p, O.plan_changes(a, load_settings(p)))
    s = load_settings(p)
    assert s.privacy.level == "local" and s.models.default == "ollama" and s.assistant.name == "Harbor Helper"
    assert [x.path for x in s.knowledge.sync] == [tmp_path.as_posix()]
    assert O.plan_changes(a, s) == []                    # running it again changes nothing


def test_record_resumes_and_reads_plain_call_notes(tmp_path):
    p = tmp_path / "answers.yaml"
    O.save_record(p, {"answers": {"org": "Harbor"}, "skipped": ["voice"], "completed_at": None})
    r = O.load_record(p)
    assert r["answers"] == {"org": "Harbor"} and O.next_step(r["answers"], set(r["skipped"])).id == "business"
    notes = tmp_path / "notes.yaml"
    notes.write_text((NEXT_YES_TEMPLATE / "answers.example.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    r = O.load_record(notes)
    assert r["answers"]["org"] == "Harbor Plumbing" and len(O.parse_questions(r["answers"]["questions"])) == 5


def test_seed_proof_fills_the_blanks_and_never_overwrites(tmp_path):
    d = tmp_path / "next-yes"
    written = O.seed_proof(d, ANSWERS)
    assert {p.name for p in written} == {"me.md", "harbor-plumbing-setup.md", "acceptance.yaml"}
    assert "- **Name:** Harbor Plumbing" in (d / "me.md").read_text(encoding="utf-8")
    assert O.load_questions(d)[0] == {"q": "What does a weekend callout cost?", "expect": "$180"}
    work = (d / "work" / "harbor-plumbing-setup.md").read_text(encoding="utf-8")
    assert "| 10 minutes | SAID | NO NAMES |" in work
    (d / "me.md").write_text("mine", encoding="utf-8")
    assert O.seed_proof(d, dict(ANSWERS, baseline="2 minutes")) == []
    assert (d / "me.md").read_text(encoding="utf-8") == "mine"


def test_acceptance_scores_by_code_and_save_becomes_a_measured_claim(services, tmp_path, monkeypatch):
    from kbos import pitch
    from kbos.knowledge import answer as A
    d = tmp_path / "next-yes"
    O.seed_proof(d, ANSWERS)
    replies = {"What does a weekend callout cost?": ("A weekend callout is $180 [S1].", [{"title": "Prices"}]),
               "Who is the office manager?": ("I don't have that in your documents.", [])}

    async def fake_stream(svc, q, **kw):
        text, cites = replies[q]
        yield {"type": "done", "answer": text, "citations": cites}

    monkeypatch.setattr(A, "answer_stream", fake_stream)
    results = asyncio.run(O.acceptance(services, O.load_questions(d)))
    s = O.score(results)
    assert (s["sourced"], s["not_found"], s["right"], s["graded"]) == (1, 1, 1, 1)
    assert O.summary_line(s).startswith("1 of 2 answered from your documents with a source")
    saved = O.save_acceptance(d, results, ANSWERS, model="ollama/qwen")
    assert saved["id"] == "e01" and (d / "evidence" / f"e01-acceptance-{__import__('datetime').date.today()}.json").exists()
    assert "| e01 | Acceptance run" in (d / "evidence" / "evidence-log.md").read_text(encoding="utf-8")
    claims = [c for c in pitch.claims(d) if c.how == "MEASURED"]
    assert claims and claims[0].number == "1 of 2" and claims[0].evidence == "e01"
    assert O.save_acceptance(d, results, ANSWERS)["id"] == "e02"


def test_install_with_answers_writes_settings_and_proof(settings, tmp_path, monkeypatch):
    from kbos.cli import install
    sp = tmp_path / "settings.toml"
    sp.write_text(SETTINGS_EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / ".env").write_text("", encoding="utf-8")
    notes = tmp_path / "notes.yaml"
    notes.write_text("org: Harbor\nsensitive: yes\nlocal_model: llama3.2\nquestions:\n  - Who is the office manager?\n"
                     f"folder: {tmp_path.as_posix()}\n", encoding="utf-8")
    from kbos.config import load_settings

    def load(path=None):
        s = load_settings(sp)
        s.paths.data_dir = str(tmp_path / "data")
        return s

    monkeypatch.setattr(install, "settings_file", lambda: sp)
    monkeypatch.setattr(install, "ENV_FILE", tmp_path / ".env")
    monkeypatch.setattr(install, "load_settings", load)
    monkeypatch.setattr(install, "_next_steps", lambda *_a: None)
    monkeypatch.setattr(O, "facts", lambda *_a, **_k: {"os": "x", "ram_gb": 8, "nvidia": False, "ollama": False,
                                                       "pulled": [], "suggested_model": "llama3.2"})
    install.run_install(interactive=False, answers_file=str(notes))
    s = load()
    assert s.privacy.level == "local" and s.assistant.organization == "Harbor"
    assert (tmp_path / "data" / "next-yes" / "acceptance.yaml").exists()
    assert O.load_record(tmp_path / "data" / "setup" / "answers.yaml")["completed_at"]


def test_existing_install_without_interview_flags_is_untouched(settings, tmp_path, monkeypatch):
    from kbos.cli import install
    sp = tmp_path / "settings.toml"
    sp.write_text(SETTINGS_EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
    before = sp.read_text(encoding="utf-8")
    (tmp_path / ".env").write_text("", encoding="utf-8")
    monkeypatch.setattr(install, "settings_file", lambda: sp)
    monkeypatch.setattr(install, "ENV_FILE", tmp_path / ".env")
    monkeypatch.setattr(install, "load_settings", lambda *_a, **_k: settings)
    monkeypatch.setattr(install, "_next_steps", lambda *_a: None)
    monkeypatch.setattr(install, "_setup_interview", lambda *a, **k: pytest.fail("interview ran on an existing install"))
    install.run_install(interactive=False)
    assert sp.read_text(encoding="utf-8") == before


def test_asking_supports_back_skip_and_a_question_list(tmp_path, monkeypatch):
    from kbos.cli import install
    typed = iter(["Harbor", "b", "Harbour Plumbing", "We fix pipes.", "", "s", "nope-not-a-folder", str(tmp_path),
                  "What does a callout cost? -> $180", "Who is the office manager?", "", "10 minutes", "yes", "",
                  "", ""])
    monkeypatch.setattr("builtins.input", lambda *_a: next(typed))
    rec = {"answers": {}, "skipped": [], "completed_at": None}
    f = {"pulled": [], "suggested_model": "llama3.2"}
    install._ask_steps(rec, tmp_path / "answers.yaml", f, previous={})
    a = rec["answers"]
    assert a["org"] == "Harbour Plumbing"                     # 'b' went back and it was asked again
    assert a["assistant_name"] == "Assistant" and "voice" in rec["skipped"]
    assert a["folder"] == str(tmp_path)                       # the missing folder was refused, then asked again
    assert a["questions"] == ["What does a callout cost? -> $180", "Who is the office manager?"]
    assert a["sensitive"] == "yes" and a["local_model"] == "llama3.2" and "cloud" not in a
    assert O.load_record(tmp_path / "answers.yaml")["answers"]["org"] == "Harbour Plumbing"


def test_suggested_model_fits_the_machine():
    assert O.suggest_model(16, ["qwen2.5:3b", "qwen2.5:7b-instruct"]) == "qwen2.5:7b-instruct"
    assert O.suggest_model(8, ["qwen2.5:7b-instruct"]) == "llama3.2"
    assert O.suggest_model(8, ["qwen2.5:3b"]) == "qwen2.5:3b"


def test_setup_turns_on_local_embeddings_only_when_the_model_is_already_there(settings):
    have = {"ollama": True, "pulled": ["qwen2.5:7b-instruct", "nomic-embed-text:latest"]}
    changes = {(c.section, c.key): c.new for c in O.plan_changes(ANSWERS, settings, have)}
    assert changes[("models", "embedding")] == O.LOCAL_EMBEDDING
    for facts in ({"ollama": True, "pulled": ["qwen2.5:7b-instruct"]}, {"ollama": False, "pulled": []}, None):
        assert ("models", "embedding") not in {(c.section, c.key) for c in O.plan_changes(ANSWERS, settings, facts)}
