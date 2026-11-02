"""The code sandbox kills the whole process group on timeout: a child the code started can't hang the request."""

import importlib.util
import os
import sys
import time
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(os.name != "posix", reason="the sandbox runs in a Linux container")


def _server(tmp_path, monkeypatch):
    monkeypatch.setenv("SANDBOX_WORK", str(tmp_path))
    path = Path(__file__).resolve().parents[3] / "app" / "sandbox" / "server.py"
    spec = importlib.util.spec_from_file_location("sandbox_server", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "_limits", lambda: None)              # the test host may not allow these limits
    return mod


def test_timeout_returns_even_when_a_grandchild_holds_stdout(tmp_path, monkeypatch):
    mod = _server(tmp_path, monkeypatch)
    code = (f"import subprocess\n"
            f"subprocess.Popen([{sys.executable!r}, '-c', 'import time; time.sleep(60)'])\n"
            f"import time; time.sleep(60)\n")
    t = time.time()
    out = mod.run_code(code, timeout=2)
    assert out["timed_out"] is True
    assert time.time() - t < 10
