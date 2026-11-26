"""`kbos up` — the one command to run KBOS: prepares anything missing, (re)starts the server with the worker inside it,
and opens the dashboard. `START.bat` / `start.sh` just call this."""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser

from ..paths import ENV_EXAMPLE, ENV_FILE, ROOT, SETTINGS_EXAMPLE, WEB_DIR, WEB_DIST, settings_file


def _port_in_use(host: str, port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex((host, port)) == 0


def stop_running_kbos(port: int | None = None) -> int:
    """Stop other KBOS server/worker processes (stale code is the #1 'it still doesn't work' cause). Returns count.

    Matches `python -m kbos up|serve|worker` and the `kbos.exe up` launcher form (never `kbos mcp` / `kbos wiki build`),
    plus whatever holds our port. A server started with a different `--port` is another KBOS and is left alone."""
    keep = {os.getpid(), os.getppid()}  # this process and its launcher (the venv python.exe on Windows)
    other_port = (lambda cmd: "--port" in cmd and f"--port {port}" not in cmd) if port else (lambda cmd: False)
    if os.name == "nt":
        script = ("Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | "
                  "Where-Object { $_.CommandLine -match 'kbos(\\.exe\")? (serve|worker|up)\\b' } | "
                  "ForEach-Object { \"$($_.ProcessId) $($_.ParentProcessId) $($_.CommandLine)\" }")
        if port:
            script += (f"; Get-NetTCPConnection -State Listen -LocalPort {port} -ErrorAction SilentlyContinue | "
                       "ForEach-Object { \"$($_.OwningProcess) 0 port\" }")
        out = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True).stdout
        procs = [(int(a), int(b)) for a, b, cmd in (ln.split(" ", 2) for ln in out.splitlines() if ln.count(" ") >= 2)
                 if not other_port(cmd)]
    else:
        out = subprocess.run(["pgrep", "-af", "kbos (serve|worker|up)"], capture_output=True, text=True).stdout
        procs = [(int(pid), 0) for pid, _, cmd in (ln.partition(" ") for ln in out.splitlines() if ln.strip())
                 if not other_port(cmd)]
    victims = list(dict.fromkeys(pid for pid, parent in procs if pid not in keep and parent not in keep))
    for pid in victims:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(pid), "/F", "/T"], capture_output=True)
        else:
            try:
                os.kill(pid, 15)
            except OSError:
                pass
    return len(victims)


def prepare() -> list[str]:
    """Create whatever a first run needs, without asking anything. Returns what was done."""
    done = []
    settings = settings_file()
    if not settings.exists():
        shutil.copy(SETTINGS_EXAMPLE, settings)
        done.append("created factory/config/settings.toml")
    env = ENV_FILE
    if not env.exists():
        shutil.copy(ENV_EXAMPLE, env)
        done.append("created .env (add your API keys there)")
    if not (WEB_DIST / "index.html").exists():
        npm = shutil.which("npm")
        if npm:
            print("Building the dashboard (first run only)…")
            ok = subprocess.run([npm, "install", "--no-audit", "--no-fund"], cwd=WEB_DIR, check=False).returncode == 0
            ok = ok and subprocess.run([npm, "run", "build"], cwd=WEB_DIR, check=False).returncode == 0
            if ok and (WEB_DIST / "index.html").exists():
                done.append("built the dashboard")
            else:                                   # say so: "built" over a failed npm hides why the page is blank
                done.append("dashboard NOT built: npm failed (its error is above). The CLI and API still work; "
                            "to retry run `npm install && npm run build` in app/web/")
        else:
            done.append("dashboard not built: install Node.js, then run `npm install && npm run build` in app/web/")
    from ..connectors.claude_code import refresh_hooks
    if changed := refresh_hooks():  # only for people who already installed the KBOS hooks
        done.append(f"updated your KBOS Claude Code hooks ({', '.join(changed)}); restart Claude Code to use them")
    from ..connectors import harness
    if changed := harness.refresh_hooks():  # Cursor, Codex, Gemini hooks and Windsurf/VS Code rules, only where opted in
        done.append(f"updated KBOS hooks/rules in {'; '.join(changed)}; restart those tools to use them")
    return done


def first_run_setup() -> bool:
    """On a brand-new copy, run `kbos install` before the server starts: the server never returns, so "start it, then
    run kbos install" can't work. With a person at the keyboard it asks the setup questions; without one (an agent,
    a script) it takes the defaults. Returns True when it ran. An install that has a database is left alone."""
    from . import install
    if not install.needs_first_setup():
        return False
    interactive = bool(sys.stdin and sys.stdin.isatty())
    print("First run: setting KBOS up before it starts" + ("." if interactive else " (nobody to ask, so with defaults)."))
    try:
        install.run_install(interactive=interactive)
    except (SystemExit, KeyboardInterrupt, EOFError) as exc:       # stopped half-way: start anyway, setup can continue
        if isinstance(exc, SystemExit) and exc.code not in (None, 0):
            print(exc.code)
        print(f'\n  Setup is not finished. Continue any time with: "{install.kbos_command()}" install')
    return True


def run_up(restart: bool = False, open_browser: bool = True, port: int | None = None) -> None:
    import uvicorn

    from ..config import get_settings, secret
    from .install import kbos_command
    first_run_setup()
    for line in prepare():
        print(f"  · {line}")
    s = get_settings()
    host = s.server.host
    port = port or s.server.port
    probe = "127.0.0.1" if host in ("0.0.0.0", "::") else host
    if _port_in_use(probe, port):
        if not restart:
            sys.exit(f"KBOS (or something else) is already using port {port}. Close it, or run `kbos up --restart`.")
        n = stop_running_kbos(port)
        print(f"  · stopped {n} old KBOS process(es)")
        for _ in range(20):
            if not _port_in_use(probe, port):
                break
            time.sleep(0.25)
    elif restart:
        stop_running_kbos(port)  # also stop stray workers from an older setup

    from ..storage.db import copy_before_migrate
    try:
        kept = copy_before_migrate(s.db_path, s.data_dir)
    except Exception as exc:  # noqa: BLE001 - the copy is a safety net; starting still works without it
        kept = None
        print(f"  · couldn't copy the database before new migrations: {exc}")
    if kept:
        print(f"  · new database migrations to apply: kept a copy first ({kept})")

    url = f"http://{'localhost' if probe == '127.0.0.1' else probe}:{port}"
    token = secret(s.server.api_token_env)
    print(f"\n  KBOS is starting at {url}")
    print(f"  Model: {s.models.default} · privacy: {s.privacy.level} · worker: built in")
    if token:
        print(f"  If the page says it needs your API token: open Settings on the page and paste the value of "
              f"{s.server.api_token_env} from .env")
    if not shutil.which("kbos"):                # the launchers don't put `kbos` on PATH: give the command that works
        print(f'  Commands, in a second terminal: "{kbos_command()}" <command>   (e.g. ... ask "a question")')
    print("  Press Ctrl+C to stop.\n")

    if open_browser:
        def _open():
            for _ in range(60):
                try:
                    urllib.request.urlopen(f"http://{probe}:{port}/healthz", timeout=1)
                    webbrowser.open(url)
                    return
                except OSError:
                    time.sleep(0.5)
        threading.Thread(target=_open, daemon=True).start()

    os.environ["KBOS_EMBED_WORKER"] = "1"
    remote = s.remote.port if s.remote.trust_tailnet else None
    if remote and _port_in_use("127.0.0.1", remote):
        print(f"  ! port {remote} is busy, so the phone door (Tailscale) is closed this time")
        remote = None
    if remote:
        print(f"  Phone: https://{s.remote.tailnet_host or '<your tailnet name>'} (Tailscale, your login only)")
    if not remote:
        uvicorn.run("kbos.api.app:create_app", factory=True, host=host, port=port, log_level="warning")
        return
    serve_sockets(host, port, remote)


def serve_sockets(host: str, port: int, remote_port: int) -> None:
    """One KBOS on two local ports: the main one, and 127.0.0.1:<remote_port> for `tailscale serve` (api/remote.py)."""
    import socket

    import uvicorn
    socks = []
    for h, p in ((host, port), ("127.0.0.1", remote_port)):
        sock = socket.socket(socket.AF_INET6 if ":" in h else socket.AF_INET, socket.SOCK_STREAM)
        sock.bind((h, p))
        sock.listen(2048)
        sock.set_inheritable(True)
        socks.append(sock)
    uvicorn.Server(uvicorn.Config("kbos.api.app:create_app", factory=True, log_level="warning")).run(sockets=socks)
