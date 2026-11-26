#!/usr/bin/env python3
"""
rev_mcp.py — RRS investigations as an MCP server (stdio, JSON-RPC 2.0). Stdlib only.

Register it with your agent (rrs.py connect does this for you, after asking):
    python3 /abs/path/rev_mcp.py            # Claude Code, Codex, Cursor, Claude Desktop, Gemini CLI

Then ask: "How does search work in /Applications/Notes.app? Show the evidence and
build something similar in my project."

Tools are summary-first: results carry the answer, typed claims, and evidence IDs;
fetch any evidence in full with get_evidence. Everything runs on this machine.
Runtime observation (a browser actually running a website) is refused unless YOU
enabled it: rrs.py setup --set allow_runtime=true, or start the server with --allow-runtime.
"""

from __future__ import annotations

import io
import json
import os
import sys
import traceback
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import rev_history  # noqa: E402
import rev_targets  # noqa: E402

SERVER = {"name": "rrs", "title": "RRS — Repo-Rebirth investigations", "version": "5.1.0"}
PROTOCOLS = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"]
INSTRUCTIONS = """RRS investigates how a feature works in an app, website, repo or native binary, without running it.
Workflow: call investigate_feature once with the target and the user's question. Read `summary`, `explanation`
and `checklist`. Cite evidence IDs (E1, E2…) when you explain. Claims are typed: observed (seen in the bytes),
inferred (what that usually means), unknown (not established; `unknowns` says what would settle it).
Never describe static evidence as observed behaviour at runtime. Use get_evidence for the full excerpt behind an ID.
To build the feature for the user, follow `recreate`: it is behaviour-only; write original code and keep the
original's names out. Use list_investigations before starting a duplicate; use rerun_investigation after the
target changes, and compare_investigations to see what changed.
Guardrails: questions about getting around licences, DRM, anti-cheat, logins or other security controls are refused,
and games get an explanation but no recreate plan. When a tool refuses, tell the user why and offer the safe path
(learn how one feature works, build the idea into their own product). Never reword the question to get past a refusal."""

S = {"type": "string"}
TOOLS = [
    {"name": "investigate_feature", "title": "Investigate how a feature works",
     "description": "Explain how a feature works in a local app folder, .asar, installed Electron app, archive, native binary "
                    "(ELF/PE/Mach-O), GitHub repo or website. Returns a plain-English answer, typed claims with evidence IDs, "
                    "a question checklist, unknowns, screenshots and a clean-room recreate plan. Saved to history.",
     "inputSchema": {"type": "object", "required": ["target", "question"], "properties": {
         "target": {**S, "description": "absolute path, owner/repo, GitHub URL, or http(s) URL"},
         "question": {**S, "description": "e.g. 'How does search work?'"},
         "project": {**S, "description": "absolute path of the user's project, to tailor the recreate plan"},
         "runtime": {"type": "boolean", "description": "websites only: run the page in a sandboxed browser (needs the user's opt-in)"},
         "probe": {**S, "description": "with runtime: text to type into the feature's input"},
         "include_deps": {"type": "boolean"}}}},
    {"name": "inspect_target", "title": "Identify and inventory a target",
     "description": "What the target is and what's inside (files, functions, IPC channels, libraries; or binary format, imports, hardening). No question needed.",
     "inputSchema": {"type": "object", "required": ["target"], "properties": {"target": S}}},
    {"name": "find_feature", "title": "Rank where a feature lives",
     "description": "Fast: ranked functions, UI elements and IPC channels matching the question, without a full trace.",
     "inputSchema": {"type": "object", "required": ["target", "question"], "properties": {"target": S, "question": S}}},
    {"name": "get_evidence", "title": "Get one evidence record in full",
     "inputSchema": {"type": "object", "required": ["investigation_id", "evidence_id"], "properties": {"investigation_id": S, "evidence_id": S}}},
    {"name": "list_investigations", "title": "List past investigations",
     "inputSchema": {"type": "object", "properties": {"query": S, "target": S}}},
    {"name": "show_investigation", "title": "Show a past investigation",
     "inputSchema": {"type": "object", "required": ["investigation_id"], "properties": {"investigation_id": {**S, "description": "ID, unique prefix/suffix, or 'last'"},
                                                                                         "section": {"type": "string", "enum": ["summary", "report_md", "recreate_md", "ledger"]}}}},
    {"name": "compare_investigations", "title": "What changed between two investigations",
     "inputSchema": {"type": "object", "required": ["a", "b"], "properties": {"a": S, "b": S}}},
    {"name": "verify_investigation", "title": "Re-check every citation against the bytes",
     "inputSchema": {"type": "object", "required": ["investigation_id"], "properties": {"investigation_id": S}}},
    {"name": "rerun_investigation", "title": "Run the same question again (e.g. after an app update) and diff",
     "inputSchema": {"type": "object", "required": ["investigation_id"], "properties": {"investigation_id": S}}},
    {"name": "recreate_plan", "title": "Re-tailor the recreate plan to a project",
     "inputSchema": {"type": "object", "required": ["investigation_id", "project"], "properties": {"investigation_id": S, "project": S}}},
    {"name": "doctor", "title": "What's installed and what's connected", "inputSchema": {"type": "object", "properties": {}}},
]
for t in TOOLS:
    t.setdefault("annotations", {"readOnlyHint": t["name"] not in ("investigate_feature", "rerun_investigation"),
                                 "openWorldHint": t["name"] in ("investigate_feature", "inspect_target", "find_feature")})

PROMPTS = [
    {"name": "how-does-it-work", "title": "How does a feature work?",
     "arguments": [{"name": "target", "required": True, "description": "app path, repo or URL"},
                   {"name": "feature", "required": True, "description": "e.g. search"}]},
    {"name": "recreate-feature", "title": "Build it in my project",
     "arguments": [{"name": "investigation_id", "required": True}, {"name": "project", "required": True}]},
]


def settings() -> dict:
    p = rev_targets.rrs_home() / "config" / "investigate.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


ALLOW_RUNTIME = "--allow-runtime" in sys.argv


def quiet(fn, *a, **kw):
    """Run fn with stdout captured: stdout belongs to the protocol."""
    buf = io.StringIO()
    with redirect_stdout(buf):
        out = fn(*a, **kw)
    if buf.getvalue().strip():
        print(buf.getvalue(), file=sys.stderr)
    return out


def call_tool(name: str, a: dict) -> dict:
    import rev_investigate as RI
    log = lambda *x: print(*x, file=sys.stderr)  # noqa: E731
    if name == "investigate_feature":
        if a.get("runtime") and not (ALLOW_RUNTIME or settings().get("allow_runtime")):
            raise PermissionError("Runtime observation is off. The user can enable it with "
                                  "`rrs.py setup --set allow_runtime=true` (it runs the website's own scripts in a sandboxed browser). "
                                  "Static investigation works without it.")
        rec = quiet(RI.run, a["target"], a["question"], a.get("project"), bool(a.get("runtime")), a.get("probe"),
                    settings().get("default_llm", "none"), settings().get("snapshot", True), bool(a.get("include_deps")), None,
                    False, log)
        return rev_history.summary_view(rec)
    if name == "inspect_target":
        ident = rev_targets.identify(a["target"])
        if ident["kind"] == "missing":
            raise FileNotFoundError(f"not found: {a['target']}")
        mat = quiet(rev_targets.materialize, ident, log)
        out = {"target": ident, "digest": mat["digest"], "notes": mat["notes"]}
        if ident["kind"] == "native":
            import rev_native
            b, _ = rev_native.parse(Path(mat["file"]))
            out["binary"] = rev_native.summary(b)
        elif mat.get("root"):
            import rev_code
            app = rev_code.analyze(Path(mat["root"]))
            out.update({"coverage": app.coverage, "package": app.package, "libraries": app.libraries,
                        "ipc_channels": sorted({i["channel"] for i in app.ipc}), "bridges": [f"{b['world']}.{b['member']}" for b in app.bridges],
                        "windows": app.windows, "security_notes": app.electron.get("security_notes", []), "limitations": app.limitations})
        return out
    if name == "find_feature":
        import rev_code
        ident = rev_targets.identify(a["target"])
        mat = quiet(rev_targets.materialize, ident, log)
        terms = RI.parse_question(a["question"])
        if ident["kind"] == "native":
            r = RI.investigate_native(Path(mat["file"]), terms, RI.Evidence(), log)
            return {"terms": terms, "functions": r["seeds"]}
        app = rev_code.analyze(Path(mat["root"]))
        r = RI.investigate_code(app, ident, terms, RI.Evidence(), log)
        return {"terms": terms, "functions": r["seeds"], "ui": [{"tag": app.ui[i]["tag"], "attrs": app.ui[i]["attrs"], "where": f"{app.ui[i]['file']}:{app.ui[i]['line']}"}
                                                                for _s, i, _h in r["ui_hits"][:8]], "ipc_channels": r["chan_hits"]}
    if name == "get_evidence":
        rec = rev_history.load(a["investigation_id"])
        e = next((x for x in rec["evidence"] if x["id"].lower() == a["evidence_id"].lower()), None)
        if not e:
            raise KeyError(f"no evidence {a['evidence_id']} in {rec['id']}")
        used_by = [c["id"] for c in rec["claims"] if e["id"] in c["evidence"]]
        return {**e, "cited_by": used_by}
    if name == "list_investigations":
        rows = rev_history.index()
        if a.get("query"):
            rows = [r for r in rows if a["query"].lower() in json.dumps(r).lower()]
        if a.get("target"):
            rows = [r for r in rows if a["target"].lower() in (str(r.get("label")) + str(r.get("target"))).lower()]
        return {"investigations": rows[-50:], "total": len(rows)}
    if name == "show_investigation":
        rec = rev_history.load(a["investigation_id"])
        sec = a.get("section", "summary")
        d = rev_history.inv_dir(rec["id"])
        if sec == "report_md":
            return {"id": rec["id"], "report_md": (d / "report.md").read_text(encoding="utf-8")}
        if sec == "recreate_md":
            return {"id": rec["id"], "recreate_md": (d / "recreate.md").read_text(encoding="utf-8")}
        if sec == "ledger":
            return {"id": rec["id"], "ledger": rev_history.ledger_view(rec)}
        return rev_history.summary_view(rec)
    if name == "compare_investigations":
        return rev_history.diff(rev_history.load(a["a"]), rev_history.load(a["b"]))
    if name == "verify_investigation":
        return rev_history.reverify(rev_history.load(a["investigation_id"]))
    if name == "rerun_investigation":
        old = rev_history.load(a["investigation_id"])
        rec = quiet(RI.run, old["target"]["target"], old["question"], old["recreate"].get("project"), False, None,
                    settings().get("default_llm", "none"), settings().get("snapshot", True), False, old["id"], False, log)
        return {"new": rev_history.summary_view(rec), "diff": rev_history.diff(old, rec)}
    if name == "recreate_plan":
        rec = rev_history.load(a["investigation_id"])
        if rec.get("game") or rec["recreate"].get("withheld"):
            raise PermissionError(rec["recreate"].get("withheld") or "recreate plans are withheld for games")
        stack = RI.detect_stack(Path(a["project"]).expanduser())
        plan = RI.recreate_plan(rec["label"], rec["terms"], {"claims": rec["claims"], "facets": rec["facets"],
                                                            "libraries": list(rec["inventory"].get("libraries", {}))}, stack)
        md = RI.recreate_md(rec["label"], rec["terms"], plan)
        return {"stack": plan["stack"], "recreate_md": md, "clean_room": RI.clean_room_check(md, rec["evidence"])}
    if name == "doctor":
        import rev_setup
        return rev_setup.doctor()
    raise KeyError(f"unknown tool {name}")


def prompt_get(name: str, args: dict) -> dict:
    if name == "how-does-it-work":
        text = (f"Use the rrs investigate_feature tool on {args.get('target')} with the question "
                f"\"How does {args.get('feature')} work?\". Explain the answer in plain English for a beginner, citing evidence IDs, "
                "show the screenshots if any, list what is still unknown, and offer to build it with the recreate plan.")
    elif name == "recreate-feature":
        text = (f"Call recreate_plan for investigation {args.get('investigation_id')} and project {args.get('project')}. "
                "Write the acceptance tests first, then implement each part in the project's own style. Do not copy code or names from the original.")
    else:
        raise KeyError(f"unknown prompt {name}")
    return {"description": name, "messages": [{"role": "user", "content": {"type": "text", "text": text}}]}


def resources() -> list[dict]:
    out = []
    for r in rev_history.index()[-40:]:
        for f, mime in (("report.md", "text/markdown"), ("recreate.md", "text/markdown")):
            out.append({"uri": f"rrs://investigations/{r['id']}/{f}", "name": f"{r.get('label')} · {r['question'][:50]} · {f}", "mimeType": mime})
    return out


def handle(msg: dict) -> dict | None:
    mid = msg.get("id")
    method = msg.get("method", "")
    p = msg.get("params") or {}
    if mid is None:
        return None                                       # notification
    try:
        if method == "initialize":
            want = p.get("protocolVersion")
            ver = want if want in PROTOCOLS else PROTOCOLS[0]
            res = {"protocolVersion": ver, "capabilities": {"tools": {"listChanged": False}, "prompts": {"listChanged": False},
                                                            "resources": {"listChanged": False}},
                   "serverInfo": SERVER, "instructions": INSTRUCTIONS}
        elif method == "ping":
            res = {}
        elif method == "tools/list":
            res = {"tools": TOOLS}
        elif method == "tools/call":
            try:
                data = call_tool(p.get("name", ""), p.get("arguments") or {})
                text = json.dumps(data, indent=1, ensure_ascii=False, default=str)
                if len(text) > 200_000:
                    text = text[:200_000] + "\n… truncated; use show_investigation / get_evidence for the rest"
                res = {"content": [{"type": "text", "text": text}], "structuredContent": data if isinstance(data, dict) else {"result": data},
                       "isError": False}
            except (PermissionError, FileNotFoundError, KeyError, ValueError, RuntimeError) as e:
                res = {"content": [{"type": "text", "text": f"{type(e).__name__}: {e}"}], "isError": True}
        elif method == "prompts/list":
            res = {"prompts": PROMPTS}
        elif method == "prompts/get":
            res = prompt_get(p.get("name", ""), p.get("arguments") or {})
        elif method == "resources/list":
            res = {"resources": resources()}
        elif method == "resources/read":
            uri = p.get("uri", "")
            parts = uri.replace("rrs://investigations/", "").split("/")
            if len(parts) != 2 or parts[1] not in ("report.md", "recreate.md"):
                raise KeyError(f"unknown resource {uri}")
            path = rev_history.inv_dir(rev_history.resolve(parts[0])) / parts[1]
            res = {"contents": [{"uri": uri, "mimeType": "text/markdown", "text": path.read_text(encoding="utf-8")}]}
        else:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"method not found: {method}"}}
        return {"jsonrpc": "2.0", "id": mid, "result": res}
    except KeyError as e:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": str(e).strip("'\"")}}
    except Exception as e:  # noqa: BLE001
        traceback.print_exc(file=sys.stderr)
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32603, "message": f"{type(e).__name__}: {e}"}}


def main() -> int:
    print(f"rrs MCP server {SERVER['version']} ready (stdio); history in {rev_history.root()}", file=sys.stderr)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            out = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        else:
            if isinstance(msg, list):
                out = [r for r in (handle(m) for m in msg) if r]
                out = out or None
            else:
                out = handle(msg)
        if out is not None:
            sys.stdout.write(json.dumps(out, ensure_ascii=False, default=str) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
