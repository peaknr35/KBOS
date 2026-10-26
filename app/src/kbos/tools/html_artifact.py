"""Save a model-generated single-file HTML page (presentation, demo, report) as a run artifact.

Self-contained means: inline CSS/JS only. External <script src> / stylesheets are stripped, so the file works
offline and can't pull code from the internet. Served back with a sandboxing CSP (api/routes_runs.py).
"""

from __future__ import annotations

import re

EXTERNAL_SCRIPT = re.compile(r"<script[^>]+src\s*=\s*[\"']?https?:[^>]*>\s*</script>", re.I)
EXTERNAL_LINK = re.compile(r"<link[^>]+href\s*=\s*[\"']?https?:[^>]*>", re.I)


def sanitize_html(html: str, title: str) -> str:
    html = EXTERNAL_SCRIPT.sub("", html)
    html = EXTERNAL_LINK.sub("", html)
    if "<html" not in html.lower():
        html = (f"<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" "
                f"content=\"width=device-width, initial-scale=1\"><title>{title}</title></head><body>{html}</body></html>")
    return html


def save_html_artifact(svc, ctx, title: str, html: str) -> dict:
    if len(html) > 2_000_000:
        raise ValueError("HTML artifact larger than 2 MB")
    clean = sanitize_html(html, title)
    run_id = ctx.run["id"] if ctx is not None and ctx.run else None
    task_id = ctx.task["id"] if ctx is not None and ctx.task else None
    if ctx is not None and getattr(ctx, "ephemeral", False):
        return ctx.keep_artifact("html", title, clean)
    return svc.artifacts.save(run_id, task_id, "html", title, clean, mime="text/html")
