"""Notion → knowledge base. Uses an internal integration token (NOTION_TOKEN); share the pages you want indexed
with that integration in Notion. Read-only. Pages are re-indexed only when their content changes."""

from __future__ import annotations

import httpx

from ..config import secret

API = "https://api.notion.com/v1"


def _text(rich: list[dict]) -> str:
    return "".join(r.get("plain_text", "") for r in rich or [])


def block_to_md(b: dict) -> str:
    t = b.get("type", "")
    v = b.get(t, {}) if isinstance(b.get(t), dict) else {}
    txt = _text(v.get("rich_text", []))
    return {
        "heading_1": f"# {txt}", "heading_2": f"## {txt}", "heading_3": f"### {txt}",
        "bulleted_list_item": f"- {txt}", "numbered_list_item": f"1. {txt}", "to_do": f"- [{'x' if v.get('checked') else ' '}] {txt}",
        "quote": f"> {txt}", "callout": f"> {txt}", "code": f"```\n{txt}\n```", "toggle": f"- {txt}",
        "paragraph": txt, "divider": "---",
    }.get(t, txt)


def page_title(page: dict) -> str:
    for prop in (page.get("properties") or {}).values():
        if prop.get("type") == "title":
            return _text(prop.get("title", [])) or "Untitled"
    return "Untitled"


async def _blocks(c: httpx.AsyncClient, headers: dict, block_id: str, depth: int = 0) -> list[str]:
    lines, cursor = [], None
    while True:
        params = {"page_size": 100, **({"start_cursor": cursor} if cursor else {})}
        r = await c.get(f"{API}/blocks/{block_id}/children", headers=headers, params=params)
        r.raise_for_status()
        data = r.json()
        for b in data.get("results", []):
            md = block_to_md(b)
            if md:
                lines.append(("  " * depth) + md)
            if b.get("has_children") and depth < 2 and b.get("type") not in ("child_page", "child_database"):
                lines += await _blocks(c, headers, b["id"], depth + 1)
        if not data.get("has_more"):
            return lines
        cursor = data.get("next_cursor")


async def ingest_notion(svc, limit: int = 200) -> dict:
    i = svc.settings.integrations
    token = secret(i.notion_token_env)
    if not token:
        raise RuntimeError(f"Set {i.notion_token_env} in .env and share pages with your Notion integration")
    if svc.settings.privacy.level == "local":
        raise RuntimeError("Notion sync needs the network; privacy level is 'local'")
    headers = {"Authorization": f"Bearer {token}", "Notion-Version": i.notion_version}
    stats = {"pages": 0, "added": 0, "updated": 0, "unchanged": 0, "errors": []}
    async with httpx.AsyncClient(transport=svc.transport, timeout=30) as c:
        cursor = None
        while stats["pages"] < limit:
            body = {"filter": {"property": "object", "value": "page"}, "page_size": 50, **({"start_cursor": cursor} if cursor else {})}
            r = await c.post(f"{API}/search", headers=headers, json=body)
            r.raise_for_status()
            data = r.json()
            for page in data.get("results", []):
                stats["pages"] += 1
                try:
                    text = "\n\n".join(await _blocks(c, headers, page["id"]))
                    res = svc.knowledge.ingest_text(page_title(page), text or page_title(page), source="notion", source_id=page["id"],
                                                    location=page.get("url", ""), ts=page.get("last_edited_time"))
                    stats[res["result"]] = stats.get(res["result"], 0) + 1
                except Exception as exc:  # noqa: BLE001
                    stats["errors"].append(f"{page.get('id')}: {exc}")
            if not data.get("has_more"):
                break
            cursor = data.get("next_cursor")
    return stats
