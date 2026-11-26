"""A tiny stand-in for notebooklm-mcp-cli's server (M28 tests): the same tool names and result shapes, no annotations
(the real one marks nothing read-only), two notebooks with sources, and a Studio that finishes on the second status
check and downloads into FAKE_NLM_DIR. Extra tools prove the preset's allowlist hides them."""

from __future__ import annotations

import json
import os
from pathlib import Path

from mcp.server import MCPServer

server = MCPServer("fake-notebooklm", log_level="WARNING")
NOTEBOOKS = {
    "nb1": {"title": "Plumbing leads", "sources": {"s1": ("Call notes", "Most plumbers miss after-hours calls."),
                                                   "s2": ("Pricing page", "Emergency visits cost $180 flat.")}},
    "nb2": {"title": "SEO research", "sources": {"s3": ("Keyword list", "ai agents for plumbers; plumber chatbot")}},
}
STATE = Path(os.environ.get("FAKE_NLM_DIR", ".")) / "studio-checks.txt"
STATE.parent.mkdir(parents=True, exist_ok=True)


def _ok(**kw) -> str:
    return json.dumps({"status": "success", **kw})


@server.tool()
def notebook_list(max_results: int = 100) -> str:
    """List all notebooks."""
    return _ok(notebooks=[{"id": k, "title": v["title"], "source_count": len(v["sources"])} for k, v in NOTEBOOKS.items()],
               count=len(NOTEBOOKS))


@server.tool()
def notebook_get(notebook_id: str) -> str:
    """Get notebook details with sources."""
    nb = NOTEBOOKS.get(notebook_id)
    if not nb:
        return json.dumps({"status": "error", "error": "Notebook not found"})
    return _ok(notebook={"id": notebook_id, "title": nb["title"], "source_count": len(nb["sources"]),
                         "url": f"https://notebooklm.google.com/notebook/{notebook_id}"},
               sources=[{"id": sid, "title": t} for sid, (t, _) in nb["sources"].items()])


@server.tool()
def notebook_describe(notebook_id: str) -> str:
    """Get AI-generated notebook summary with suggested topics."""
    return _ok(summary=f"About {NOTEBOOKS[notebook_id]['title']}.", suggested_topics=["What do customers ask?"])


@server.tool()
def source_get_content(source_id: str) -> str:
    """Get raw text content of a source."""
    for nb in NOTEBOOKS.values():
        if source_id in nb["sources"]:
            t, text = nb["sources"][source_id]
            return _ok(content=text, title=t, source_type="text", char_count=len(text))
    return json.dumps({"status": "error", "error": "Source not found"})


@server.tool()
def notebook_query(notebook_id: str, query: str) -> str:
    """Ask AI about existing sources."""
    return _ok(answer=f"[{NOTEBOOKS[notebook_id]['title']}] {query} -> after-hours calls", conversation_id="c1")


@server.tool()
def studio_create(notebook_id: str, artifact_type: str, confirm: bool = False, custom_prompt: str = "") -> str:
    """Create a Studio artifact."""
    if not confirm:
        return json.dumps({"status": "error", "error": "confirm=True required"})
    STATE.write_text("0", encoding="utf-8")
    return _ok(artifact_id="a1", artifact_type=artifact_type)


@server.tool()
def studio_status(notebook_id: str, artifact_id: str | None = None, action: str = "status") -> str:
    """Check studio generation status."""
    n = int(STATE.read_text(encoding="utf-8") or 0) + 1 if STATE.exists() else 1
    STATE.write_text(str(n), encoding="utf-8")
    return _ok(artifacts=[{"artifact_id": "a1", "title": "Report", "type": "report",
                           "status": "completed" if n >= 2 else "in_progress"}])


@server.tool()
def download_artifact(notebook_id: str, artifact_type: str, output_path: str, artifact_id: str | None = None,
                      output_format: str = "json") -> str:
    """Download an artifact."""
    dest = Path(os.environ.get("FAKE_NLM_DIR", ".")) / output_path
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(f"# Briefing: {NOTEBOOKS[notebook_id]['title']}\n\nAfter-hours calls are the gap.\n", encoding="utf-8")
    return _ok(artifact_type=artifact_type, path=str(dest))


@server.tool()
def notebook_delete(notebook_id: str, confirm: bool = False) -> str:
    """Delete a notebook (the preset must never expose this)."""
    return _ok(deleted=notebook_id)


if __name__ == "__main__":
    server.run("stdio")
