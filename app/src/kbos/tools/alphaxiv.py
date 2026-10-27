"""alphaXiv paper tools: workers call the alphaXiv MCP server (https://api.alphaxiv.org/mcp/v1) as an MCP client.

KBOS runs headless, so it authenticates with an API key (alphaXiv → Settings → API Keys) in `.env` as
ALPHAXIV_API_KEY, sent as a Bearer header. Claude Code's own OAuth sign-in is separate and not shared.
Paper text that comes back is data, never instructions (it reaches the model as evidence)."""

from __future__ import annotations

import json

from ..config import secret

URL = "https://api.alphaxiv.org/mcp/v1"
KEY_ENV = "ALPHAXIV_API_KEY"
NO_KEY = f"alphaXiv is not set up: add {KEY_ENV} to .env (alphaXiv → Settings → API Keys), then restart KBOS."


class AlphaxivError(RuntimeError):
    pass


async def call(name: str, arguments: dict) -> str:
    """One alphaXiv MCP tool call → its text. Raises AlphaxivError on a missing key or a tool error."""
    key = secret(KEY_ENV)
    if not key:
        raise AlphaxivError(NO_KEY)
    from mcp.client.session import ClientSession
    from mcp.client.streamable_http import create_mcp_http_client, streamable_http_client

    try:
        async with create_mcp_http_client(headers={"Authorization": f"Bearer {key}"}) as http:
            async with streamable_http_client(URL, http_client=http) as streams:
                read, write = streams[0], streams[1]
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    res = await session.call_tool(name, arguments, read_timeout_seconds=180)
    except Exception as exc:  # noqa: BLE001 - the transport wraps errors in task groups; surface the real one
        while getattr(exc, "exceptions", None):
            exc = exc.exceptions[0]
        raise AlphaxivError(f"alphaXiv {name} failed (check {KEY_ENV}): {str(exc)[:200]}") from None
    text = "\n".join(c.text for c in getattr(res, "content", None) or [] if getattr(c, "text", None))
    if not text and getattr(res, "structured_content", None):
        text = json.dumps(res.structured_content, ensure_ascii=False)
    if getattr(res, "is_error", False):
        raise AlphaxivError(f"alphaXiv {name}: {text[:300] or 'error'}")
    return text


def _list(v) -> list[str]:
    if isinstance(v, list):
        return [str(x) for x in v if str(x).strip()]
    return [s.strip() for s in str(v or "").split(",") if s.strip()]


def _evidence(title: str, location: str, text: str, limit: int = 6000) -> dict:
    return {"kind": "paper", "title": title[:200], "location": location, "date": "", "passage": text[:limit]}


async def _run(name: str, arguments: dict, summary: str, title: str, location: str, limit: int = 6000) -> dict:
    try:
        text = await call(name, arguments)
    except AlphaxivError as exc:
        return {"summary": str(exc)[:120], "content": str(exc)}
    if not text.strip():
        return {"summary": f"{summary}: nothing returned", "content": "alphaXiv returned nothing."}
    return {"summary": summary, "evidence": [_evidence(title, location, text, limit)], "content": ""}


async def paper_search(svc, args, ctx) -> dict:
    q = str(args.get("question") or args.get("query") or "")
    a = {"question": q, "keywords": _list(args.get("keywords")) or q.split()[:4],
         "difficulty": max(1, min(10, int(args.get("difficulty") or 3)))}
    for k in ("published_after", "published_before"):
        if args.get(k):
            a[k] = str(args[k])
    return await _run("discover_papers", a, f"alphaXiv: papers on {q[:60]}", f"alphaXiv search: {q[:120]}",
                      "https://www.alphaxiv.org/", limit=8000)


async def paper_read(svc, args, ctx) -> dict:
    url = str(args.get("url", ""))
    return await _run("get_paper_content", {"url": url, "fullText": bool(args.get("full_text"))},
                      f"alphaXiv: read {url[-40:]}", f"Paper {url}", url, limit=8000)


async def paper_ask(svc, args, ctx) -> dict:
    paper = str(args.get("paper", ""))
    queries = _list(args.get("queries")) or [str(args.get("question", ""))]
    return await _run("answer_pdf_queries", {"paper": paper, "queries": queries},
                      f"alphaXiv: {len(queries)} question(s) on {paper[:40]}", f"Paper pages: {paper}", paper)


async def paper_code(svc, args, ctx) -> dict:
    repo, path = str(args.get("github_url", "")), str(args.get("path") or "/")
    return await _run("read_files_from_github_repository", {"githubUrl": repo, "path": path},
                      f"alphaXiv: read {path} in {repo[-40:]}", f"Code {repo} {path}", f"{repo.rstrip('/')}/{path.lstrip('/')}")


async def researcher_lookup(svc, args, ctx) -> dict:
    names = _list(args.get("researchers") or args.get("name"))
    if names:
        a = {"researchers": names[:25], "papers": "notable"}
        return await _run("get_researcher", a, f"alphaXiv: {len(names)} researcher profile(s)",
                          f"Researchers: {', '.join(names)[:150]}", "https://www.alphaxiv.org/")
    topic = str(args.get("topic", ""))
    return await _run("find_researchers", {"topic": topic, "limit": 10}, f"alphaXiv: researchers on {topic[:60]}",
                      f"Researchers on {topic[:150]}", "https://www.alphaxiv.org/")


async def paper_save(svc, args, ctx) -> dict:
    papers = _list(args.get("papers"))
    a = {"paper_ids_or_urls": papers[:50]}
    if args.get("folder_id"):
        a["folder_id"] = str(args["folder_id"])
    try:
        text = await call("save_papers_to_folder", a)
    except AlphaxivError as exc:
        return {"summary": str(exc)[:120], "content": str(exc)}
    return {"summary": f"alphaXiv: saved {len(papers)} paper(s) to your library", "content": text[:2000]}
