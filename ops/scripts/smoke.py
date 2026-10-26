"""Smoke test: does KBOS still work exactly as before? Snapshot every user-facing surface, then compare.

    python ops/scripts/smoke.py --save baseline        # before a change
    python ops/scripts/smoke.py --compare baseline     # after: exits 1 on any difference

Checks (read-only; nothing is written to your data):
  CLI      every `kbos` subcommand exists and its --help works; recall / today / projects / claims / release / plugins /
           wiki status / runs run without error
  API      the running server (http://127.0.0.1:8787, token from .env, never printed): health + every main endpoint
           answers 200 with the same keys; stable counts (memories, claims, releases, wiki pages) must match
  MCP      `kbos mcp` starts and lists the same tools; start-up time is recorded
  Web      the dashboard page and its bundle load
Snapshots live in data/smoke/ (gitignored, private).
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve()
ROOT = next(p for p in HERE.parents if (p / "pyproject.toml").exists())
KBOS = ROOT / ".venv" / ("Scripts/kbos.exe" if os.name == "nt" else "bin/kbos")
PY = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
BASE = os.environ.get("KBOS_URL", "http://127.0.0.1:8787")
SNAP = ROOT / "data" / "smoke"
STABLE = {"/api/brain": ("memories", "synapses", "claims_approved", "release", "wiki_pages"),
          "/api/releases": (), "/api/claims": (), "/api/wiki": ()}
ENDPOINTS = ["/healthz", "/api/config", "/api/brain", "/api/jobs", "/api/claims", "/api/releases", "/api/insights", "/api/wiki",
             "/api/knowledge/projects", "/api/memory?status=active", "/api/memory/today", "/api/plugins", "/api/crew",
             "/api/runs", "/api/knowledge"]
CLI_RUNS = [["recall", "how do I like answers"], ["today"], ["projects", "--limit", "3"], ["claims", "list"], ["release", "list"],
            ["plugins"], ["wiki", "status"], ["runs", "--limit", "3"]]


def run(args: list[str], timeout: int = 120) -> tuple[int, str]:
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    p = subprocess.run([str(KBOS), *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=timeout, env=env)
    return p.returncode, (p.stdout + p.stderr)


def cli() -> dict:
    code, out = run(["--help"])
    import re
    m = re.search(r"\{([^}]+)\}", out)
    commands = sorted(m.group(1).split(",")) if m else []
    helps = {c: run([c, "--help"])[0] for c in commands}
    runs = {" ".join(a): run(a)[0] for a in CLI_RUNS}
    return {"commands": commands, "help_exit_codes": helps, "run_exit_codes": runs}


def api() -> dict:
    import httpx
    token = ""
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if line.startswith("KBOS_API_TOKEN="):
                token = line.split("=", 1)[1].strip().strip('"')
    h = {"Authorization": f"Bearer {token}"} if token else {}
    out = {}
    with httpx.Client(base_url=BASE, headers=h, timeout=60) as c:
        for ep in ENDPOINTS:
            try:
                r = c.get(ep)
                body = r.json() if "json" in r.headers.get("content-type", "") else None
            except Exception as exc:  # noqa: BLE001
                out[ep] = {"status": f"error: {exc.__class__.__name__}"}
                continue
            rec = {"status": r.status_code, "keys": sorted(body)[:60] if isinstance(body, dict) else ("list" if isinstance(body, list) else None)}
            path = ep.split("?")[0]
            if path in STABLE and r.status_code == 200:
                if isinstance(body, dict):
                    rec["stable"] = {k: body.get(k) for k in STABLE[path]} if STABLE[path] else {"len": len(body.get("pages", body.get("versions", [])) or [])}
                elif isinstance(body, list):
                    rec["stable"] = {"len": len(body)}
            out[ep] = rec
        page = c.get("/")
        out["/"] = {"status": page.status_code, "has_bundle": "assets/index-" in page.text}
    return out


def mcp() -> dict:
    code = r'''
import asyncio, json, os, sys, time
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
async def main():
    t = time.time()
    p = StdioServerParameters(command=sys.argv[1], args=["mcp"], cwd=sys.argv[2])
    async with stdio_client(p) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            tools = sorted(x.name for x in (await s.list_tools()).tools)
    print(json.dumps({"tools": tools, "startup_s": round(time.time() - t, 2)}))
asyncio.run(main())
'''
    p = subprocess.run([str(PY), "-c", code, str(KBOS), str(ROOT)], capture_output=True, text=True, timeout=120, cwd=ROOT)
    try:
        return json.loads(p.stdout.strip().splitlines()[-1])
    except (IndexError, json.JSONDecodeError):
        return {"error": (p.stderr or p.stdout)[-300:]}


def snapshot() -> dict:
    return {"taken": time.strftime("%Y-%m-%d %H:%M:%S"), "cli": cli(), "api": api(), "mcp": mcp()}


def compare(a: dict, b: dict) -> list[str]:
    diffs = []
    if a["cli"]["commands"] != b["cli"]["commands"]:
        diffs.append(f"CLI commands changed: -{set(a['cli']['commands']) - set(b['cli']['commands'])} +{set(b['cli']['commands']) - set(a['cli']['commands'])}")
    for k in ("help_exit_codes", "run_exit_codes"):
        for name, code in a["cli"][k].items():
            if b["cli"][k].get(name) != code:
                diffs.append(f"`kbos {name}` exit code {code} → {b['cli'][k].get(name)}")
    for ep, rec in a["api"].items():
        new = b["api"].get(ep, {})
        for field in ("status", "keys", "stable", "has_bundle"):
            if field in rec and rec.get(field) != new.get(field):
                diffs.append(f"{ep} {field}: {rec.get(field)} → {new.get(field)}")
    if a["mcp"].get("tools") != b["mcp"].get("tools"):
        diffs.append(f"MCP tools changed: {a['mcp'].get('tools')} → {b['mcp'].get('tools')}")
    return diffs


def main() -> None:
    for s in (sys.stdout, sys.stderr):   # Windows consoles default to cp1252
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--save", metavar="LABEL")
    ap.add_argument("--compare", metavar="LABEL")
    a = ap.parse_args()
    snap = snapshot()
    SNAP.mkdir(parents=True, exist_ok=True)
    if a.save:
        (SNAP / f"{a.save}.json").write_text(json.dumps(snap, indent=2), encoding="utf-8")
        print(f"saved {len(snap['cli']['commands'])} commands, {len(snap['api'])} endpoints, "
              f"{len(snap['mcp'].get('tools', []))} MCP tools (start-up {snap['mcp'].get('startup_s')} s) → data/smoke/{a.save}.json")
    if a.compare:
        base = json.loads((SNAP / f"{a.compare}.json").read_text(encoding="utf-8"))
        diffs = compare(base, snap)
        print(f"MCP start-up: {base['mcp'].get('startup_s')} s → {snap['mcp'].get('startup_s')} s")
        if diffs:
            print("DIFFERENCES:\n  " + "\n  ".join(diffs))
            sys.exit(1)
        print("no differences — everything works as before")


if __name__ == "__main__":
    main()
