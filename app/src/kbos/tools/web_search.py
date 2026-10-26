"""Web search + page fetch. Backends: SearXNG (self-hosted, default in compose), Tavily, Brave.

Results are untrusted data. Only used when privacy level != local and a backend is configured.
"""

from __future__ import annotations

import html
import ipaddress
import re
import socket

import httpx

from ..config import Settings, secret


class WebSearchUnavailable(Exception):
    pass


async def web_search(settings: Settings, query: str, n: int = 5, transport: httpx.AsyncBaseTransport | None = None) -> list[dict]:
    if not settings.web_allowed:
        raise WebSearchUnavailable(f"web search disabled (privacy={settings.privacy.level}, backend={settings.web_search.backend})")
    cfg = settings.web_search
    async with httpx.AsyncClient(transport=transport, timeout=20) as c:
        if cfg.backend == "searxng":
            r = await c.get(cfg.searxng_url.rstrip("/") + "/search", params={"q": query, "format": "json"})
            r.raise_for_status()
            items = r.json().get("results", [])
            return [{"title": i.get("title", ""), "url": i.get("url", ""), "snippet": i.get("content", ""),
                     "date": i.get("publishedDate") or ""} for i in items[:n]]
        if cfg.backend == "tavily":
            key = secret(cfg.tavily_key_env)
            if not key:
                raise WebSearchUnavailable(f"set {cfg.tavily_key_env}")
            r = await c.post("https://api.tavily.com/search", headers={"Authorization": f"Bearer {key}"},
                             json={"query": query, "max_results": n})
            r.raise_for_status()
            return [{"title": i.get("title", ""), "url": i.get("url", ""), "snippet": i.get("content", ""),
                     "date": i.get("published_date") or ""} for i in r.json().get("results", [])[:n]]
        if cfg.backend == "brave":
            key = secret(cfg.brave_key_env)
            if not key:
                raise WebSearchUnavailable(f"set {cfg.brave_key_env}")
            r = await c.get("https://api.search.brave.com/res/v1/web/search", params={"q": query, "count": n},
                            headers={"X-Subscription-Token": key, "Accept": "application/json"})
            r.raise_for_status()
            return [{"title": i.get("title", ""), "url": i.get("url", ""), "snippet": _strip(i.get("description", "")),
                     "date": i.get("age") or ""} for i in r.json().get("web", {}).get("results", [])[:n]]
    raise WebSearchUnavailable(f"unknown backend {cfg.backend}")


async def fetch_page(settings: Settings, url: str, max_chars: int = 6000, transport: httpx.AsyncBaseTransport | None = None) -> dict:
    """Fetch a page and return readable text (crude HTML strip — good enough for evidence passages)."""
    if not settings.web_allowed:
        raise WebSearchUnavailable("web access disabled by privacy settings")
    if not url.startswith(("http://", "https://")):
        raise ValueError("only http(s) URLs")
    async with httpx.AsyncClient(transport=transport, timeout=20, headers={"User-Agent": "KBOS-research/0.1"}) as c:
        for _ in range(4):  # follow redirects by hand so every hop is checked
            if transport is None:
                r = await c.get(_pinned(url), headers={"Host": httpx.URL(url).netloc.decode()},
                                extensions={"sni_hostname": httpx.URL(url).host})
            else:
                r = await c.get(url)
            if r.is_redirect and "location" in r.headers:
                url = str(httpx.URL(url).join(r.headers["location"]))
                continue
            break
        r.raise_for_status()
    text = r.text
    title = _strip(re.search(r"<title[^>]*>(.*?)</title>", text, re.S | re.I).group(1)) if "<title" in text.lower() else url
    return {"url": url, "title": title, "text": _strip(text)[:max_chars]}


def _block_private(url: str) -> str:
    """No fetching of localhost, LAN, metadata, or compose-internal hosts (the model chooses these URLs).
    Returns the checked address, so the request can go to exactly that one."""
    host = httpx.URL(url).host
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise ValueError(f"cannot resolve {host}") from exc
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise ValueError(f"refusing to fetch internal address {host}")
    return infos[0][4][0]


def _pinned(url: str) -> str:
    """The URL with its host swapped for the address `_block_private` checked (no second DNS lookup to rebind)."""
    ip = _block_private(url)
    return str(httpx.URL(url).copy_with(host=ip))


def _strip(s: str) -> str:
    s = re.sub(r"(?is)<(script|style|nav|footer|header|noscript)[^>]*>.*?</\1>", " ", s)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()
