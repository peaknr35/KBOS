"""The first five minutes are written down once: README, docs/START-HERE.md and INSTALL_FOR_AGENTS.md carry the same
quick-start block (at most 5 commands, one of them asks a question, every `kbos` verb exists), the launchers can
run (start.sh is executable, both retry a failed install), and Docker puts the dashboard where the app looks."""

import re
import subprocess
from pathlib import Path

from kbos.cli.main import build_parser

ROOT = Path(__file__).resolve().parents[4]
DOCS = ["README.md", "docs/START-HERE.md", "INSTALL_FOR_AGENTS.md"]
BLOCK = re.compile(r"<!-- quick-start -->\n```bash\n(.*?)```\n<!-- /quick-start -->", re.S)


def _block(name: str) -> str:
    found = BLOCK.findall((ROOT / name).read_text(encoding="utf-8"))
    assert len(found) == 1, f"{name} needs exactly one quick-start block, found {len(found)}"
    return found[0]


def test_the_three_docs_carry_one_identical_quick_start():
    blocks = {name: _block(name) for name in DOCS}
    assert len(set(blocks.values())) == 1, "the quick-start blocks differ: " + ", ".join(DOCS)


def test_quick_start_is_at_most_five_commands_asks_a_question_and_uses_real_commands():
    lines = [ln for ln in _block(DOCS[0]).splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    assert 1 <= len(lines) <= 5
    sub = next(a for a in build_parser()._actions if a.__class__.__name__ == "_SubParsersAction")
    verbs = [m.group(1) for ln in lines if (m := re.match(r"\S*kbos(?:\.exe)? ([a-z][a-z-]*)", ln))]
    assert "ask" in verbs, "the quick start must end with a question being asked"
    assert not [v for v in verbs if v not in sub.choices], f"not kbos commands: {verbs}"
    assert all(ln.startswith(".venv/bin/kbos ") for ln in lines if "kbos " in ln.split("#")[0]), \
        "`kbos` is not on PATH after the launcher: the quick start must use the .venv path"


def test_docs_do_not_tell_people_to_run_install_after_the_launcher():
    """The launcher never returns, so 'run it, then kbos install' cannot work; and answers files are YAML."""
    for name in [*DOCS, "docs/setup.md"]:
        text = (ROOT / name).read_text(encoding="utf-8")
        assert not re.search(r"start\.sh`?\*{0,2}\s*(\(macOS/Linux\))?,?\s*(once,?\s*)?then\s*`[^`]*kbos install", text), name
        assert "--answers notes.md" not in text, name


def test_start_sh_is_committed_executable():
    out = subprocess.run(["git", "ls-files", "-s", "start.sh"], cwd=ROOT, capture_output=True, text=True).stdout
    if not out.strip():                                      # not a git checkout (a release zip): nothing to check
        return
    assert out.startswith("100755"), f"start.sh is not executable in git: {out.split()[0]}"


def test_launchers_check_python_and_retry_a_failed_install():
    """A failed pip must not leave a .venv that makes the next run skip the install: both launchers key on the
    `kbos` command pip writes last, check the Python version, and stop when pip fails."""
    bat = (ROOT / "START.bat").read_text(encoding="utf-8")
    sh = (ROOT / "start.sh").read_text(encoding="utf-8")
    assert 'if exist ".venv\\Scripts\\kbos.exe" goto run' in bat and "[ ! -x .venv/bin/kbos ]" in sh
    for text in (bat, sh):
        assert "sys.version_info >= (3, 11)" in text
    assert "if errorlevel 1 goto pipfailed" in bat
    assert "if ! .venv/bin/python -m pip install" in sh


def test_docker_copies_the_dashboard_to_where_the_app_serves_it():
    """paths.WEB_DIST is <root>/app/web/dist; the image sets KBOS_ROOT=/app and WORKDIR /app."""
    from kbos import paths
    rel = paths.WEB_DIST.relative_to(paths.SHIPPED).as_posix()
    docker = (ROOT / "ops" / "deploy" / "Dockerfile").read_text(encoding="utf-8")
    assert "WORKDIR /app" in docker and "KBOS_ROOT=/app" in docker
    assert f"COPY --from=web /web/dist ./{rel}\n" in docker
