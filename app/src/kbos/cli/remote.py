"""`kbos remote` (M27, Pocket Mission Control): KBOS on your phone over your private Tailscale network.

    kbos remote tailscale    # check Tailscale, serve KBOS at https://<this-pc>.<tailnet>.ts.net, trust your login
    kbos remote status       # what's on
    kbos remote off          # stop serving it to your tailnet

You install Tailscale and sign in yourself (tailscale.com). This command never installs software or signs in for you.
It runs `tailscale serve` to the phone door (127.0.0.1:[remote] port, api/remote.py) and saves [remote] in
settings.toml. Nothing is opened to the internet: only devices signed in to your tailnet can reach the address.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

WINDOWS_EXE = Path(r"C:\Program Files\Tailscale\tailscale.exe")
INSTALL = "Install Tailscale from https://tailscale.com/download, open it and sign in, then run this again."


def tailscale_exe() -> str | None:
    found = shutil.which("tailscale")
    if found:
        return found
    return str(WINDOWS_EXE) if sys.platform == "win32" and WINDOWS_EXE.exists() else None


def _run(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    exe = tailscale_exe()
    if not exe:
        raise RuntimeError(INSTALL)
    try:
        r = subprocess.run([exe, *args], capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired as exc:  # serve waits forever when Serve isn't enabled; its message has the link
        said = "".join(x.decode(errors="replace") if isinstance(x, bytes) else (x or "") for x in (exc.stdout, exc.stderr))
        raise RuntimeError(said.strip()[:400] or f"tailscale {' '.join(args)} didn't answer in 60 s") from None
    if check and r.returncode:
        raise RuntimeError((r.stderr or r.stdout).strip()[:400] or f"tailscale {' '.join(args)} failed")
    return r


def status() -> dict:
    """{installed, running, host, login}. host is this PC's MagicDNS name, login the account signed in here."""
    if not tailscale_exe():
        return {"installed": False, "running": False, "host": "", "login": ""}
    r = _run("status", "--json", check=False)
    try:
        st = json.loads(r.stdout or "{}")
    except ValueError:
        st = {}
    me = st.get("Self") or {}
    user = (st.get("User") or {}).get(str(me.get("UserID")), {})
    return {"installed": True, "running": st.get("BackendState") == "Running",
            "host": str(me.get("DNSName") or "").rstrip("."), "login": str(user.get("LoginName") or "")}


def save_remote(settings_path: Path, values: dict) -> None:
    """Write [remote] keys into settings.toml (adds the section, or replaces just those keys in it)."""
    text = settings_path.read_text(encoding="utf-8") if settings_path.exists() else ""

    def fmt(v):
        return "true" if v is True else "false" if v is False else str(v) if isinstance(v, int) else json.dumps(v)
    m = re.search(r"(?ms)^\[remote\]\s*$(.*?)(?=^\[|\Z)", text)
    body = m.group(1) if m else "\n"
    for k, v in values.items():
        line = f"{k} = {fmt(v)}"
        if re.search(rf"(?m)^{k}\s*=", body):
            body = re.sub(rf"(?m)^{k}\s*=.*$", line, body, count=1)
        else:
            body = body.rstrip("\n") + f"\n{line}\n"
    if m:
        text = text[:m.start(1)] + body + ("\n" if not body.endswith("\n") else "") + text[m.end(1):]
    else:
        text = text.rstrip("\n") + "\n\n[remote]\n# Pocket Mission Control (kbos remote): your phone over Tailscale\n" + body.lstrip("\n")
    settings_path.write_text(text, encoding="utf-8")


def pocket_url(settings) -> str:
    """Where your phone opens KBOS over the tailnet, or "" while the phone door is off."""
    host = settings.remote.tailnet_host.strip().rstrip(".")
    return f"https://{host}/pocket" if settings.remote.trust_tailnet and host else ""


def qr_cells(url: str) -> list[str]:
    """The QR code as rows of "1" (dark) and "0" (light): data, not markup. The dashboard draws it (PairPhone.tsx)."""
    import segno
    return ["".join("1" if c else "0" for c in row) for row in segno.make(url, error="m").matrix]


def qr_terminal(url: str, out=print) -> None:
    import io

    import segno
    buf = io.StringIO()
    segno.make(url, error="m").terminal(out=buf, compact=True)
    out(buf.getvalue())


def run_remote(action: str, settings, settings_path: Path, out=print) -> int:
    port = settings.remote.port
    if action == "qr":
        url = pocket_url(settings)
        if not url:
            out("The phone door is off. Run `kbos remote tailscale` first.")
            return 1
        qr_terminal(url, out)
        out(f"Scan it with your phone's camera (Tailscale on, same account): {url}\n"
            "It holds the address only, no token: your Tailscale login is what lets you in.")
        return 0
    if action == "status":
        st = status()
        out(f"Tailscale: {'installed' if st['installed'] else 'not installed'}"
            + (f", {'connected' if st['running'] else 'not connected'} as {st['login'] or '?'} ({st['host'] or '?'})"
               if st["installed"] else ""))
        out(f"KBOS phone door: {'on' if settings.remote.trust_tailnet else 'off'}"
            + (f" — https://{settings.remote.tailnet_host} for {settings.remote.owner_login}"
               if settings.remote.trust_tailnet else ""))
        if st["installed"]:
            out(_run("serve", "status", check=False).stdout.strip() or "tailscale serve: nothing served")
        return 0
    if action == "off":
        if tailscale_exe():
            _run("serve", "reset", check=False)
        save_remote(settings_path, {"trust_tailnet": False})
        out("Stopped serving KBOS to your tailnet. Restart KBOS to close the phone door: kbos up --restart")
        return 0
    st = status()
    if not st["installed"]:
        out(INSTALL)
        return 1
    if not st["running"] or not st["host"]:
        out("Tailscale is installed but not connected. Open Tailscale and sign in (or run `tailscale up`), then run this "
            "again.")
        return 1
    try:
        _run("serve", "--bg", "--https=443", f"http://127.0.0.1:{port}")
    except RuntimeError as exc:
        out(f"tailscale serve failed: {exc}\nIf it says Serve is not enabled, open that link, approve it, then run this "
            "again. If it mentions HTTPS certificates, turn on HTTPS for your tailnet in the Tailscale admin console "
            "(DNS → HTTPS Certificates), then run this again.")
        return 1
    save_remote(settings_path, {"trust_tailnet": True, "tailnet_host": st["host"], "owner_login": st["login"],
                                "port": port})
    out(f"KBOS is served to your tailnet at https://{st['host']}  (only {st['login']} gets in)\n")
    out("On your phone:\n  1. Install Tailscale and sign in with the SAME account (" + st["login"] + ").\n"
        "  2. Turn Tailscale ON in the app (the step everyone misses).\n"
        f"  3. Open https://{st['host']}/pocket  — include https:// at the start.\n"
        "  4. Share → Add to Home Screen, and it opens like an app.\n")
    qr_terminal(f"https://{st['host']}/pocket", out)
    out("Or scan this with the phone's camera (the address only, no token).")
    out("Restart KBOS to open the phone door: kbos up --restart")
    return 0
