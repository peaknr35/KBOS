#!/usr/bin/env python3
"""
icm_serve.py — deploy an ICM workspace so several people can use one model on it.

The ICM paper (§5.2) names what folders lack for multiple users: queueing,
state isolation and deployment infrastructure. This server adds exactly that,
with the Python standard library only:

  roles & permissions  owner / editor / reviewer / viewer (configurable), plus
                       per-stage overrides, e.g. only owners approve 07_ship
  state isolation      "per-user": everyone gets their own copy of the product
                       (outputs) over the shared factory; "shared": one product
  queueing             one run at a time per workspace copy (others get 409 busy)
  stage-scoped model   a stage run or chat sends the model ONLY Layer 0, Layer 1,
                       that stage's contract and the inputs it declares
  edit surfaces        people can edit stage outputs; contracts and the factory are
                       read-only through the API
  data privacy         tokens stored as SHA-256; secrets never served or sent to the
                       model; chat content is NOT logged (only hashes); binds to
                       127.0.0.1 unless you choose otherwise
  audit trail          hash-chained ledger of every write, run, approval and chat

Usage:
    python icm_serve.py new-token                  # prints a token and the hash to put in the config
    python icm_serve.py <package.zip | workspace/> --config deploy.json [--data ./icm-data] [--port 8765] [--host 127.0.0.1]

Config (deploy.json):
    {"isolation": "per-user", "model": {"provider": "auto"},
     "users": [{"id": "nati", "role": "owner", "token_sha256": "..."}],
     "roles": {"owner": ["read","write","run","approve","chat","admin"], ...},
     "stage_permissions": {"07_ship": {"approve": ["owner"]}}}
Model providers: auto, anthropic, openai, openrouter, google, xai, ollama, echo (no model:
returns a summary of the context it would send; for demos and tests).
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import sys
import threading
import zipfile
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PurePosixPath
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import icm  # noqa: E402
import ledger  # noqa: E402

DEFAULT_ROLES = {"owner": ["read", "write", "run", "approve", "chat", "admin"], "editor": ["read", "write", "run", "chat"],
                 "reviewer": ["read", "approve", "chat"], "viewer": ["read"]}
MAX_BODY = 1_000_000
STAGE_NAME = re.compile(r"^\d{1,3}[_\-.][\w.-]+$")
SYSTEM = ("You are executing ONE stage of an ICM workspace. The contract (Layer 2) is your instruction: follow its Process "
          "and produce exactly what its Outputs table names. Use only the files provided. Reference material (Layer 3) is a "
          "constraint; working material (Layer 4) is your input. Reply with the content of the output file only.")


def hash_token(t: str) -> str:
    return hashlib.sha256(t.encode()).hexdigest()


# ------------------------------------------------------------------ workspace store

class Store:
    def __init__(self, package: Path, data: Path, config: dict):
        self.data = data.resolve()
        self.cfg = config
        self.factory = self.data / "factory"
        self.locks: dict[str, threading.Lock] = {}
        self.busy: dict[str, str] = {}
        self.meta_lock = threading.Lock()
        self._load(package.resolve())

    def _load(self, package: Path):
        if self.factory.exists():
            for dp, dns, fns in os.walk(self.factory):
                os.chmod(dp, 0o755)
            shutil.rmtree(self.factory)
        self.factory.mkdir(parents=True)
        if package.is_dir():
            shutil.copytree(package, self.factory, dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("quarantine", "vault", ".git", "node_modules", "__pycache__"))
            self.manifest = {"files": {}}
        else:
            with zipfile.ZipFile(package) as z:
                names = z.namelist()
                manifest = json.loads(z.read("manifest.json")) if "manifest.json" in names else None
                if manifest is None:
                    raise SystemExit("Package has no manifest.json. Create it with icm_pack.py.")
                for n in names:
                    pp = PurePosixPath(n)
                    if n == "manifest.json" or n.endswith("/"):
                        continue
                    if pp.is_absolute() or ".." in pp.parts:
                        raise SystemExit(f"Refusing package: unsafe path {n}")
                    data = z.read(n)
                    if manifest["files"].get(n) != icm.sha256_bytes(data):
                        raise SystemExit(f"Refusing package: {n} doesn't match its manifest hash")
                    dest = self.factory / n
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    if pp.name != ".keep":
                        dest.write_bytes(data)
            self.manifest = manifest
        if not icm.find_router(self.factory):
            raise SystemExit("Not an ICM workspace (no CLAUDE.md, AGENTS.md or SKILL.md).")

    def workspace_for(self, user: str) -> Path:
        """per-user: a private copy of the product over the shared factory. shared: one copy."""
        scope = user if self.cfg.get("isolation", "per-user") == "per-user" else "_shared"
        ws = self.data / "workspaces" / scope
        with self.meta_lock:
            if not ws.exists():
                shutil.copytree(self.factory, ws)
                for s in icm.find_stages(ws):
                    (s.path / "output").mkdir(exist_ok=True)
            self.locks.setdefault(str(ws), threading.Lock())
        return ws

    def ledger_path(self, ws: Path) -> Path:
        return ws / ".server-ledger.jsonl"


# ------------------------------------------------------------------ model

def call_model(cfg: dict, context: str, files: list[str], stage: str, message: str) -> str:
    provider = (cfg.get("model") or {}).get("provider", "auto")
    if provider == "echo":
        return (f"# {stage} — echo provider (no model was called)\n\nFiles in context ({len(files)}):\n"
                + "\n".join(f"- {f}" for f in files) + (f"\n\nRequest: {message}" if message else "") + "\n")
    import quick_prompt
    prov = quick_prompt.pick_provider(provider)
    if not prov:
        raise RuntimeError("No model provider configured (set an API key, or model.provider in the config).")
    if (cfg.get("model") or {}).get("model"):
        os.environ["RRS_LLM_MODEL"] = cfg["model"]["model"]
    user = f"{context}\n\n===== Request =====\n{message or 'Execute this stage now.'}"
    return quick_prompt.call_llm(prov, SYSTEM, user)


# ------------------------------------------------------------------ HTTP

class Handler(BaseHTTPRequestHandler):
    store: Store
    server_version = "icm-serve/1.0"

    # ---- plumbing
    def log_message(self, fmt, *args):
        if os.environ.get("ICM_SERVE_VERBOSE"):
            super().log_message(fmt, *args)

    def send(self, code: int, body, ctype: str = "application/json"):
        data = body if isinstance(body, bytes) else (json.dumps(body, indent=2) if ctype == "application/json" else body).encode()
        self.send_response(code)
        self.send_header("Content-Type", f"{ctype}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(data)

    def err(self, code: int, msg: str):
        self.send(code, {"error": msg})

    def body(self) -> bytes:
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY:
            raise ValueError("body too large")
        return self.rfile.read(n) if n else b""

    def user(self) -> dict | None:
        auth = self.headers.get("Authorization", "")
        tok = auth[7:].strip() if auth.startswith("Bearer ") else ""
        if not tok:
            return None
        h = hash_token(tok)
        for u in self.store.cfg.get("users", []):
            if hmac.compare_digest(u.get("token_sha256", ""), h):
                return u
        return None

    def can(self, u: dict, perm: str, stage: str | None = None) -> bool:
        roles = {**DEFAULT_ROLES, **self.store.cfg.get("roles", {})}
        if perm not in roles.get(u.get("role", ""), []):
            return False
        if stage:
            allowed = (self.store.cfg.get("stage_permissions", {}).get(stage, {}) or {}).get(perm)
            if allowed is not None and u.get("role") not in allowed and u.get("id") not in allowed:
                return False
        return True

    def safe_path(self, ws: Path, rel: str) -> Path | None:
        if not rel or rel.startswith("/") or "\\" in rel or ".." in PurePosixPath(rel).parts:
            return None
        p = (ws / rel).resolve()
        if ws.resolve() not in p.parents:
            return None
        if icm.SECRET_NAMES.search(rel) or PurePosixPath(rel).name.startswith(".server-") or PurePosixPath(rel).parts[0] in ("quarantine", "vault"):
            return None
        return p

    def find_stage(self, ws: Path, name: str) -> icm.Stage | None:
        if not STAGE_NAME.match(name or ""):
            return None
        return next((s for s in icm.find_stages(ws) if s.name == name), None)

    def approvals(self, ws: Path) -> dict:
        p = ws / ".server-approvals.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    # ---- routes
    def do_GET(self):
        url = urlparse(self.path)
        if url.path in ("/", "/index.html"):
            return self.send(200, UI_HTML, "text/html")
        u = self.user()
        if not u:
            return self.err(401, "Send Authorization: Bearer <token>.")
        ws = self.store.workspace_for(u["id"])
        if url.path == "/api/me":
            roles = {**DEFAULT_ROLES, **self.store.cfg.get("roles", {})}
            return self.send(200, {"id": u["id"], "role": u["role"], "permissions": roles.get(u["role"], []),
                                   "isolation": self.store.cfg.get("isolation", "per-user")})
        if not self.can(u, "read"):
            return self.err(403, "Your role can't read this workspace.")
        if url.path == "/api/workspace":
            router = icm.find_router(ws)
            appr = self.approvals(ws)
            stale = {s["stage"] for s in icm.stale_stages(icm.find_stages(ws), {})}
            stages = []
            for s in icm.find_stages(ws):
                outs = [p.name for p in (s.path / "output").glob("*") if p.is_file() and not p.name.startswith("_")] if (s.path / "output").is_dir() else []
                missing = icm.check_inputs(s, {})
                status = "approved" if s.name in appr else "done" if outs and not icm.check_outputs(s, {}) else "blocked" if missing else "ready"
                stages.append({"name": s.name, "title": s.contract.title if s.contract else s.name, "job": s.contract.job if s.contract else "",
                               "status": status, "stale": s.name in stale, "missing_inputs": missing, "outputs": outs,
                               "can": {p: self.can(u, p, s.name) for p in ("write", "run", "approve", "chat")}})
            return self.send(200, {"router": router.read_text(encoding="utf-8") if router else "",
                                   "routing": (ws / "CONTEXT.md").read_text(encoding="utf-8") if (ws / "CONTEXT.md").exists() else "",
                                   "stages": stages})
        m = re.match(r"^/api/stage/([^/]+)$", url.path)
        if m:
            s = self.find_stage(ws, m.group(1))
            if not s:
                return self.err(404, "No such stage.")
            c = s.contract
            return self.send(200, {"name": s.name, "contract": c.raw if c else "",
                                   "inputs": [vars(i) for i in (c.inputs if c else [])], "outputs": [vars(o) for o in (c.outputs if c else [])],
                                   "human": c.human if c else [], "verify": c.verify if c else [],
                                   "files": sorted(p.relative_to(ws).as_posix() for p in (s.path / "output").rglob("*") if p.is_file() and not p.name.startswith("_")) if (s.path / "output").exists() else [],
                                   "approval": self.approvals(ws).get(s.name)})
        if url.path == "/api/file":
            rel = (parse_qs(url.query).get("path") or [""])[0]
            p = self.safe_path(ws, rel)
            if not p:
                return self.err(400, "That path isn't allowed.")
            if not p.is_file():
                return self.err(404, "No such file.")
            if p.stat().st_size > MAX_BODY:
                return self.err(413, "File too large to view here.")
            return self.send(200, {"path": rel, "content": p.read_text(encoding="utf-8", errors="replace"),
                                   "editable": self.editable(rel) and self.can(u, "write", self.stage_of(rel))})
        if url.path == "/api/audit":
            if not self.can(u, "admin"):
                return self.err(403, "Only admins can read the audit trail.")
            L = self.store.ledger_path(ws)
            ok, msg = ledger.verify(L) if L.exists() else (True, "empty")
            return self.send(200, {"integrity": msg, "ok": ok, "entries": ledger.read(L)[-200:] if L.exists() else []})
        return self.err(404, "Not found.")

    def editable(self, rel: str) -> bool:
        parts = PurePosixPath(rel).parts
        return len(parts) >= 4 and parts[0] == "stages" and parts[2] == "output" and not parts[-1].startswith("_")

    def stage_of(self, rel: str) -> str | None:
        parts = PurePosixPath(rel).parts
        return parts[1] if len(parts) > 1 and parts[0] == "stages" else None

    def do_PUT(self):
        url = urlparse(self.path)
        u = self.user()
        if not u:
            return self.err(401, "Send Authorization: Bearer <token>.")
        if url.path != "/api/file":
            return self.err(404, "Not found.")
        ws = self.store.workspace_for(u["id"])
        rel = (parse_qs(url.query).get("path") or [""])[0]
        p = self.safe_path(ws, rel)
        if not p:
            return self.err(400, "That path isn't allowed.")
        if not self.editable(rel):
            return self.err(403, "Only stage output/ files are editable here. Contracts and reference material change in the factory, not in a deployment.")
        if not self.can(u, "write", self.stage_of(rel)):
            return self.err(403, "Your role can't edit this stage's output.")
        try:
            data = self.body()
            text = data.decode("utf-8")
        except (ValueError, UnicodeDecodeError) as e:
            return self.err(400, f"Bad body: {e}")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        ledger.append(self.store.ledger_path(ws), "edit", {"user": u["id"], "path": rel, "sha256": icm.sha256_bytes(data)})
        return self.send(200, {"saved": rel, "bytes": len(data)})

    def do_POST(self):
        url = urlparse(self.path)
        u = self.user()
        if not u:
            return self.err(401, "Send Authorization: Bearer <token>.")
        ws = self.store.workspace_for(u["id"])
        try:
            req = json.loads(self.body() or b"{}")
        except (ValueError, json.JSONDecodeError):
            return self.err(400, "Send a JSON body.")
        m = re.match(r"^/api/stage/([^/]+)/(run|approve)$", url.path)
        if m:
            s = self.find_stage(ws, m.group(1))
            if not s or not s.contract:
                return self.err(404, "No such stage (or it has no contract).")
            return self.run_stage(u, ws, s, req) if m.group(2) == "run" else self.approve(u, ws, s, req)
        if url.path == "/api/chat":
            s = self.find_stage(ws, str(req.get("stage", "")))
            if not s or not s.contract:
                return self.err(404, "Pick a stage to chat about.")
            if not self.can(u, "chat", s.name):
                return self.err(403, "Your role can't chat here.")
            msg = str(req.get("message", ""))[:8000]
            ctx, files = icm.stage_context(ws, s, {})
            try:
                reply = call_model(self.store.cfg, ctx, files, s.name, msg)
            except Exception as e:
                return self.err(502, f"Model call failed: {str(e)[:200]}")
            # privacy: the ledger keeps hashes, never the conversation
            ledger.append(self.store.ledger_path(ws), "chat", {"user": u["id"], "stage": s.name,
                                                               "message_sha256": hash_token(msg), "reply_sha256": hash_token(reply), "context_files": files})
            return self.send(200, {"reply": reply, "context_files": files})
        return self.err(404, "Not found.")

    def run_stage(self, u: dict, ws: Path, s: icm.Stage, req: dict):
        if not self.can(u, "run", s.name):
            return self.err(403, "Your role can't run stages.")
        missing = icm.check_inputs(s, {})
        if missing:
            return self.err(409, f"This stage's contract needs {', '.join(missing)}, which doesn't exist yet. Run the earlier stage first.")
        lock = self.store.locks[str(ws)]
        if not lock.acquire(blocking=False):
            return self.err(409, f"Busy: {self.store.busy.get(str(ws), 'another run')} is in progress on this workspace. Try again when it finishes.")
        try:
            self.store.busy[str(ws)] = f"{u['id']} running {s.name}"
            ctx, files = icm.stage_context(ws, s, {})
            try:
                reply = call_model(self.store.cfg, ctx, files, s.name, str(req.get("message", ""))[:8000])
            except Exception as e:
                return self.err(502, f"Model call failed: {str(e)[:200]}")
            target = next((o.path for o in s.contract.outputs if o.path.startswith("output/") and re.search(r"\.(md|txt|json|csv)$", o.path)),
                          "output/agent-output.md")
            dest = s.path / target
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(reply if reply.endswith("\n") else reply + "\n", encoding="utf-8")
            rec = icm.write_provenance(s, {}, {"run_by": u["id"], "context_files": files})
            ledger.append(self.store.ledger_path(ws), "run", {"user": u["id"], "stage": s.name, "output": target,
                                                              "output_sha256": icm.sha256_file(dest), "contract_sha256": rec["contract_sha256"],
                                                              "context_files": files})
            return self.send(200, {"stage": s.name, "wrote": f"stages/{s.name}/{target}", "context_files": files,
                                   "human_check": s.contract.human})
        finally:
            self.store.busy.pop(str(ws), None)
            lock.release()

    def approve(self, u: dict, ws: Path, s: icm.Stage, req: dict):
        if not self.can(u, "approve", s.name):
            return self.err(403, "Your role can't sign off this stage.")
        if icm.check_outputs(s, {}):
            return self.err(409, "Nothing to approve: this stage hasn't produced its outputs yet.")
        note = str(req.get("note", "")).strip()
        if not note:
            return self.err(400, "Say why you're approving (note).")
        p = ws / ".server-approvals.json"
        appr = self.approvals(ws)
        appr[s.name] = {"by": u["id"], "at": datetime.now(timezone.utc).isoformat(), "note": note[:500]}
        p.write_text(json.dumps(appr, indent=2), encoding="utf-8")
        ledger.append(self.store.ledger_path(ws), "approve", {"user": u["id"], "stage": s.name, "note": note[:500]})
        return self.send(200, {"approved": s.name})


def make_server(package: Path, config: dict, data: Path, host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    store = Store(package, data, config)
    handler = type("BoundHandler", (Handler,), {"store": store})
    return ThreadingHTTPServer((host, port), handler)


UI_HTML = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ICM workspace</title><style>
:root{--paper:#f3f6f5;--surface:#fff;--ink:#16232b;--muted:#56666e;--line:#d6dfdf;--ok:#1d7a55;--warn:#a86b10;--stop:#b42318}
@media (prefers-color-scheme:dark){:root{--paper:#0e161a;--surface:#15212a;--ink:#e4ecee;--muted:#95a6ad;--line:#26363f;--ok:#4cc38a;--warn:#e3a43c;--stop:#f07167}}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.55 ui-sans-serif,system-ui,sans-serif}
main{max-width:1100px;margin:0 auto;padding:24px 16px}h1{font-size:22px;margin:0 0 16px}button{font:inherit;cursor:pointer;border-radius:8px;padding:7px 12px;border:1px solid var(--line);background:var(--surface);color:var(--ink)}
button.primary{background:var(--ink);color:var(--paper);border-color:var(--ink)}input,textarea{font:inherit;width:100%;border:1px solid var(--line);border-radius:8px;padding:8px;background:var(--surface);color:var(--ink)}
.grid{display:grid;grid-template-columns:280px 1fr;gap:20px}@media(max-width:760px){.grid{grid-template-columns:1fr}}
.stage{display:block;width:100%;text-align:left;margin:0 0 6px;padding:10px;border-radius:10px}.stage.on{border-color:var(--ink)}
.muted{color:var(--muted);font-size:13px}.tag{font-size:12px;padding:1px 7px;border-radius:999px;border:1px solid var(--line);margin-left:6px}
.approved{color:var(--ok)}.blocked{color:var(--stop)}.stale{color:var(--warn)}pre{white-space:pre-wrap;word-break:break-word;background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:12px;font:13px/1.6 ui-monospace,monospace;max-height:420px;overflow:auto}
section{margin-bottom:22px}.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}#msg{min-height:20px}
</style></head><body><main>
<div id="login"><h1>Open the workspace</h1><p class="muted">Paste the access token you were given. It stays in this browser tab only.</p>
<div class="row"><input id="tok" type="password" placeholder="token" style="max-width:420px"><button class="primary" onclick="login()">Open</button></div><p id="lerr" class="blocked"></p></div>
<div id="app" hidden><div class="row" style="justify-content:space-between"><h1 id="title">Workspace</h1><span id="who" class="muted"></span></div>
<div class="grid"><nav id="stages"></nav><div id="detail"><p class="muted">Pick a stage.</p></div></div><p id="msg" class="muted"></p></div>
<script>
let T=sessionStorage.getItem('icm-token')||'',ME=null,CUR=null;
const api=async(p,o={})=>{const r=await fetch(p,{...o,headers:{...(o.headers||{}),Authorization:'Bearer '+T}});const j=await r.json().catch(()=>({}));if(!r.ok)throw new Error(j.error||r.status);return j};
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
async function login(){T=T||document.getElementById('tok').value.trim();try{ME=await api('/api/me');sessionStorage.setItem('icm-token',T);document.getElementById('login').hidden=true;document.getElementById('app').hidden=false;document.getElementById('who').textContent=ME.id+' · '+ME.role+' · '+ME.isolation;load()}catch(e){T='';document.getElementById('lerr').textContent='That token was not accepted.'}}
async function load(){const w=await api('/api/workspace');document.getElementById('title').textContent=(w.router.match(/^#\s+(.+)$/m)||[,'Workspace'])[1];
document.getElementById('stages').innerHTML=w.stages.map(s=>`<button class="stage ${s.name===CUR?'on':''}" onclick="open_('${s.name}')"><b>${esc(s.name)}</b><span class="tag ${s.status}">${s.status}</span>${s.stale?'<span class="tag stale">stale</span>':''}<div class="muted">${esc(s.job.replace('One job: ',''))}</div></button>`).join('');window.W=w}
async function open_(n){CUR=n;load();const s=await api('/api/stage/'+n);const meta=W.stages.find(x=>x.name===n);
let h=`<section><div class="row">${meta.can.run?`<button class="primary" onclick="run_('${n}')">Run this stage</button>`:''}${meta.can.approve?`<button onclick="approve_('${n}')">Approve</button>`:''}</div>
${s.approval?`<p class="approved">Approved by ${esc(s.approval.by)}: ${esc(s.approval.note)}</p>`:''}${meta.missing_inputs.length?`<p class="blocked">Waiting for: ${meta.missing_inputs.map(esc).join(', ')}</p>`:''}</section>
<section><h3>Contract</h3><pre>${esc(s.contract)}</pre></section><section><h3>Outputs</h3>${s.files.length?s.files.map(f=>`<button onclick="file_('${esc(f)}')">${esc(f.split('/').pop())}</button>`).join(' '):'<p class="muted">Nothing yet.</p>'}<div id="editor"></div></section>
${meta.can.chat?`<section><h3>Ask about this stage</h3><p class="muted">The model sees only this stage's contract and the files it lists.</p><textarea id="q" rows="3"></textarea><div class="row" style="margin-top:8px"><button onclick="chat_('${n}')">Ask</button></div><pre id="a" hidden></pre></section>`:''}`;
document.getElementById('detail').innerHTML=h}
async function file_(p){const f=await api('/api/file?path='+encodeURIComponent(p));document.getElementById('editor').innerHTML=`<p class="muted">${esc(p)}</p>`+(f.editable?`<textarea id="ed" rows="14">${esc(f.content)}</textarea><div class="row" style="margin-top:8px"><button class="primary" onclick="save_('${esc(p)}')">Save</button></div>`:`<pre>${esc(f.content)}</pre>`)}
async function save_(p){await api('/api/file?path='+encodeURIComponent(p),{method:'PUT',body:document.getElementById('ed').value});say('Saved. Later stages that read this are now stale.');load()}
async function run_(n){say('Running '+n+'…');try{const r=await api('/api/stage/'+n+'/run',{method:'POST',body:'{}'});say('Wrote '+r.wrote+' using '+r.context_files.length+' files.');open_(n)}catch(e){say(e.message)}}
async function approve_(n){const note=prompt('Why are you approving this stage?');if(!note)return;try{await api('/api/stage/'+n+'/approve',{method:'POST',body:JSON.stringify({note})});say('Approved.');open_(n)}catch(e){say(e.message)}}
async function chat_(n){const a=document.getElementById('a');a.hidden=false;a.textContent='…';try{const r=await api('/api/chat',{method:'POST',body:JSON.stringify({stage:n,message:document.getElementById('q').value})});a.textContent=r.reply}catch(e){a.textContent=e.message}}
function say(t){document.getElementById('msg').textContent=t}
if(T)login();
</script></main></body></html>"""


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "new-token":
        t = secrets.token_urlsafe(32)
        print(f"token (give this to the person, once):  {t}\ntoken_sha256 (put this in deploy.json): {hash_token(t)}")
        return 0
    ap = argparse.ArgumentParser()
    ap.add_argument("package", type=Path)
    ap.add_argument("--config", type=Path, required=True)
    ap.add_argument("--data", type=Path, default=Path("icm-data"))
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    cfg = json.loads(a.config.read_text(encoding="utf-8"))
    if not cfg.get("users") or any("<" in u.get("token_sha256", "<") for u in cfg["users"]):
        print("Add at least one user with a real token_sha256 (run: icm_serve.py new-token).", file=sys.stderr)
        return 1
    if a.host not in ("127.0.0.1", "localhost", "::1"):
        print("WARNING: listening beyond this machine. Put it behind HTTPS (a reverse proxy) before sharing tokens.", file=sys.stderr)
    srv = make_server(a.package, cfg, a.data, a.host, a.port)
    print(f"Serving {a.package.name} for {len(cfg['users'])} user(s) at http://{a.host}:{a.port}  (isolation: {cfg.get('isolation', 'per-user')})", file=sys.stderr)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
