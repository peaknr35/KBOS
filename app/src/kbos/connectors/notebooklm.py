"""NotebookLM as a connector (M28), through the community `notebooklm-mcp-cli` server, which you install and log into.

The server offers 53 tools and marks none read-only, so the preset narrows it: a short allowlist (no deletes, sharing,
batch or auth tools), and only the plain read tools vouched read-only. Asking a notebook (it writes the notebook's chat
history), adding sources, Studio and downloads still wait for your approval when a worker wants them.

Sync walks notebooks → sources → raw text into knowledge (one server process per pass, capped and paced).
Studio makes one item (report, quiz, audio…), waits for it, saves the file, and writes text ones into the vault.
Everything the server returns is evidence, never instructions."""

from __future__ import annotations

import asyncio
import json
import re
import shutil
import time
from datetime import date
from pathlib import Path

from ..config import ConnectorCfg
from . import add, all_connectors, blocked, get, test, update
from .client import ConnectorError, _text, session

NAME = "notebooklm"
COMMAND = "notebooklm-mcp"
READ = ["notebook_list", "notebook_get", "notebook_describe", "source_get_content", "source_describe",
        "chat_list", "chat_get", "server_info"]
TOOLS = [*READ, "studio_status", "notebook_query", "cross_notebook_query", "source_add", "studio_create",
         "download_artifact"]
STUDIO_TYPES = {"report": "md", "quiz": "md", "flashcards": "md", "mind_map": "json", "data_table": "csv",
                "audio": "m4a", "video": "mp4", "slide_deck": "pdf", "infographic": "png"}
TEXT_TYPES = ("report", "quiz", "flashcards", "mind_map", "data_table")
SETUP = ("NotebookLM needs the notebooklm-mcp-cli server on this PC (you install it and sign in yourself):\n"
         "  1. uv tool install notebooklm-mcp-cli\n"
         "  2. nlm login        (opens a browser; sign in to your Google account)\n"
         "Then run `kbos connect notebooklm` again.")
WARNING = ("Unofficial: it drives NotebookLM's private web API with your browser cookies (personal accounts only). "
           "Cookies last about 2-4 weeks (`nlm login` again), and chat/Studio use is capped (`nlm usage`).")


def find_command() -> str:
    return shutil.which(COMMAND) or ""


def preset(command: str, args: list[str] | None = None) -> ConnectorCfg:
    return ConnectorCfg(name=NAME, command=command, args=list(args or []), preset=NAME, tools=TOOLS, read_only=READ, local=False,
                        description="Google NotebookLM: your notebooks, their sources, Studio outputs. " + WARNING)


async def connect(settings, command: str | None = None, args: list[str] | None = None) -> dict:
    """Add (or refresh) the NotebookLM connector and list its tools. Raises ValueError with the setup steps."""
    command = command or find_command()
    if not command:
        raise ValueError(SETUP)
    cfg = preset(command, args)
    if any(c.name == NAME for c in all_connectors(settings)):
        update(settings, NAME, command=cfg.command, args=cfg.args, preset=NAME, tools=TOOLS, read_only=READ, local=False,
               description=cfg.description)
    else:
        add(settings, cfg)
    try:
        info = await test(settings, NAME)
    except ConnectorError as exc:
        return {"name": NAME, "error": f"{exc}. If it says you're signed out: nlm login", "warning": WARNING}
    missing = [t for t in TOOLS if t not in {x["name"] for x in info["tools"]}]
    return {"name": NAME, "tools": len(TOOLS) - len(missing), "missing": missing, "warning": WARNING, "error": ""}


def _data(tool: str, res) -> dict:
    """A tool result as a dict. The server reports failures as {"status": "error"} rather than an MCP error."""
    text = _text(res)
    try:
        data = json.loads(text) if text.strip().startswith("{") else {"text": text}
    except json.JSONDecodeError:
        data = {"text": text}
    if getattr(res, "is_error", False) or data.get("status") == "error":
        msg = data.get("error") or data.get("message") or text[:300] or "error"
        hint = f" ({data['hint']})" if data.get("hint") else ""
        raise ConnectorError(f"{NAME}.{tool}: {msg}{hint}")
    return data


async def _call(s, tool: str, args: dict, timeout: float = 180) -> dict:
    return _data(tool, await s.call_tool(tool, args, read_timeout_seconds=timeout))


def _cfg(settings) -> ConnectorCfg:
    cfg = get(settings, NAME)
    why = blocked(settings, cfg)
    if why:
        raise ConnectorError(f"{NAME}: {why}")
    return cfg


def _sid(x: dict) -> str:
    return str(x.get("id") or x.get("source_id") or x.get("notebook_id") or "")


async def sync(svc, name: str = NAME) -> dict:
    """Notebooks → their sources' raw text into knowledge (project = the notebook's title). Unchanged text is skipped by
    ingest_text's hash check; at most [notebooklm] max_sources reads per pass."""
    s = svc.settings
    cfg = get(s, name)
    why = blocked(s, cfg)
    if why:
        raise ConnectorError(f"{name}: {why}")
    nb_cfg = s.notebooklm
    done = {"connector": name, "notebooks": 0, "sources": 0, "updated": 0, "skipped": 0, "errors": [],
            "resources": 0, "tools": 0}
    k = svc.knowledge

    def save(title, text, source_id, location, project):
        r = k.ingest_text(title, text, source=f"connector:{name}", source_id=source_id, location=location, project=project)
        done["updated"] += r["result"] != "unchanged"

    async with session(cfg) as sess:
        notebooks = (await _call(sess, "notebook_list", {"max_results": 100})).get("notebooks") or []
        for nb in notebooks:
            nid, title = _sid(nb), str(nb.get("title") or "Untitled notebook")
            if not nid:
                continue
            try:
                got = await _call(sess, "notebook_get", {"notebook_id": nid})
            except ConnectorError as exc:
                done["errors"].append(str(exc))
                continue
            done["notebooks"] += 1
            url = (got.get("notebook") or {}).get("url") or nb.get("url") or f"connector://{name}/{nid}"
            try:
                about = await _call(sess, "notebook_describe", {"notebook_id": nid})
                topics = about.get("suggested_topics") or []
                text = (about.get("summary") or "") + ("\n\n## Suggested topics\n" + "\n".join(
                    f"- {t if isinstance(t, str) else t.get('question') or t.get('topic') or json.dumps(t)}" for t in topics)
                    if topics else "")
                if text.strip():
                    save(f"NotebookLM: {title}", text, f"nb:{nid}", url, title)
            except ConnectorError as exc:
                done["errors"].append(str(exc))
            for src in got.get("sources") or []:
                sid = _sid(src)
                if not sid:
                    continue
                if done["sources"] >= nb_cfg.max_sources:
                    done["skipped"] += 1
                    continue
                try:
                    c = await _call(sess, "source_get_content", {"source_id": sid})
                except ConnectorError as exc:
                    done["errors"].append(str(exc))
                    continue
                done["sources"] += 1
                body = str(c.get("content") or "")
                if body.strip():
                    stitle = str(c.get("title") or src.get("title") or sid)
                    save(f"{title}: {stitle}", body, f"nb:{nid}:src:{sid}", url, title)
                if nb_cfg.pace_s:
                    await asyncio.sleep(nb_cfg.pace_s)
    from ..storage import activity
    activity(svc.db.conn, "ingest", f"{name}: synced {done['sources']} source(s) from {done['notebooks']} notebook(s)", done)
    return done


def _match(notebooks: list[dict], wanted: str) -> dict:
    w = wanted.strip().lower()
    for nb in notebooks:
        if _sid(nb) == wanted:
            return nb
    hits = [nb for nb in notebooks if w in str(nb.get("title", "")).lower()]
    if len(hits) == 1:
        return hits[0]
    if not hits:
        raise ConnectorError(f"no notebook matches {wanted!r} (kbos notebook list)")
    raise ConnectorError(f"{wanted!r} matches {len(hits)} notebooks: " + ", ".join(str(h.get('title')) for h in hits[:5]))


async def notebooks(settings) -> list[dict]:
    async with session(_cfg(settings)) as sess:
        return (await _call(sess, "notebook_list", {"max_results": 100})).get("notebooks") or []


async def ask(settings, notebook: str, question: str) -> dict:
    """Ask one notebook (you asked, so it runs; it is saved in that notebook's chat history)."""
    async with session(_cfg(settings)) as sess:
        nb = _match((await _call(sess, "notebook_list", {"max_results": 100})).get("notebooks") or [], notebook)
        got = await _call(sess, "notebook_query", {"notebook_id": _sid(nb), "query": question}, timeout=240)
    return {"notebook": nb.get("title"), "answer": got.get("answer") or got.get("response") or got.get("text") or "",
            "raw": got}


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "notebook"


async def studio(svc, notebook: str, artifact_type: str, prompt: str = "") -> dict:
    """Make one Studio item, wait for it, save the file under data/notebooklm/, and put text ones in the vault."""
    s = svc.settings
    if artifact_type not in STUDIO_TYPES:
        raise ConnectorError(f"Studio type is one of {', '.join(STUDIO_TYPES)}")
    cfg = _cfg(s)
    async with session(cfg) as sess:
        nb = _match((await _call(sess, "notebook_list", {"max_results": 100})).get("notebooks") or [], notebook)
        nid, title = _sid(nb), str(nb.get("title") or "notebook")
        args = {"notebook_id": nid, "artifact_type": artifact_type, "confirm": True}
        if prompt:
            args["custom_prompt"] = prompt
        made = await _call(sess, "studio_create", args, timeout=240)
        aid = str(made.get("artifact_id") or (made.get("artifact") or {}).get("artifact_id") or "")
        deadline, state = time.monotonic() + s.notebooklm.studio_timeout_s, ""
        while time.monotonic() < deadline:
            st = await _call(sess, "studio_status", {"notebook_id": nid, **({"artifact_id": aid} if aid else {})})
            arts = [a for a in st.get("artifacts") or [] if not aid or a.get("artifact_id") == aid]
            arts = arts or [a for a in st.get("artifacts") or [] if a.get("type") == artifact_type]
            state = str((arts[0] if arts else {}).get("status") or "")
            if arts and not aid:
                aid = str(arts[0].get("artifact_id") or "")
            if state == "failed":
                raise ConnectorError(f"NotebookLM couldn't make the {artifact_type}: "
                                     f"{arts[0].get('error_reason') or 'it failed'}")
            if state == "completed":
                break
            await asyncio.sleep(s.notebooklm.studio_poll_s)
        else:
            raise ConnectorError(f"the {artifact_type} is still '{state or 'queued'}' after "
                                 f"{s.notebooklm.studio_timeout_s}s; download it later from NotebookLM")
        ext = STUDIO_TYPES[artifact_type]
        name = f"{date.today().isoformat()}-{_slug(title)}-{artifact_type}.{ext}"
        dl = {"notebook_id": nid, "artifact_type": artifact_type, "output_path": f"kbos/{name}",
              **({"artifact_id": aid} if aid else {}),
              **({"output_format": "markdown"} if artifact_type in ("quiz", "flashcards") else {})}
        got = await _call(sess, "download_artifact", dl, timeout=600)
    src = Path(str(got.get("path") or ""))
    out_dir = s.data_dir / "notebooklm"
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / name
    if not src.is_file():
        raise ConnectorError(f"NotebookLM said it saved the {artifact_type}, but there's no file at {src}")
    shutil.copyfile(src, dest)
    page = ""
    if artifact_type in TEXT_TYPES:
        text = dest.read_text(encoding="utf-8", errors="replace")
        body = text if ext == "md" else f"```{ext}\n{text[:20000]}\n```"
        p = svc.wiki.write_page(f"NotebookLM {artifact_type}: {title} ({date.today().isoformat()})", "notebooklm",
                                f"A NotebookLM {artifact_type.replace('_', ' ')} from the notebook '{title}'.",
                                body + f"\n\n---\nFrom NotebookLM · file: `data/notebooklm/{name}`",
                                sources=[f"connector://{NAME}/{nid}"])
        page = p.get("path") or p.get("title") or ""
    from ..storage import activity
    activity(svc.db.conn, "ingest", f"NotebookLM {artifact_type} saved: {name}", {"notebook": title, "file": str(dest)})
    return {"notebook": title, "type": artifact_type, "file": str(dest), "page": page}
