"""Pre-sale gate 2 (M68): a clean install from the shipped template answers question #1 completely, with a source."""

import importlib.util
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _script():
    spec = importlib.util.spec_from_file_location("fresh_install_check", ROOT / "ops/scripts/fresh_install_check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_fresh_install_first_answer_is_complete_and_cited(tmp_path, monkeypatch):
    for k in [k for k in os.environ if k.startswith("KBOS_")]:
        monkeypatch.delenv(k, raising=False)
    for k in ("KBOS_NO_DOTENV", "KBOS_SETTINGS", "KBOS_PATHS__DATA_DIR", "KBOS_WIKI__DIR", "KBOS_WEB_SEARCH__BACKEND",
              "KBOS_API_TOKEN", "KBOS_MODELS__DEFAULT"):
        monkeypatch.setenv(k, os.environ.get(k, ""))      # registered so monkeypatch restores them after the run
    r = _script().run(tmp_path, "stub")
    assert r["ok"], r
    assert r["answer"] and r["citations"] >= 1 and r["mode"] == "mine"
