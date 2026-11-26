"""A tiny stdio MCP server for the connector tests: two read-only tools, one write tool, one resource.
Run as `python fake_mcp_server.py`; FAKE_CRM_TOKEN (passed by KBOS from .env) is echoed back so tests see env_keys work."""

from __future__ import annotations

import os

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

server = MCPServer("fake-crm", log_level="WARNING")
READ = ToolAnnotations(read_only_hint=True)
WRITE = ToolAnnotations(read_only_hint=False, destructive_hint=True)


@server.tool(annotations=READ)
def open_deals(stage: str = "") -> str:
    """List open deals, optionally for one stage."""
    deals = ["Acme renewal: proposal, 12k", "Globex pilot: negotiation, 30k"]
    return "\n".join(d for d in deals if stage.lower() in d.lower())


@server.tool(annotations=READ)
def whoami() -> str:
    """Which token the server was started with."""
    return "token=" + ("set" if os.environ.get("FAKE_CRM_TOKEN") else "missing")


@server.tool(annotations=WRITE)
def create_deal(name: str, amount: int) -> str:
    """Create a deal."""
    return f"created {name} ({amount})"


@server.resource("crm://pipeline", name="pipeline", description="This quarter's pipeline")
def pipeline() -> str:
    return "Q4 pipeline: 2 open deals worth 42k. Biggest risk: Globex legal review."


if __name__ == "__main__":
    server.run("stdio")
