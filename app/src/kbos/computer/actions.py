"""What KBOS may do on the computer, by [computer] access level (checked at call time by ToolRegistry.computer_ok):

  read      computer_info, file_list, file_read: inside synced folders only, never private files
  commands  + shell_run (allow-listed read-only commands run; anything else waits for your approval with the exact
              command shown), file_write and open_path / open_url (always wait for approval)
  full      + desktop-control connectors (connectors/, `desktop = true`), every call approved

A deny-list is refused even after approval. Commands run as you, never elevated, inside a synced folder, with a
timeout; output is data for the worker. Rules live in factory/config/policies/permissions.yaml (`computer:`)."""

from __future__ import annotations

import asyncio
import os
import re
import subprocess
import sys
from pathlib import Path

import yaml

from ..paths import POLICIES_DIR
from . import inside, is_private, sync_roots

META = re.compile(r"[;&|<>`\n\r]|\$\(|\$\{|%[A-Za-z_]+%")   # chaining, redirection, substitution → never auto-run
DEFAULT_ALLOW = [r"git (status|log|diff|branch|remote -v|show)\b", r"(dir|ls|Get-ChildItem|gci|tree)\b", r"\w[\w.-]* (--version|-v|version)$",
                 r"(systeminfo|hostname|whoami|ver)$", r"(Get-Process|tasklist|Get-Service)\b", r"(docker|podman) (ps|images)\b",
                 r"(where|which|Get-Command) \S+$", r"(python|py) -m pip list$", r"npm (ls|list)\b"]   # file contents: file_read (checked)
OUTSIDE = re.compile(r"(^|\s)([a-z]:[\\/]|[\\/]|~)|\.\.", re.I)   # an absolute path or `..`: may leave the synced folder → ask
DEFAULT_DENY = [r"\bformat(\.com)?\b\s+[a-z]:", r"\brm\s+-[a-z]*r[a-z]*f?\s+(/|~|[a-z]:\\?)\s*$", r"\b(del|erase|rd|rmdir)\b.*\s/s\b.*[a-z]:\\?\s*$",
                 r"\breg(\.exe)?\s+(delete|add)\b", r"\b(shutdown|restart-computer|stop-computer)\b", r"\bdiskpart\b", r"\bbcdedit\b",
                 r"\bcipher\s+/w\b", r"Set-MpPreference|Disable-WindowsDefender|netsh\s+advfirewall\s+set", r"\bmimikatz\b|\blsass\b|sekurlsa",
                 r"\b(runas|sudo|gsudo)\b", r"Start-Process\b.*-Verb\s+RunAs", r"\bvssadmin\s+delete\b", r"\bwmic\s+shadowcopy\b"]


def _rules() -> dict:
    f = POLICIES_DIR / "permissions.yaml"
    data = (yaml.safe_load(f.read_text(encoding="utf-8")) or {}).get("computer", {}) if f.exists() else {}
    return {"allow": data.get("read_only_commands") or DEFAULT_ALLOW, "deny": data.get("deny") or DEFAULT_DENY}


def denied(cmd: str) -> str | None:
    for pat in _rules()["deny"]:
        if re.search(pat, cmd, re.I):
            return pat
    return None


def allow_listed(cmd: str) -> bool:
    """Runs without asking: a read-only command from the list, with no chaining, no path that could leave the synced
    folder it runs in, and nothing that looks private (.env, keys, browser data)."""
    from . import PRIVATE
    c = cmd.strip()
    return (bool(c) and not META.search(c) and not OUTSIDE.search(c) and not PRIVATE.search(c) and not denied(c)
            and any(re.match(p, c, re.I) for p in _rules()["allow"]))


def _cwd(svc, cwd: str | None) -> Path:
    roots = sync_roots(svc.settings)
    if not roots:
        raise PermissionError("no synced folders yet: add one to [knowledge] sync (kbos computer suggest) so KBOS knows where it may work")
    p = Path(cwd).expanduser() if cwd else roots[0]
    if not inside(p, roots) or is_private(p, svc.settings):
        raise PermissionError(f"{p} is outside the folders KBOS works in ({', '.join(map(str, roots))})")
    return p.resolve()


def _path(svc, path: str) -> Path:
    p = Path(str(path or "")).expanduser()
    if not p.is_absolute():
        p = _cwd(svc, None) / p
    if not inside(p, sync_roots(svc.settings)):
        raise PermissionError(f"{p} is outside the folders KBOS reads (synced folders only)")
    if is_private(p, svc.settings):
        raise PermissionError(f"{p} looks private (keys, .env, browser or excluded folder): KBOS never touches it")
    return p.resolve()


def _err(exc: Exception) -> dict:
    return {"summary": "refused", "content": str(exc)}


# ---------------- read ----------------

async def _info(svc, args, ctx) -> dict:
    from . import profile, render
    return {"summary": "computer profile", "content": render(await asyncio.to_thread(profile, svc))}


async def _file_list(svc, args, ctx) -> dict:
    try:
        p = _path(svc, args.get("path") or ".") if args.get("path") else _cwd(svc, None)
    except PermissionError as exc:
        return _err(exc)
    if not p.is_dir():
        return {"summary": "not a folder", "content": f"{p} is not a folder"}
    items = []
    for e in sorted(os.scandir(p), key=lambda e: (not e.is_dir(), e.name.lower()))[:300]:
        if is_private(Path(e.path), svc.settings):
            continue
        items.append(f"{'[dir] ' if e.is_dir() else ''}{e.name}" + ("" if e.is_dir() else f"  ({e.stat().st_size:,} B)"))
    return {"summary": f"{len(items)} entries in {p.name}", "content": f"{p}\n" + "\n".join(items)}


async def _file_read(svc, args, ctx) -> dict:
    try:
        p = _path(svc, args.get("path", ""))
    except PermissionError as exc:
        return _err(exc)
    if not p.is_file():
        return {"summary": "no such file", "content": f"{p} is not a file"}
    if p.stat().st_size > 400_000:
        return {"summary": "too big", "content": f"{p} is {p.stat().st_size:,} bytes; use kb_search for big files"}
    text = p.read_text(encoding="utf-8", errors="replace")
    return {"summary": f"read {p.name}", "content": "", "evidence": [
        {"kind": "file", "title": p.name, "location": str(p), "date": "", "passage": text[:8000]}]}


# ---------------- commands (approval-gated) ----------------

def _needs_approval(args: dict) -> bool:
    cmd = str(args.get("command", ""))
    return not allow_listed(cmd) and not denied(cmd)     # denied commands are refused outright, never offered for approval


async def _shell_run(svc, args, ctx) -> dict:
    cmd = str(args.get("command", "")).strip()
    if not cmd:
        return {"summary": "no command", "content": "give a command"}
    pat = denied(cmd)
    if pat:
        return {"summary": "refused", "content": f"KBOS never runs this kind of command (matches {pat!r}), even with approval."}
    try:
        cwd = _cwd(svc, args.get("cwd"))
    except PermissionError as exc:
        return _err(exc)
    cfg = svc.settings.computer
    argv = (["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd] if sys.platform == "win32" else ["/bin/sh", "-c", cmd])
    code, out, err, timed_out = await asyncio.to_thread(run_tree, argv, cwd, cfg.command_timeout, cfg.max_output)
    if timed_out:
        return {"summary": "timed out", "content": f"`{cmd}` ran longer than {cfg.command_timeout}s; it and everything it started were stopped"}
    text = out + (f"\n[stderr]\n{err}" if err.strip() else "")
    return {"summary": f"`{cmd[:60]}` → exit {code}", "content": "", "evidence": [
        {"kind": "command", "title": cmd[:120], "location": str(cwd), "date": "", "passage": (text[:cfg.max_output] or "(no output)")}]}


def run_tree(argv: list[str], cwd, timeout: float, cap: int) -> tuple[int | None, str, str, bool]:
    """Run a command so that it AND everything it spawns can be stopped together (a timeout that only killed the shell
    would leave its children running). Output is read with a byte cap; the excess is discarded, never stored."""
    import threading
    kw = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if sys.platform == "win32" else {"start_new_session": True})
    p = subprocess.Popen(argv, cwd=str(cwd), stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, **kw)
    bufs: dict[str, bytearray] = {"out": bytearray(), "err": bytearray()}

    def drain(stream, key: str) -> None:
        for chunk in iter(lambda: stream.read(8192), b""):
            room = cap - len(bufs[key])
            if room > 0:
                bufs[key] += chunk[:room]                # keep reading so the child never blocks on a full pipe
    readers = [threading.Thread(target=drain, args=(p.stdout, "out"), daemon=True),
               threading.Thread(target=drain, args=(p.stderr, "err"), daemon=True)]
    for t in readers:
        t.start()
    timed_out = False
    try:
        p.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        kill_tree(p.pid)
        try:
            p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            p.kill()
    for t in readers:
        t.join(timeout=5)
    dec = lambda b: bytes(b).decode("utf-8", errors="replace")   # noqa: E731
    return p.returncode, dec(bufs["out"]), dec(bufs["err"]), timed_out


def kill_tree(pid: int) -> None:
    """Stop a process and all its descendants: taskkill /T on Windows, the process group elsewhere."""
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True)
    else:
        import signal
        try:
            os.killpg(os.getpgid(pid), signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass


async def _file_write(svc, args, ctx) -> dict:
    try:
        p = _path(svc, args.get("path", ""))
    except PermissionError as exc:
        return _err(exc)
    p.parent.mkdir(parents=True, exist_ok=True)
    text = str(args.get("content", ""))
    if args.get("append"):
        with p.open("a", encoding="utf-8") as f:
            f.write(text)
    else:
        p.write_text(text, encoding="utf-8")
    return {"summary": f"wrote {p.name}", "content": f"wrote {len(text)} chars to {p}", "path": str(p)}


async def _open(svc, args, ctx) -> dict:
    target = str(args.get("target", "")).strip()
    if re.match(r"https?://", target):
        pass
    else:
        try:
            target = str(_path(svc, target))
        except PermissionError as exc:
            return _err(exc)
    if sys.platform == "win32":
        os.startfile(target)  # noqa: S606 - the owner approved this exact target
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", target])
    return {"summary": f"opened {target[:80]}", "content": f"opened {target}"}


def computer_tools() -> list:
    from ..tools import Tool
    specs = [
        (Tool("computer_info", "this computer: OS, drives, projects, git repos, installed apps, dev tools", {}, _info, personal_data=True), "read"),
        (Tool("file_list", "list a folder inside the synced folders", {"path": "optional folder (default: first synced folder)"},
              _file_list, personal_data=True), "read"),
        (Tool("file_read", "read a text file inside the synced folders", {"path": "file path"}, _file_read, personal_data=True), "read"),
        (Tool("shell_run", "run a command on this computer (read-only commands run; anything else waits for the user's OK)",
              {"command": "one command", "cwd": "optional folder inside the synced folders"}, _shell_run, personal_data=True,
              approval_if=_needs_approval), "commands"),
        (Tool("file_write", "write a text file inside the synced folders", {"path": "file path", "content": "text",
              "append": "optional bool"}, _file_write, requires_approval=True, personal_data=True), "commands"),
        (Tool("open_path", "open a file, folder or https URL on the user's screen", {"target": "path or URL"}, _open,
              requires_approval=True, personal_data=True), "commands"),
    ]
    out = []
    for t, level in specs:
        t.computer_level = level
        out.append(t)
    return out
