"""Export a report to Google Docs (or a Docs-ready HTML file).

The HTML uses only elements Google Docs imports cleanly (h1-h3, p, ul/ol, a, strong, em, code, blockquote, hr), and
the Sources section becomes a numbered list with live links — so citations survive the trip.
"""

from __future__ import annotations

import html
import re


def markdown_to_html(md: str, title: str = "") -> str:
    out: list[str] = []
    list_tag: str | None = None
    para: list[str] = []

    def flush_para():
        if para:
            out.append(f"<p>{_inline(' '.join(para))}</p>")
            para.clear()

    def close_list():
        nonlocal list_tag
        if list_tag:
            out.append(f"</{list_tag}>")
            list_tag = None

    for raw in md.splitlines():
        line = raw.rstrip()
        h = re.match(r"^(#{1,6})\s+(.*)$", line)
        li = re.match(r"^\s*[-*+]\s+(.*)$", line)
        oli = re.match(r"^\s*\d+[.)]\s+(.*)$", line)
        if not line.strip():
            flush_para(); close_list()
        elif h:
            flush_para(); close_list()
            lvl = min(len(h.group(1)), 3)
            out.append(f"<h{lvl}>{_inline(h.group(2))}</h{lvl}>")
        elif li or oli:
            flush_para()
            tag = "ul" if li else "ol"
            if list_tag != tag:
                close_list(); out.append(f"<{tag}>"); list_tag = tag
            out.append(f"<li>{_inline((li or oli).group(1))}</li>")
        elif line.startswith(">"):
            flush_para(); close_list()
            out.append(f"<blockquote>{_inline(line.lstrip('> '))}</blockquote>")
        elif re.match(r"^-{3,}$", line):
            flush_para(); close_list(); out.append("<hr>")
        else:
            close_list(); para.append(line.strip())
    flush_para(); close_list()
    body = "\n".join(out)
    return (f"<!doctype html><html><head><meta charset=\"utf-8\"><title>{html.escape(title)}</title>"
            "<style>body{font-family:Georgia,serif;max-width:46rem;margin:2rem auto;line-height:1.55;color:#1d1d1f}"
            "h1,h2,h3{font-family:Helvetica,Arial,sans-serif}a{color:#1a56db}code{background:#f3f4f6;padding:0 .2em}</style>"
            f"</head><body>{body}</body></html>")


def _inline(text: str) -> str:
    t = html.escape(text, quote=False)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", t)
    t = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2">\1</a>', t)
    t = re.sub(r"\[(S\d+)\]", r"<sup>[\1]</sup>", t)
    return t


async def export_report(svc, title: str, markdown: str) -> dict:
    """Upload to Google Docs when connected; otherwise return Docs-ready HTML for download/paste."""
    doc_html = markdown_to_html(f"# {title}\n\n{markdown}" if not markdown.lstrip().startswith("# ") else markdown, title)
    from ..integrations.google import configured, upload_doc
    if not svc.settings.public and configured(svc.settings) and svc.settings.privacy.level != "local":
        return {"url": await upload_doc(svc, title, doc_html), "html": None}
    return {"url": None, "html": doc_html}
