"""Code mode (M51): agents find tools by need, and run a short script that calls them, instead of carrying every tool
description and every intermediate result in their context.

- `find_tools(query)`: the few tools (built-in, plugin or connector) that match a need, with exact signatures. A big
  connector catalog costs nothing until a task needs it.
- `run_tool_script(code)`: Python that calls tools through a tiny `kbos` client, run in the sandbox (no internet,
  CPU/memory limits). Each call goes back to KBOS's tool gateway with a one-time token that lives only for that
  script; only what the script prints comes back to the model (plus any evidence, numbered like other sources).
  Inside a script: only tools this agent may use, never one that needs your approval or touches the computer, at most
  MAX_CALLS calls in MAX_SECONDS. Anything else must be called directly, so you still approve it.

Sessions live in the database (table tool_sessions) because the agent may run in the worker process and the gateway in
the API process. Only the token's sha256 is stored.
"""

from __future__ import annotations

import hashlib
import json
import re
import secrets
from datetime import datetime, timedelta, timezone

from ..storage import now

GATEWAY_PATH = "/api/tool-gateway/call"
MAX_CALLS = 20
MAX_SECONDS = 30
RESULT_CAP = 8000
NEVER_IN_SCRIPTS = {"run_tool_script", "run_code", "find_tools", "ask_user"}

PRELUDE = '''# --- kbos client (added by KBOS) ---
import json as _json, urllib.request as _rq
class _KBOS:
    def __init__(self, url, token): self._u, self._t = url, token
    def call(self, tool, **args):
        req = _rq.Request(self._u, data=_json.dumps({"token": self._t, "tool": tool, "args": args}).encode(),
                          headers={"Content-Type": "application/json"})
        with _rq.urlopen(req, timeout=25) as r:
            out = _json.loads(r.read())
        if out.get("error"): raise RuntimeError(out["error"])
        return out
    def __getattr__(self, tool): return lambda **args: self.call(tool, **args)
kbos = _KBOS(%r, %r)
# --- your script ---
'''


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def available(settings) -> bool:
    return bool(settings.sandbox.url and settings.sandbox.gateway_url)


# ------------------------------------------------------------------ find_tools
def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(w) > 2}


def find(svc, query: str, allowed: list[str], limit: int = 6) -> list[str]:
    reg = svc.tools
    if any(a in ("connectors",) or a.endswith("*") for a in allowed):
        reg.refresh_connectors()
    if "plugins" in allowed:
        reg.refresh_plugins()
    want = _words(query)
    scored = []
    for name, t in reg.tools.items():
        if name in ("find_tools",) or not reg.check(name, allowed)[0]:
            continue
        have = _words(name.replace("_", " ") + " " + t.description + " " + " ".join(t.args))
        score = len(want & have) + (2 if any(w in name for w in want) else 0)
        if score:
            scored.append((score, name))
    scored.sort(key=lambda x: (-x[0], x[1]))
    lines = []
    for _, name in scored[:limit]:
        t = reg.tools[name]
        args = ", ".join(f"{k}: {v}" for k, v in t.args.items())
        gate = " [needs the user's approval]" if t.requires_approval else " [writes need approval]" if t.approval_if else ""
        lines.append(f"- {name}({args}) — {t.description}{gate}")
    return lines


async def find_tools(svc, args, ctx) -> dict:
    q = str(args.get("query", "")).strip()
    if not q:
        raise ValueError("query: what you need a tool for, e.g. 'read a google sheet' or 'send a slack message'")
    allowed = list(getattr(getattr(ctx, "persona", None), "allowed_tools", []) or [])
    lines = find(svc, q, allowed)
    if not lines:
        return {"summary": f"No tool matches '{q}'", "content": "nothing matches; try other words, or do it another way"}
    return {"summary": f"{len(lines)} tool(s) for '{q}'", "content": "Call these directly by name:\n" + "\n".join(lines)}


# ------------------------------------------------------------------ run_tool_script
def _open_session(svc, ctx) -> str:
    token = secrets.token_urlsafe(24)
    persona = getattr(ctx, "persona", None)
    deadline = (datetime.now(timezone.utc) + timedelta(seconds=MAX_SECONDS + 10)).isoformat(timespec="seconds")
    svc.db.conn.execute(
        "INSERT INTO tool_sessions (token_hash, run_id, task_id, persona, role, allowed, calls, evidence, expires_at, created_at) "
        "VALUES (?,?,?,?,?,?,0,'[]',?,?)",
        (_hash(token), (ctx.run or {}).get("id"), (ctx.task or {}).get("id"), getattr(persona, "name", ""),
         getattr(ctx, "role", "") or (ctx.task or {}).get("role", ""), json.dumps(list(getattr(persona, "allowed_tools", []) or [])),
         deadline, now()))
    return token


def _close_session(svc, token: str) -> dict:
    r = svc.db.conn.execute("SELECT calls, evidence FROM tool_sessions WHERE token_hash=?", (_hash(token),)).fetchone()
    svc.db.conn.execute("DELETE FROM tool_sessions WHERE token_hash=?", (_hash(token),))
    return {"calls": r[0], "evidence": json.loads(r[1] or "[]")} if r else {"calls": 0, "evidence": []}


async def run_tool_script(svc, args, ctx) -> dict:
    from .sandbox import run_code
    if not available(svc.settings):
        raise ValueError("code mode needs the sandbox ([sandbox] url and gateway_url, i.e. Docker); call tools directly instead")
    code = str(args.get("code", ""))
    if not code.strip():
        raise ValueError("code: a short Python script; call tools as kbos.<tool>(arg=value) and print() only what you need")
    token = _open_session(svc, ctx)
    url = svc.settings.sandbox.gateway_url.rstrip("/") + GATEWAY_PATH
    try:
        res = await run_code(svc, PRELUDE % (url, token) + code, MAX_SECONDS)
    finally:
        done = _close_session(svc, token)
    out = (res.get("stdout") or "")[-RESULT_CAP:]
    err = (res.get("stderr") or "")[-1500:]
    content = out + (f"\nstderr:\n{err}" if err.strip() else "")
    return {"summary": f"Script ran: {done['calls']} tool call(s), exit {res.get('exit_code')}", "content": content or "(no output)",
            "evidence": done["evidence"]}


# ------------------------------------------------------------------ the gateway (called from the sandbox)
class GatewayError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


async def gateway_call(svc, token: str, tool: str, args: dict) -> dict:
    from ..runtime.ctx import TaskCtx
    from ..runtime.personas import get_persona
    conn = svc.db.conn
    row = conn.execute("SELECT run_id, task_id, persona, role, allowed, calls, evidence, expires_at FROM tool_sessions "
                       "WHERE token_hash=?", (_hash(token or ""),)).fetchone()
    if not row:
        raise GatewayError("unknown or finished script session", 401)
    run_id, task_id, persona_name, role, allowed_json, calls, evidence_json, expires = row
    if datetime.fromisoformat(expires) < datetime.now(timezone.utc):
        raise GatewayError("this script ran out of time", 401)
    if calls >= MAX_CALLS:
        raise GatewayError(f"at most {MAX_CALLS} tool calls per script", 429)
    allowed = json.loads(allowed_json or "[]")
    reg = svc.tools
    ok, why = reg.check(tool, allowed, run_id=run_id)
    if not ok:
        raise GatewayError(why, 403)
    t = reg.tools[tool]
    if tool in NEVER_IN_SCRIPTS or getattr(t, "computer_level", None) is not None:
        raise GatewayError(f"'{tool}' can't be called from a script: call it directly", 403)
    if reg.needs_approval(tool, args or {}):
        raise GatewayError(f"'{tool}' needs the user's approval: call it directly so they can approve it", 403)
    conn.execute("UPDATE tool_sessions SET calls = calls + 1 WHERE token_hash=?", (_hash(token),))
    from ..runtime import scheduler
    run = scheduler.get_run(svc, run_id) if run_id else {"id": None}
    task = {"id": task_id, "role": role, "input": {}}
    ctx = TaskCtx(svc=svc, run=run or {"id": run_id}, task=task, persona=get_persona(persona_name or None, role or "researcher"))
    result = await t.fn(svc, args or {}, ctx)
    evidence = [{k: (str(e.get(k, ""))[:1500] if k == "passage" else e.get(k)) for k in ("kind", "title", "location", "date", "passage", "collection")
                 if k in e} for e in (result.get("evidence") or [])]
    if evidence:
        kept = json.loads(evidence_json or "[]") + evidence
        conn.execute("UPDATE tool_sessions SET evidence=? WHERE token_hash=?", (json.dumps(kept[:40]), _hash(token)))
    return {"summary": result.get("summary", ""), "content": str(result.get("content", ""))[:RESULT_CAP], "evidence": evidence}
