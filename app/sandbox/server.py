"""KBOS code sandbox: POST /run {"language": "python", "code": "...", "timeout": 10} -> stdout/stderr/exit_code.

Runs inside its own container (see compose.yaml): non-root, read-only root fs, tmpfs /work, no internet
(internal network), CPU/memory/pids limits. Stdlib only, so the image has nothing extra to exploit.
"""

from __future__ import annotations

import json
import os
import resource
import signal
import subprocess
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_CODE = 100_000
MAX_OUTPUT = 20_000
MAX_TIMEOUT = 30
WORK = os.environ.get("SANDBOX_WORK", "/work")


def _limits() -> None:
    resource.setrlimit(resource.RLIMIT_CPU, (MAX_TIMEOUT, MAX_TIMEOUT))
    resource.setrlimit(resource.RLIMIT_AS, (384 * 1024 * 1024, 384 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (10 * 1024 * 1024, 10 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_NPROC, (64, 64))


def run_code(code: str, timeout: int) -> dict:
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        path = os.path.join(d, "main.py")
        with open(path, "w", encoding="utf-8") as f:
            f.write(code)
        # Its own process group: on timeout the whole group is killed, so a child the code started (a sleeping
        # grandchild still holding stdout) can't outlive the run or hang the request.
        p = subprocess.Popen(
            ["python", "-I", path], cwd=d, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            preexec_fn=_limits, start_new_session=True, env={"PATH": "/usr/local/bin:/usr/bin", "HOME": d},
        )
        try:
            out, err = p.communicate(timeout=timeout)
            return {"exit_code": p.returncode, "stdout": out[-MAX_OUTPUT:], "stderr": err[-MAX_OUTPUT:], "timed_out": False}
        except subprocess.TimeoutExpired:
            _kill_group(p)
            try:
                out, _ = p.communicate(timeout=2)
            except subprocess.TimeoutExpired:
                out = ""
            return {"exit_code": -1, "stdout": (out or "")[-MAX_OUTPUT:], "stderr": "timed out", "timed_out": True}
        finally:
            _kill_group(p)                      # anything the code left running in the background goes too


def _kill_group(p: subprocess.Popen) -> None:
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: dict) -> None:
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        self._send(200, {"ok": True}) if self.path == "/healthz" else self._send(404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        if self.path != "/run":
            return self._send(404, {"error": "not found"})
        length = int(self.headers.get("Content-Length", 0))
        if length > MAX_CODE * 2:
            return self._send(413, {"error": "code too large"})
        try:
            req = json.loads(self.rfile.read(length))
        except json.JSONDecodeError:
            return self._send(400, {"error": "invalid json"})
        if req.get("language", "python") != "python":
            return self._send(400, {"error": "only python is supported"})
        code = str(req.get("code", ""))
        if not code or len(code) > MAX_CODE:
            return self._send(400, {"error": "code missing or too large"})
        timeout = max(1, min(int(req.get("timeout", 10)), MAX_TIMEOUT))
        self._send(200, run_code(code, timeout))

    def log_message(self, fmt: str, *args) -> None:  # keep code out of logs
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8790), Handler).serve_forever()
