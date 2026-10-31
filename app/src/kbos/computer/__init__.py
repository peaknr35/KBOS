"""KBOS learns the computer it runs on: machine, drives, user folders, projects, installed apps and dev tools.

Read-only. Never collected: browser profiles or history, credentials, `.env` contents, anything under `sync_exclude`.
`kbos computer scan` saves the profile as one document (source "computer") plus one fact memory; `kbos computer
suggest` lists folders worth syncing (you add them). What KBOS may DO on the computer is computer/actions.py."""

from __future__ import annotations

import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

DEV_TOOLS = ("git", "python", "node", "npm", "docker", "gh", "cf", "wrangler", "code", "ollama", "uv", "go", "cargo", "java")
SKIP_DIRS = {"windows", "program files", "program files (x86)", "programdata", "$recycle.bin", "system volume information",
             "appdata", "recovery", "perflogs", "msocache", "node_modules", ".git", "$windows.~ws", "$winreagent", "config.msi"}
INSTALL_LIKE = re.compile(r"(temp|tmp|cache|^ruby\d|^python\d|^perl|^strawberry|^msys|^cygwin|^xampp|^nvidia|^intel|^amd|^drivers?$|"
                          r"^inetpub$|^onedrivetemp$|^\$|^swsetup$|^esd$|^dell$|^hp$)", re.I)
# whole path names only ("knowledge" is not "edge"): secrets, keys, browser profiles, wallets
PRIVATE = re.compile(r"(^|[\\/\s\"'])(\.env(\.[\w.-]+)?|\.ssh|\.gnupg|\.aws|\.azure|\.kube|\.docker|\.netrc|\.npmrc|\.pypirc|"
                     r"credentials(\.\w+)?|[\w.-]*\.(pem|key|pfx|p12|kdbx)|id_(rsa|dsa|ecdsa|ed25519)(\.pub)?|login data|cookies|"
                     r"user data|mozilla|bravesoftware|keychains?|wallets?)([\\/\s\"']|$)", re.I)


def sync_roots(settings) -> list[Path]:
    return [Path(s.path).expanduser().resolve() for s in settings.knowledge.sync if s.path]


def is_private(path: Path, settings=None) -> bool:
    excluded = {x.lower() for x in (settings.knowledge.sync_exclude if settings else [])}
    return any(PRIVATE.fullmatch(part) or PRIVATE.search(f"/{part}/") or part.lower() in excluded for part in path.parts)


def inside(path: Path, roots: list[Path]) -> bool:
    try:
        p = path.expanduser().resolve()
    except OSError:
        return False
    return any(p == r or r in p.parents for r in roots)


def _ram_gb() -> float | None:
    try:
        if sys.platform == "win32":
            import ctypes

            class MS(ctypes.Structure):
                _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong), ("avail", ctypes.c_ulonglong),
                            ("tp", ctypes.c_ulonglong), ("ap", ctypes.c_ulonglong), ("tv", ctypes.c_ulonglong), ("av", ctypes.c_ulonglong),
                            ("ax", ctypes.c_ulonglong)]
            m = MS()
            m.l = ctypes.sizeof(MS)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return round(m.total / 2**30, 1)
        return round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30, 1)
    except Exception:  # noqa: BLE001
        return None


def drives() -> list[dict]:
    roots = [f"{c}:\\" for c in "CDEFGHIJKLMNOPQRSTUVWXYZ" if os.path.exists(f"{c}:\\")] if sys.platform == "win32" else ["/"]
    out = []
    for r in roots:
        try:
            u = shutil.disk_usage(r)
            out.append({"root": r, "total_gb": round(u.total / 2**30), "free_gb": round(u.free / 2**30)})
        except OSError:
            continue
    return out


def installed_apps(limit: int = 400) -> list[str]:
    names: set[str] = set()
    if sys.platform == "win32":
        import winreg
        keys = [(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
                (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall")]
        for hive, path in keys:
            try:
                with winreg.OpenKey(hive, path) as k:
                    for i in range(winreg.QueryInfoKey(k)[0]):
                        try:
                            with winreg.OpenKey(k, winreg.EnumKey(k, i)) as sub:
                                name = winreg.QueryValueEx(sub, "DisplayName")[0]
                                if name and not re.search(r"(update|hotfix|redistributable|runtime|sdk|\bkb\d+)", name, re.I):
                                    names.add(str(name).strip())
                        except OSError:
                            continue
            except OSError:
                continue
    elif sys.platform == "darwin":
        names = {p.stem for p in Path("/Applications").glob("*.app")}
    else:
        for d in (Path("/usr/share/applications"), Path.home() / ".local/share/applications"):
            names |= {p.stem for p in d.glob("*.desktop")} if d.exists() else set()
    return sorted(names, key=str.lower)[:limit]


def dev_tools() -> dict[str, str]:
    out = {}
    for t in DEV_TOOLS:
        exe = shutil.which(t)
        if not exe:
            continue
        try:
            r = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=6, encoding="utf-8", errors="replace")
            line = (r.stdout or r.stderr).strip().splitlines()
            out[t] = line[0][:80] if line else "installed"
        except (OSError, subprocess.SubprocessError):
            out[t] = "installed"
    return out


def git_repos(roots: list[Path], settings=None, limit: int = 60, depth: int = 3) -> list[str]:
    found: list[str] = []
    for root in roots:
        stack = [(root, 0)]
        while stack and len(found) < limit:
            d, lvl = stack.pop()
            try:
                entries = list(os.scandir(d))
            except OSError:
                continue
            if any(e.name == ".git" for e in entries):
                found.append(str(d))
                continue
            if lvl < depth:
                stack += [(Path(e.path), lvl + 1) for e in entries
                          if e.is_dir(follow_symlinks=False) and e.name.lower() not in SKIP_DIRS and not e.name.startswith(".")
                          and not is_private(Path(e.path), settings)]
    return sorted(found)[:limit]


def profile(svc) -> dict:
    s = svc.settings
    roots = sync_roots(s)
    home = Path.home()
    try:
        projects = [p["project"] for p in svc.knowledge.projects(limit=25)]
    except Exception:  # noqa: BLE001 - an empty library is fine
        projects = []
    return {
        "machine": platform.node(), "os": f"{platform.system()} {platform.release()} ({platform.version()})",
        "cpu": platform.processor() or platform.machine(), "cores": os.cpu_count(), "ram_gb": _ram_gb(), "drives": drives(),
        "user_folders": [str(home / n) for n in ("Documents", "Desktop", "Downloads", "Pictures", "OneDrive") if (home / n).exists()],
        "synced": [str(r) for r in roots], "projects": projects, "git_repos": git_repos(roots, s),
        "apps": installed_apps(), "dev_tools": dev_tools(), "computer_access": s.computer.access,
    }


def render(p: dict) -> str:
    lines = [f"# Computer profile ({p['machine']})", "", f"- OS: {p['os']}", f"- CPU: {p['cpu']} · {p['cores']} cores · RAM: {p['ram_gb']} GB",
             f"- KBOS may: {p['computer_access']} (read = learn only · commands = safe commands, the rest asks · full = + desktop control, asks)",
             "", "## Drives"] + [f"- {d['root']} {d['free_gb']} GB free of {d['total_gb']} GB" for d in p["drives"]]
    lines += ["", "## Folders KBOS reads (synced)"] + [f"- {x}" for x in p["synced"] or ["(none yet: kbos computer suggest)"]]
    lines += ["", "## User folders"] + [f"- {x}" for x in p["user_folders"]]
    if p["projects"]:
        lines += ["", "## Projects (most recent first)"] + [f"- {x}" for x in p["projects"]]
    if p["git_repos"]:
        lines += ["", "## Git repositories"] + [f"- {x}" for x in p["git_repos"]]
    if p["dev_tools"]:
        lines += ["", "## Developer tools"] + [f"- {k}: {v}" for k, v in p["dev_tools"].items()]
    if p["apps"]:
        lines += ["", f"## Installed apps ({len(p['apps'])})", ", ".join(p["apps"])]
    return "\n".join(lines) + "\n"


def scan(svc) -> dict:
    """Profile → one knowledge document + one fact memory (replaced on every scan)."""
    p = profile(svc)
    md = render(p)
    svc.knowledge.ingest_text(f"Computer profile ({p['machine']})", md, source="computer", source_id=f"computer:{p['machine']}")
    projects = ", ".join(p["projects"][:5])
    disks = ", ".join(f"{d['root']} {d['free_gb']} GB free" for d in p["drives"])
    fact = (f"Computer {p['machine']}: {p['os'].split(' (')[0]}, {p['ram_gb']} GB RAM, {p['cores']} cores; drives {disks}"
            + (f"; recent projects: {projects}" if projects else "") + f"; KBOS computer access: {p['computer_access']}.")
    try:
        svc.memory.remember(fact, kind="fact", source=("kbos", f"computer:{p['machine']}"))
    except Exception:  # noqa: BLE001 - the document is the record; the memory is a convenience
        pass
    return {**p, "document": f"Computer profile ({p['machine']})", "chars": len(md)}


def _size(path: Path, cap: int = 4000) -> tuple[int, bool]:
    n = 0
    for _root, dirs, files in os.walk(path):
        dirs[:] = [d for d in dirs if d.lower() not in SKIP_DIRS and not d.startswith(".")]
        n += len(files)
        if n >= cap:
            return n, True
    return n, False


def suggest(svc, limit: int = 15) -> list[dict]:
    """Folders worth syncing that aren't yet: user folders and top-level folders on your drives. You decide."""
    s = svc.settings
    roots = sync_roots(s)
    home = Path.home()
    cands = [home / n for n in ("Documents", "Desktop", "OneDrive")]
    for d in drives():
        try:
            cands += [Path(e.path) for e in os.scandir(d["root"]) if e.is_dir() and e.name.lower() not in SKIP_DIRS
                      and not e.name.startswith(("$", "."))]
        except OSError:
            continue
    out = []
    for c in cands:
        try:                        # a folder you can't read (Linux /lost+found) raises on Python < 3.14; skip it
            if not c.exists() or inside(c, roots) or any(c in r.parents for r in roots) or is_private(c, s) or c == home:
                continue
            if INSTALL_LIKE.search(c.name) or (c / "bin").is_dir() and (c / "lib").is_dir():   # a program's install, not your work
                continue
        except OSError:
            continue
        files, more = _size(c)
        if files >= 5:
            out.append({"path": str(c), "files": files, "more": more})
        if len(out) >= limit:
            break
    return out
