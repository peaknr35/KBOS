"""The new-user install path: the launcher runs setup before the server, "new" means setup was never finished
(not "settings.toml is missing"), a no-questions install with no API key picks a model that can run (local Ollama,
else the offline stub), and `kbos up` never says it built the dashboard when npm failed."""

from __future__ import annotations

import subprocess

import pytest

from kbos import onboard as O
from kbos.config import load_settings
from kbos.paths import SETTINGS_EXAMPLE

NO_OLLAMA = {"os": "x", "ram_gb": 8, "nvidia": False, "ollama": False, "pulled": [], "suggested_model": "llama3.2"}


@pytest.fixture
def home(tmp_path, monkeypatch):
    """A KBOS folder in tmp: settings.toml as `kbos up` leaves it (a copy of the example), an empty .env, no Ollama."""
    from kbos.cli import install
    sp = tmp_path / "settings.toml"
    sp.write_text(SETTINGS_EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / ".env").write_text("", encoding="utf-8")

    def load(path=None):
        s = load_settings(sp)
        s.paths.data_dir = str(tmp_path / "data")
        return s

    monkeypatch.setattr(install, "settings_file", lambda: sp)
    monkeypatch.setattr(install, "ENV_FILE", tmp_path / ".env")
    monkeypatch.setattr(install, "load_settings", load)
    monkeypatch.setattr(install, "_next_steps", lambda *_a: None)
    monkeypatch.setattr(O, "facts", lambda *_a, **_k: dict(NO_OLLAMA))
    return type("Home", (), {"settings_path": sp, "load": staticmethod(load), "root": tmp_path})


def _interview_spy(monkeypatch):
    from kbos.cli import install
    ran = []
    monkeypatch.setattr(install, "_setup_interview", lambda *a, **k: ran.append(a) or [])
    return ran


def test_install_after_the_launcher_made_settings_still_runs_the_interview_and_asks_privacy(home, monkeypatch):
    """`kbos up` created settings.toml, setup was never done: `kbos install` must still interview and ask privacy."""
    from kbos.cli import install
    ran = _interview_spy(monkeypatch)
    asked = []
    monkeypatch.setattr(install, "_ask", lambda prompt, default="", interactive=True: asked.append(prompt) or default)
    install.run_install(interactive=True)
    assert ran, "the interview was skipped because settings.toml already existed"
    assert any("Privacy level" in p for p in asked), "the privacy question was skipped"


def test_install_after_setup_was_completed_skips_the_interview(home, monkeypatch):
    from kbos.cli import install
    O.complete(home.load().setup_dir / "answers.yaml", {"answers": {"org": "Harbor"}, "skipped": []})
    ran = _interview_spy(monkeypatch)
    asked = []
    monkeypatch.setattr(install, "_ask", lambda prompt, default="", interactive=True: asked.append(prompt) or default)
    monkeypatch.setattr(install.getpass, "getpass", lambda *_a: "")
    install.run_install(interactive=True)
    assert not ran and not any("Privacy level" in p for p in asked)


def _existing_install_with_a_key(home, monkeypatch):
    """KBOS in use since before the setup questions existed: a key, a database, no data/setup/answers.yaml."""
    from kbos.cli import install
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    db = home.load().db_path
    db.parent.mkdir(parents=True, exist_ok=True)
    install.Database(db)
    monkeypatch.setattr(install.getpass, "getpass", lambda *_a: "")
    return install


def test_install_on_an_existing_install_with_a_key_changes_nothing_when_you_press_enter(home, monkeypatch):
    """Running `kbos install` (say, to add a key) must not push an install that already works through the interview:
    Enter through everything leaves settings.toml exactly as it was."""
    install = _existing_install_with_a_key(home, monkeypatch)
    ran = _interview_spy(monkeypatch)
    asked = []
    monkeypatch.setattr(install, "_ask", lambda prompt, default="", interactive=True: asked.append(prompt) or default)
    before = home.settings_path.read_text(encoding="utf-8")
    assert home.load().models.default == "anthropic"
    install.run_install(interactive=True)
    assert not ran, "an existing install with a key was sent into the setup interview"
    assert not any("Privacy level" in p for p in asked)
    assert any("Obsidian vault" in p for p in asked), "the short path (keys, folders) was not reached"
    assert home.settings_path.read_text(encoding="utf-8") == before


def test_install_on_an_existing_install_runs_the_interview_when_asked_for(home, monkeypatch):
    install = _existing_install_with_a_key(home, monkeypatch)
    ran = _interview_spy(monkeypatch)
    monkeypatch.setattr(install, "_ask", lambda prompt, default="", interactive=True:
                        "y" if "Answer them now" in prompt else default)
    install.run_install(interactive=True)
    assert ran


def test_privacy_question_keeps_the_level_already_set_on_enter(home, monkeypatch):
    """The interview may have set `local`; pressing Enter at the privacy question must not flip it back to hybrid."""
    from kbos.cli import install
    home.settings_path.write_text(O.set_key(home.settings_path.read_text(encoding="utf-8"), "privacy", "level", "local"),
                                  encoding="utf-8")
    monkeypatch.setattr(install, "_ask", lambda prompt, default="", interactive=True: default)
    install._privacy_step(home.settings_path, ask=True)
    assert home.load().privacy.level == "local"


def test_needs_first_setup_only_for_a_copy_with_no_database_and_no_finished_setup(home):
    from kbos.cli import install
    assert install.needs_first_setup()                       # settings exist (kbos up made them), nothing else does
    db = home.load().db_path
    db.parent.mkdir(parents=True, exist_ok=True)
    db.write_bytes(b"")
    assert not install.needs_first_setup()                   # an install that already has a database is left alone
    db.unlink()
    O.complete(home.load().setup_dir / "answers.yaml", {"answers": {}, "skipped": []})
    assert not install.needs_first_setup()                   # setup finished
    home.settings_path.unlink()
    assert install.needs_first_setup()                       # no settings at all: brand new


def test_install_yes_with_no_key_and_no_ollama_uses_the_stub_and_says_so(home, capsys):
    from kbos.cli import install
    assert home.load().models.default == "anthropic"         # what the example ships with
    install.run_install(interactive=False)
    assert home.load().models.default == "stub"
    assert "stub" in capsys.readouterr().out


def test_install_yes_with_no_key_uses_ollama_when_it_runs_here(home, monkeypatch, capsys):
    from kbos.cli import install
    monkeypatch.setattr(O, "facts", lambda *_a, **_k: {**NO_OLLAMA, "ollama": True, "suggested_model": "qwen2.5:7b",
                                                       "pulled": ["nomic-embed-text:latest", "qwen2.5:7b"]})
    install.run_install(interactive=False)
    s = home.load()
    assert s.models.default == "ollama" and s.providers["ollama"].model == "qwen2.5:7b"
    assert "Ollama (qwen2.5:7b)" in capsys.readouterr().out


def test_install_yes_with_ollama_running_but_no_chat_model_uses_the_stub(home, monkeypatch):
    from kbos.cli import install
    monkeypatch.setattr(O, "facts", lambda *_a, **_k: {**NO_OLLAMA, "ollama": True, "pulled": ["nomic-embed-text:latest"]})
    install.run_install(interactive=False)
    assert home.load().models.default == "stub"


@pytest.mark.parametrize("env", ["ANTHROPIC_API_KEY", "OPENAI_API_KEY"])
def test_install_yes_leaves_the_model_alone_when_there_is_a_key(home, monkeypatch, env):
    from kbos.cli import install
    monkeypatch.setenv(env, "test-key")
    before = home.settings_path.read_text(encoding="utf-8")
    install.run_install(interactive=False)
    assert home.settings_path.read_text(encoding="utf-8") == before


def test_install_from_answers_that_name_a_cloud_model_keeps_it_without_a_key(home):
    """The person chose a cloud model in their answers; the key comes later. Don't swap their choice for the stub."""
    from kbos.cli import install
    notes = home.root / "answers.yaml"
    notes.write_text("org: Harbor\nsensitive: no\ncloud: openai\n", encoding="utf-8")
    install.run_install(interactive=False, answers_file=str(notes))
    assert home.load().models.default == "openai"


def test_up_runs_setup_first_on_a_new_copy_and_survives_a_stopped_setup(monkeypatch, capsys):
    from kbos.cli import install, up
    calls = []
    monkeypatch.setattr(install, "needs_first_setup", lambda: True)
    monkeypatch.setattr(install, "run_install", lambda interactive=True, **_k: calls.append(interactive))
    monkeypatch.setattr(up.sys, "stdin", None)               # nobody at the keyboard: defaults, no questions
    assert up.first_run_setup() and calls == [False]

    def stopped(**_k):
        raise SystemExit("Nothing written.")
    monkeypatch.setattr(install, "run_install", stopped)
    assert up.first_run_setup()                              # setup stopped half-way: the server still starts
    out = capsys.readouterr().out
    assert "Setup is not finished" in out and install.kbos_command() in out

    monkeypatch.setattr(install, "needs_first_setup", lambda: False)
    monkeypatch.setattr(install, "run_install", lambda **_k: pytest.fail("setup ran on an existing install"))
    assert not up.first_run_setup()


def _prepare_with_npm(monkeypatch, tmp_path, returncode, writes_index):
    from kbos.cli import up
    from kbos.connectors import claude_code, harness
    dist = tmp_path / "web" / "dist"
    (tmp_path / "settings.toml").write_text("", encoding="utf-8")
    (tmp_path / ".env").write_text("", encoding="utf-8")
    monkeypatch.setattr(up, "settings_file", lambda: tmp_path / "settings.toml")
    monkeypatch.setattr(up, "ENV_FILE", tmp_path / ".env")
    monkeypatch.setattr(up, "WEB_DIR", tmp_path / "web")
    monkeypatch.setattr(up, "WEB_DIST", dist)
    monkeypatch.setattr(up.shutil, "which", lambda name: "npm" if name == "npm" else None)
    monkeypatch.setattr(claude_code, "refresh_hooks", lambda: [])
    monkeypatch.setattr(harness, "refresh_hooks", lambda: [])

    def run(cmd, **_k):
        if writes_index and cmd[1:3] == ["run", "build"]:
            dist.mkdir(parents=True, exist_ok=True)
            (dist / "index.html").write_text("<html>", encoding="utf-8")
        return subprocess.CompletedProcess(cmd, returncode)
    monkeypatch.setattr(up.subprocess, "run", run)
    return up.prepare()


def test_up_does_not_claim_the_dashboard_was_built_when_npm_fails(monkeypatch, tmp_path):
    done = _prepare_with_npm(monkeypatch, tmp_path, returncode=1, writes_index=False)
    assert "built the dashboard" not in done
    assert any("NOT built" in line for line in done)


def test_up_says_built_when_npm_succeeds(monkeypatch, tmp_path):
    assert "built the dashboard" in _prepare_with_npm(monkeypatch, tmp_path, returncode=0, writes_index=True)
