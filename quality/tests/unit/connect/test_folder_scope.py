"""/kb- commands answer for the folder you work in: that project and general items, never another client's work."""

from __future__ import annotations

import asyncio

from kbos.session_brief import belongs_elsewhere


def test_project_names_compare_loosely():
    assert not belongs_elsewhere("project:Harbor", "project:harbor (old)")
    assert not belongs_elsewhere("Harbor-App", "project:Harbor App/src")
    assert not belongs_elsewhere("", "project:Harbor") and not belongs_elsewhere("global", "project:Harbor")
    assert belongs_elsewhere("client:Globex", "project:Harbor") and belongs_elsewhere("Globex", "project:Harbor")
    assert not belongs_elsewhere("Globex", None) and not belongs_elsewhere("Globex", "global")   # all projects


def _seed(services):
    m = services.memory
    m.remember("Open: decide the Harbor offline sync design", kind="thread", scope="project:Harbor")
    m.remember("Open: send Globex the kitchen quote", kind="thread", scope="client:Globex")
    m.remember("Open: book the dentist", kind="thread")
    b = services.board
    b.add("Harbor release notes", project="Harbor")
    b.add("Globex kitchen plan", project="Globex")
    b.add("Tidy the inbox")


def test_today_keeps_this_project_and_general_items(services):
    from kbos.memory.reports.briefing import render_briefing
    _seed(services)
    here = render_briefing(services.memory.today("project:Harbor"))
    assert "Harbor offline sync" in here and "dentist" in here and "Globex" not in here
    assert "project:Harbor and general items" in here
    everything = render_briefing(services.memory.today())
    assert "send Globex the kitchen quote" in everything


def test_mcp_tools_take_the_folder(services):
    from mcp import Client

    from kbos.mcp import build_server
    _seed(services)

    async def call(name, **args):
        async with Client(build_server(services)) as c:
            return "".join(getattr(x, "text", "") for x in (await c.call_tool(name, args)).content)

    board = asyncio.run(call("board", folder="E:/Harbor/src"))
    assert "Harbor release notes" in board and "Tidy the inbox" in board and "Globex" not in board
    assert "Globex kitchen plan" in asyncio.run(call("board", folder="all"))
    today = asyncio.run(call("today", folder="E:/Harbor"))
    assert "Harbor offline sync" in today and "Globex" not in today
