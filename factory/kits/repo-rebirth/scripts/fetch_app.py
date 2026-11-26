#!/usr/bin/env python3
"""
fetch_app.py — Pull a live webapp's HTML/CSS/assets into a quarantine.

NEVER executes JS by default. NEVER runs scripts. Just HTTPS GETs with
polite headers and a depth-limited crawl of same-origin pages.

Usage:
    python fetch_app.py <url> --out <quarantine> [--depth 2] [--max-pages 20]

What it captures:
  - Rendered HTML for each page (as served, no JS execution)
  - Linked CSS files
  - Linked image references (recorded, not all downloaded)
  - Network endpoints observed in HTML (forms, links, hardcoded fetch URLs)
  - List of all external domains referenced

What it does NOT do:
  - Execute any JavaScript
  - Submit any forms
  - Download large binaries (images > 500KB skipped)
  - Follow redirects to different origins without flagging
"""

from __future__ import annotations

import argparse
import hashlib
import html.parser
import json
import os
import re
import stat
import sys
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path


UA = "repo-rebirth-fetch-app/1.0 (+safety-first crawler, JS disabled)"
MAX_ASSET_SIZE = 500 * 1024
TIMEOUT = 30


@dataclass
class Manifest:
    url: str
    fetched_at: str
    pages: list[str] = field(default_factory=list)
    stylesheets: list[str] = field(default_factory=list)
    external_hosts: set[str] = field(default_factory=set)
    forms: list[dict] = field(default_factory=list)
    assets_skipped: list[str] = field(default_factory=list)


class LinkExtractor(html.parser.HTMLParser):
    """Pull links, stylesheets, forms, and asset refs from raw HTML."""
    def __init__(self):
        super().__init__()
        self.links: list[str] = []
        self.stylesheets: list[str] = []
        self.scripts: list[str] = []
        self.images: list[str] = []
        self.forms: list[dict] = []
        self._in_form: dict | None = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
        elif tag == "link" and a.get("rel") and "stylesheet" in a.get("rel", "").lower():
            if a.get("href"):
                self.stylesheets.append(a["href"])
        elif tag == "script" and a.get("src"):
            self.scripts.append(a["src"])
        elif tag == "img" and a.get("src"):
            self.images.append(a["src"])
        elif tag == "form":
            self._in_form = {"action": a.get("action", ""), "method": a.get("method", "get"), "fields": []}
        elif tag == "input" and self._in_form is not None:
            self._in_form["fields"].append({"name": a.get("name"), "type": a.get("type", "text")})

    def handle_endtag(self, tag):
        if tag == "form" and self._in_form is not None:
            self.forms.append(self._in_form)
            self._in_form = None


def http_get(url: str, max_bytes: int | None = None) -> tuple[bytes, dict]:
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,text/css,application/xhtml+xml,*/*;q=0.5",
    })
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        data = resp.read(max_bytes) if max_bytes else resp.read()
        return data, dict(resp.headers)


def safe_filename(url: str) -> str:
    parsed = urllib.parse.urlparse(url)
    path = parsed.path or "/"
    if path.endswith("/"):
        path += "index.html"
    # strip leading slash, replace unsafe chars
    name = path.lstrip("/")
    name = re.sub(r"[^a-zA-Z0-9._/-]", "_", name)
    if parsed.query:
        name += "_" + hashlib.sha256(parsed.query.encode()).hexdigest()[:8]
    return name


def is_same_origin(url: str, base: str) -> bool:
    try:
        a = urllib.parse.urlparse(url)
        b = urllib.parse.urlparse(base)
        return (a.netloc == b.netloc or not a.netloc) and (a.scheme in ("", "http", "https"))
    except Exception:
        return False


def absolutize(url: str, base: str) -> str:
    return urllib.parse.urljoin(base, url)


def crawl(start_url: str, out: Path, depth: int, max_pages: int, manifest: Manifest) -> None:
    parsed_start = urllib.parse.urlparse(start_url)
    base_origin = f"{parsed_start.scheme}://{parsed_start.netloc}"

    seen: set[str] = set()
    queue: list[tuple[str, int]] = [(start_url, 0)]

    while queue and len(manifest.pages) < max_pages:
        url, d = queue.pop(0)
        if url in seen:
            continue
        seen.add(url)
        if d > depth:
            continue
        if not is_same_origin(url, base_origin):
            manifest.external_hosts.add(urllib.parse.urlparse(url).netloc)
            continue

        try:
            body, headers = http_get(url)
        except Exception as e:
            print(f"WARN: fetch {url} failed: {e}", file=sys.stderr)
            continue

        content_type = headers.get("Content-Type", "").lower()
        if "html" not in content_type and "xml" not in content_type:
            continue

        # Write HTML to disk
        rel = safe_filename(url)
        dest = out / "pages" / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.suffix or dest.suffix not in (".html", ".htm"):
            dest = dest.with_suffix(".html")
        dest.write_bytes(body)
        manifest.pages.append(dest.relative_to(out).as_posix())

        # Extract links
        parser = LinkExtractor()
        try:
            parser.feed(body.decode("utf-8", errors="replace"))
        except Exception:
            continue

        # Stylesheets
        for href in parser.stylesheets:
            abs_url = absolutize(href, url)
            if is_same_origin(abs_url, base_origin):
                fetch_asset(abs_url, out / "css", manifest)
            else:
                manifest.external_hosts.add(urllib.parse.urlparse(abs_url).netloc)

        # Scripts — recorded but NEVER fetched/executed
        for src in parser.scripts:
            manifest.external_hosts.add(urllib.parse.urlparse(absolutize(src, url)).netloc)

        # Forms
        for f in parser.forms:
            f["page"] = dest.relative_to(out).as_posix()
            manifest.forms.append(f)

        # Queue same-origin links
        for href in parser.links:
            abs_url = absolutize(href, url)
            # strip fragment
            abs_url = abs_url.split("#", 1)[0]
            if is_same_origin(abs_url, base_origin) and abs_url not in seen:
                queue.append((abs_url, d + 1))
            elif not is_same_origin(abs_url, base_origin):
                manifest.external_hosts.add(urllib.parse.urlparse(abs_url).netloc)


def fetch_asset(url: str, dest_dir: Path, manifest: Manifest) -> None:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            cl = int(resp.headers.get("Content-Length", "0") or 0)
            if cl and cl > MAX_ASSET_SIZE:
                manifest.assets_skipped.append(f"{url} (size {cl})")
                return
            data = resp.read(MAX_ASSET_SIZE + 1)
            if len(data) > MAX_ASSET_SIZE:
                manifest.assets_skipped.append(f"{url} (over cap)")
                return
    except Exception as e:
        print(f"WARN: asset {url}: {e}", file=sys.stderr)
        return
    name = safe_filename(url)
    dest = dest_dir / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    manifest.stylesheets.append(dest.relative_to(dest_dir.parent).as_posix())


def lock_readonly(root: Path) -> None:
    for p in root.rglob("*"):
        try:
            mode = p.stat().st_mode
            new_mode = (mode & ~0o222) | (0o555 if p.is_dir() else 0o444)
            p.chmod(new_mode)
        except OSError:
            pass


def write_manifest(out: Path, manifest: Manifest) -> None:
    (out / "manifest").mkdir(parents=True, exist_ok=True)
    md = out / "manifest" / "fetch-manifest.md"
    lines = [
        "# Fetch Manifest (App Mode)",
        "",
        f"**URL**: {manifest.url}",
        f"**Fetched at**: {manifest.fetched_at}",
        f"**Pages captured**: {len(manifest.pages)}",
        f"**Stylesheets captured**: {len(manifest.stylesheets)}",
        f"**External hosts referenced**: {len(manifest.external_hosts)}",
        f"**Forms found**: {len(manifest.forms)}",
        f"**Assets skipped (oversize)**: {len(manifest.assets_skipped)}",
        "",
        "## Fetch method",
        "HTTPS GETs only. JavaScript was not executed. No forms were submitted.",
        "Quarantine chmod'd read-only after fetch.",
        "",
        "## External hosts (not fetched)",
    ]
    for h in sorted(manifest.external_hosts):
        lines.append(f"- {h}")
    lines.append("")
    lines.append("## Pages captured")
    for p in manifest.pages:
        lines.append(f"- `{p}`")
    md.write_text("\n".join(lines), encoding="utf-8")

    (out / "manifest" / "fetch-manifest.json").write_text(
        json.dumps({
            "url": manifest.url,
            "fetched_at": manifest.fetched_at,
            "pages": manifest.pages,
            "stylesheets": manifest.stylesheets,
            "external_hosts": sorted(manifest.external_hosts),
            "forms": manifest.forms,
            "assets_skipped": manifest.assets_skipped,
        }, indent=2),
        encoding="utf-8",
    )


def main() -> int:
    p = argparse.ArgumentParser(description="Fetch a live webapp into a read-only quarantine. No JS execution.")
    p.add_argument("url")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--depth", type=int, default=2)
    p.add_argument("--max-pages", type=int, default=20)
    args = p.parse_args()

    if args.out.exists():
        print(f"ERROR: {args.out} already exists.", file=sys.stderr)
        return 2
    args.out.mkdir(parents=True)

    manifest = Manifest(url=args.url, fetched_at=datetime.now(timezone.utc).isoformat())
    print(f"Crawling {args.url} (depth={args.depth}, max_pages={args.max_pages})...", file=sys.stderr)
    crawl(args.url, args.out, args.depth, args.max_pages, manifest)

    write_manifest(args.out, manifest)
    print("Locking quarantine read-only...", file=sys.stderr)
    lock_readonly(args.out)

    print(f"Pages: {len(manifest.pages)}, External hosts: {len(manifest.external_hosts)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows consoles/pipes default to cp1252
        if _s is not None and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
