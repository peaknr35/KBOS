"""The `kbos` command: first-path flow in the terminal — ingest → ask → remember → recall → today, plus dispatch."""

from __future__ import annotations

import pytest

from kbos.cli.main import main
from kbos.config import get_settings


@pytest.fixture
def cli_env(tmp_path, monkeypatch):
    monkeypatch.setenv("KBOS_PATHS__DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("KBOS_MODELS__DEFAULT", "stub")
    monkeypatch.setenv("KBOS_WEB_SEARCH__BACKEND", "none")
    monkeypatch.setenv("KBOS_RUNTIME__REQUIRE_SPEC_APPROVAL", "false")
    get_settings.cache_clear()
    yield tmp_path
    get_settings.cache_clear()


def test_first_path_in_terminal(cli_env, capsys):
    notes = cli_env / "vault"
    notes.mkdir()
    (notes / "atlas.md").write_text("# Atlas\n\nWe picked Postgres for the ledger.", encoding="utf-8")
    main(["ingest", str(notes)])
    main(["ask", "What did we pick for the Atlas ledger?", "--no-web"])
    main(["remember", "Prefer concise answers", "--kind", "preference"])
    main(["recall", "--recent"])
    main(["today"])
    out = capsys.readouterr().out
    assert '"added": 1' in out and "Postgres" in out and "[S1]" in out
    assert "Prefer concise answers" in out and "Suggested focus" in out


def test_dispatch_and_worker(cli_env, capsys):
    spec = cli_env / "spec.md"
    spec.write_text("# SQLite search\n\n## Research questions\n- How does FTS5 rank results?\n", encoding="utf-8")
    with pytest.raises(SystemExit):                   # no done-state, no constraints: bounced with what's missing
        main(["dispatch", str(spec)])
    assert "BOUNCE" in capsys.readouterr().out
    spec.write_text("# SQLite search\n\n**Done when:** the ranking formula is explained with a cited source.\n\n"
                    "## Research questions\n- How does FTS5 rank results?\n\n## Constraints\n- Notes only.\n", encoding="utf-8")
    main(["dispatch", str(spec)])
    run_id = capsys.readouterr().out.split()[1]
    main(["worker", "--once"])
    main(["monitor", run_id, "--no-follow"])
    assert "status: done" in capsys.readouterr().out
