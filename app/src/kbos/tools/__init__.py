"""Tool registry. Three gates before any tool runs (enforced in `ToolRegistry.check`, not in prompts):
1. the persona's `allowed_tools`, 2. `factory/config/policies/permissions.yaml`, 3. the privacy level (network tools).

A tool is `async fn(svc, args, ctx) -> dict` returning:
  summary  — one line for the dashboard ("Found 4 passages in your notes")
  content  — what the model sees as the observation
  evidence — optional list of {kind, title, location, date, passage} (numbered S# by the turn loop)
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

import yaml

from ..paths import POLICIES_DIR

ToolFn = Callable[[Any, dict, Any], Awaitable[dict]]


@dataclass
class Tool:
    name: str
    description: str
    args: dict[str, str]                 # arg name -> short description (shown to the model)
    fn: ToolFn
    requires_approval: bool = False
    network: bool = False
    personal_data: bool = False          # reads/writes the owner's stored data → unavailable in public mode
    approval_if: Callable[[dict], bool] | None = None   # per-call approval (e.g. HTTP POST yes, GET no)


COMPUTER_LEVELS = {"read": 0, "commands": 1, "full": 2}


@dataclass
class ToolRegistry:
    tools: dict[str, Tool] = field(default_factory=dict)
    privacy_level: str = "hybrid"
    public: bool = False
    settings: Any = None                 # for connectors and the [computer] access level (both can change while running)
    perms: dict = field(default_factory=dict)
    services: Any = None                 # for grants (M65), read lazily: building the registry never opens a database

    def add(self, tool: Tool) -> None:
        self.tools[tool.name] = tool

    def refresh_plugins(self) -> None:
        """Hot-reload app/plugins/ (changed or newly enabled plugins appear without a restart)."""
        from .plugins import plugin_tools
        for name in [n for n, t in self.tools.items() if getattr(t, "plugin", False)]:
            del self.tools[name]
        for t in plugin_tools():
            t.plugin = True
            self.tools[t.name] = t

    def refresh_connectors(self) -> None:
        """Connector tools from their cached tool lists (connectors/): added, removed or switched off without a restart."""
        if self.settings is None:
            return
        from ..connectors import tools as connector_tools
        for name in [n for n, t in self.tools.items() if getattr(t, "connector", None)]:
            del self.tools[name]
        for t in connector_tools(self.settings, self.perms):
            self.tools[t.name] = t

    def _allows(self, name: str, allowed: list[str]) -> bool:
        # "plugins" / "connectors" in a persona's allowed_tools = every enabled plugin / connector tool; "<prefix>_*" = a family
        t = self.tools.get(name)
        if name == "find_tools" and allowed:                           # code mode (M51): any agent with tools can look one up
            return True
        if name == "run_tool_script" and "run_code" in allowed:        # …and one that may run code may script its tools
            return True
        return (name in allowed or ("plugins" in allowed and getattr(t, "plugin", False))
                or ("connectors" in allowed and bool(getattr(t, "connector", None)))
                or any(a.endswith("*") and name.startswith(a[:-1]) for a in allowed))

    def access(self, run_id: str | None = None) -> str:
        """The computer level in force: your standing [computer] access, raised by an open grant (runtime/grants.py)."""
        if self.settings is None:
            return "read"
        if self.services is None or self.public:             # public mode stores nothing, so nothing was granted
            return self.settings.computer.access
        from ..runtime.grants import effective
        return effective(self.services.db.conn, self.settings, run_id)

    def computer_ok(self, t: Tool, run_id: str | None = None) -> bool:
        level = getattr(t, "computer_level", None)
        if level is None:
            return True
        return COMPUTER_LEVELS.get(self.access(run_id), 0) >= COMPUTER_LEVELS[level]

    def needs_approval(self, name: str, args: dict) -> bool:
        t = self.tools[name]
        return t.requires_approval or bool(t.approval_if and t.approval_if(args))

    def check(self, name: str, allowed: list[str], run_id: str | None = None) -> tuple[bool, str]:
        if name not in self.tools and ("connectors" in allowed or any(a.endswith("*") for a in allowed)):
            self.refresh_connectors()
        if name not in self.tools:
            return False, f"unknown tool '{name}'"
        if not self._allows(name, allowed):
            return False, f"tool '{name}' is not allowed for this agent"
        if not self.computer_ok(self.tools[name], run_id):
            return False, (f"tool '{name}' needs [computer] access = \"{self.tools[name].computer_level}\" "
                           f"(it is \"{self.access(run_id)}\"; the owner can grant it for one job: `kbos grant computer "
                           f"{self.tools[name].computer_level} --job \"…\"`)")
        if self.tools[name].network and self.privacy_level == "local":
            return False, f"tool '{name}' needs the network and privacy level is 'local'"
        if self.tools[name].personal_data and self.public:
            return False, f"tool '{name}' uses stored personal data, which public mode doesn't have"
        return True, ""

    def usable(self, t: Tool) -> bool:
        return (not (t.network and self.privacy_level == "local") and not (t.personal_data and self.public)
                and self.computer_ok(t))

    def describe(self, allowed: list[str]) -> str:
        if "plugins" in allowed:
            self.refresh_plugins()
            allowed = [a for a in allowed if a != "plugins"] + [n for n, t in self.tools.items() if getattr(t, "plugin", False)]
        if "connectors" in allowed or any(a.endswith("*") for a in allowed):
            self.refresh_connectors()
            allowed = list(dict.fromkeys([a for a in allowed if a != "connectors" and not a.endswith("*")]
                                         + [n for n in self.tools if self._allows(n, allowed) and n not in allowed]))
        lines = []
        for name in allowed:
            t = self.tools.get(name)
            if t and self.usable(t):
                args = ", ".join(f"{k}: {v}" for k, v in t.args.items())
                gate = " [needs the user's approval]" if t.requires_approval else " [writes need approval]" if t.approval_if else ""
                lines.append(f"- {t.name}({args}) — {t.description}{gate}")
        return "\n".join(lines) or "(no tools — reply with a final answer)"


def _load_permissions() -> dict:
    path = POLICIES_DIR / "permissions.yaml"
    if path.exists():
        return (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("tools", {})
    return {}


# ---------------- built-in tools ----------------

async def _kb_search(svc, args, ctx) -> dict:
    hits = svc.knowledge.search(str(args.get("query", "")), limit=int(args.get("limit", 5)))
    ev = [{"kind": "reference" if h.collection == "reference" else "note", "title": h.title, "location": h.location,
           "date": h.ts, "collection": h.collection,
           "passage": ("[REFERENCE MATERIAL, not the user's project] " if h.collection == "reference" else "")
           + (f"{h.heading}: " if h.heading else "") + h.text[:1200]} for h in hits]
    return {"summary": f"Found {len(ev)} passages in your notes", "evidence": ev,
            "content": "" if ev else "No matching passages in the knowledge base."}


async def _web_search(svc, args, ctx) -> dict:
    from .web_search import web_search
    res = await web_search(svc.settings, str(args.get("query", "")), n=int(args.get("limit", 5)), transport=svc.transport)
    ev = [{"kind": "web", "title": r["title"], "location": r["url"], "date": r.get("date", ""), "passage": r["snippet"]}
          for r in res if r.get("snippet")]
    return {"summary": f"Web: {len(ev)} results", "evidence": ev, "content": "" if ev else "No web results."}


async def _fetch_url(svc, args, ctx) -> dict:
    from .web_search import fetch_page
    page = await fetch_page(svc.settings, str(args.get("url", "")), transport=svc.transport)
    return {"summary": f"Read {page['title'][:60]}", "evidence": [
        {"kind": "web", "title": page["title"], "location": page["url"], "date": "", "passage": page["text"][:2500]}], "content": ""}


async def _recall_memory(svc, args, ctx) -> dict:
    p = svc.memory.recall(str(args.get("query", "")), profile="answer")
    return {"summary": f"Recalled {len(p.ids)} memories", "content": p.text or "(nothing relevant remembered)"}


async def _calendar_list(svc, args, ctx) -> dict:
    from .calendar import list_events
    evs = await list_events(svc, args.get("date"))
    lines = [f"{e['start']} – {e['end']}  {e['title']}" + (f" @ {e['location']}" if e.get("location") else "") for e in evs]
    return {"summary": f"{len(evs)} calendar events", "content": "\n".join(lines) or "No events."}


async def _calendar_create(svc, args, ctx) -> dict:
    from .calendar import create_event
    ev = await create_event(svc, title=args["title"], start=args["start"], end=args.get("end"),
                            location=args.get("location", ""), notes=args.get("notes", ""))
    return {"summary": f"Created event: {ev['title']} ({ev['start']})", "content": json.dumps(ev)}


async def _board_add(svc, args, ctx) -> dict:
    """AI → AI / AI → human handoff: a follow-up card on the shared board. Lands in Inbox for you to start, unless
    [board] agents_may_dispatch lets an agent-assigned card go straight to Next."""
    board = svc.board
    me = board.person(ctx.persona.name) or board.owner()
    to = (args.get("assignee") or "").strip() or None
    target = board.person(to) if to else None
    if to and not target:
        return {"summary": f"No person or agent named {to!r}", "content": ", ".join(p["name"] for p in board.people())}
    go = bool(svc.settings.board.agents_may_dispatch and target and target["kind"] == "agent")
    run = (ctx.run or {}).get("id")
    card = board.add(args["title"], brief=(args.get("brief") or "") + (f"\n\n(From run {run})" if run else ""),
                     done_when=args.get("done_when", ""), assignee=to, by=me["name"],
                     labels=["agent-ready"] if target and target["kind"] == "agent" else [], status="next" if go else "inbox")
    return {"summary": f"Added card {card['id']} to {card['status'].capitalize()}: {card['title']}", "content": json.dumps(
        {k: card[k] for k in ("id", "title", "status", "assignee", "labels")})}


async def _run_code(svc, args, ctx) -> dict:
    from .sandbox import run_code
    res = await run_code(svc, str(args.get("code", "")), int(args.get("timeout", 10)))
    return {"summary": f"Ran code (exit {res['exit_code']})",
            "content": f"exit_code={res['exit_code']}\nstdout:\n{res['stdout']}\nstderr:\n{res['stderr']}"}


async def _html_artifact(svc, args, ctx) -> dict:
    from .html_artifact import save_html_artifact
    art = save_html_artifact(svc, ctx, str(args.get("title", "Untitled")), str(args.get("html", "")))
    return {"summary": f"Created HTML artifact: {art['title']}", "content": f"Saved as artifact {art['id']}.", "artifact": art}


def _actions(name: str):
    async def call(svc, args, ctx):
        from . import actions
        return await getattr(actions, name)(svc, args, ctx)
    return call


def _actions_check(name: str):
    def check(args: dict) -> bool:
        from . import actions
        return getattr(actions, name)(args)
    return check


def _codemode(name: str):
    async def call(svc, args, ctx):
        from . import codemode
        return await getattr(codemode, name)(svc, args, ctx)
    return call


def _alphaxiv(name: str):
    async def call(svc, args, ctx):
        from . import alphaxiv
        return await getattr(alphaxiv, name)(svc, args, ctx)
    return call


def build_registry(svc) -> ToolRegistry:
    perms = _load_permissions()
    reg = ToolRegistry(privacy_level=svc.settings.privacy.level, public=svc.settings.public, settings=svc.settings, perms=perms,
                       services=svc)
    specs = [
        Tool("kb_search", "search the user's notes, PDFs and Notion pages", {"query": "keywords"}, _kb_search, personal_data=True),
        Tool("recall_memory", "recall what is known about the user", {"query": "topic"}, _recall_memory, personal_data=True),
        Tool("web_search", "search the web", {"query": "search terms"}, _web_search, network=True),
        Tool("fetch_url", "read a web page found via web_search", {"url": "https URL"}, _fetch_url, network=True),
        Tool("calendar_list", "list calendar events for a day", {"date": "YYYY-MM-DD (default today)"}, _calendar_list,
             personal_data=True),
        Tool("calendar_create", "create a calendar event", {"title": "text", "start": "ISO datetime", "end": "ISO datetime",
                                                             "location": "optional"}, _calendar_create, personal_data=True),
        Tool("board_add", "hand a follow-up to another agent or a person: a card on the shared board (lands in Inbox)",
             {"title": "short imperative", "brief": "what to do and why; bullets = questions, 'Constraints:' then bullets",
              "done_when": "testable done-state", "assignee": "optional person or agent name"}, _board_add, personal_data=True),
        Tool("run_code", "run Python in an isolated sandbox (no internet)", {"code": "python source"}, _run_code),
        Tool("find_tools", "find the tools for a need (connectors, plugins and more not listed here): returns exact signatures",
             {"query": "what you need to do, e.g. 'read a google sheet'"}, _codemode("find_tools")),
        Tool("run_tool_script", "run a short Python script in the sandbox that calls tools as kbos.<tool>(arg=value); only "
             "what it prints comes back. Use it to call several tools or filter big results without filling your context. "
             "Tools needing approval can't be called from it", {"code": "python source"}, _codemode("run_tool_script")),
        Tool("html_artifact", "save ONE self-contained HTML page (presentation/demo)", {"title": "text", "html": "full HTML document"},
             _html_artifact),
        # action tools (tools/actions.py): files live in this run's workspace data/runs/<id>/files/
        Tool("http_request", "call an HTTP API (public hosts only)", {"method": "GET|POST|PUT|PATCH|DELETE", "url": "https URL",
             "headers": "optional object", "json": "optional JSON body"}, _actions("http_request"), network=True,
             approval_if=_actions_check("http_needs_approval")),
        Tool("sheet_read", "read a CSV or Excel file from the run workspace", {"path": "file name", "sheet": "optional",
             "max_rows": "optional"}, _actions("sheet_read")),
        Tool("sheet_write", "write rows to a CSV or Excel (.xlsx) file in the run workspace", {"path": "file name",
             "rows": "list of lists", "append": "optional bool", "sheet": "optional"}, _actions("sheet_write")),
        Tool("record_debt", "write down a shortcut you took on purpose: what you skipped and what paying it back means",
             {"note": "the shortcut and the proper fix", "path": "optional file it lives in"}, _actions("record_debt")),
        Tool("find_symbol", "find a function, class, file or table by name in the project's code graph: file:line and how many places use it",
             {"name": "the symbol name", "graph": "optional graph name (default: the newest)"}, _actions("find_symbol")),
        Tool("write_output", "save a deliverable file (markdown, text, JSON, CSV) for the user in the run's Files",
             {"path": "relative file name, e.g. posts/01-intro.md", "content": "the whole file"}, _actions("write_output")),
        Tool("sqlite_query", "query a SQLite database in the run workspace (default work.sqlite)", {"sql": "one statement",
             "params": "optional list", "db": "optional file name"}, _actions("sqlite_query"),
             approval_if=_actions_check("sqlite_needs_approval")),
        # alphaXiv research corpus (tools/alphaxiv.py; needs ALPHAXIV_API_KEY in .env)
        Tool("paper_search", "find 5-15 research papers on a topic (alphaXiv)", {"question": "what papers you want",
             "keywords": "3-4 terms", "published_after": "optional YYYY-MM-DD"}, _alphaxiv("paper_search"), network=True),
        Tool("paper_read", "read a paper's summary report, or its full text (alphaXiv)", {"url": "arXiv or alphaXiv URL",
             "full_text": "optional bool"}, _alphaxiv("paper_read"), network=True),
        Tool("paper_ask", "get the pages of one paper that answer your questions, with page numbers (alphaXiv)",
             {"paper": "arXiv id, URL or title", "queries": "list of questions (batch them)"}, _alphaxiv("paper_ask"), network=True),
        Tool("paper_code", "read files from a paper's GitHub repository (alphaXiv)", {"github_url": "repo URL",
             "path": "file or folder ('/' = tree)"}, _alphaxiv("paper_code"), network=True),
        Tool("researcher_lookup", "profiles of researchers by name, or find researchers on a topic (alphaXiv)",
             {"researchers": "optional list of names", "topic": "optional subject"}, _alphaxiv("researcher_lookup"), network=True),
        Tool("paper_save", "save papers to the user's alphaXiv library", {"papers": "list of arXiv ids or URLs",
             "folder_id": "optional (default: Want to read)"}, _alphaxiv("paper_save"), requires_approval=True, network=True),
    ]
    from ..computer.actions import computer_tools
    specs += computer_tools()            # gated by [computer] access at call time (ToolRegistry.computer_ok)
    for t in specs:
        p = perms.get(t.name, {})
        t.requires_approval = bool(p.get("requires_approval", t.requires_approval))
        t.network = bool(p.get("network", t.network))
        reg.add(t)
    try:
        reg.refresh_plugins()
    except Exception:  # noqa: BLE001 - plugins are optional; a broken one is reported by `kbos plugins`
        pass
    try:
        reg.refresh_connectors()
    except Exception:  # noqa: BLE001 - a broken connector is reported by `kbos connect list`
        pass
    return reg
