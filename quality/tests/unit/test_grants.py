"""Access that ends (M65): more access only for one written job, ending at its time limit or when its run finishes;
a connector marked needs_grant is hidden without one; no AI tool can grant itself access."""

import pytest

from kbos.runtime import grants as G
from kbos.tools import Tool


def _shell(services):
    return services.tools.tools.get("shell_run") or Tool("shell_run", "run a command", {}, None, computer_level="commands")


def test_a_grant_needs_a_written_job_and_an_end(services):
    conn = services.db.conn
    with pytest.raises(G.GrantError, match="written job"):
        G.grant(conn, "computer", "commands", "fix stuff")
    with pytest.raises(G.GrantError, match="time limit"):
        G.grant(conn, "computer", "commands", "list the files I have not opened", minutes=0)


def test_access_is_raised_only_for_its_run_and_ends_with_it(services):
    from kbos.runtime.scheduler import _finish_run
    s, conn, reg = services.settings, services.db.conn, services.tools
    s.computer.access = "read"
    t = _shell(services)
    assert not reg.computer_ok(t, "run_a")
    run = "run_a"
    cols = {r[1]: r for r in conn.execute("PRAGMA table_info(runs)")}
    vals = {"id": run, "goal": "tidy downloads", "status": "running", "kind": "research", "created_at": "2026-11-01", "updated_at": "2026-11-01"}
    need = {k: v for k, v in vals.items() if k in cols}
    for name, info in cols.items():               # any other required column: a harmless default
        if info[3] and info[4] is None and name not in need:
            need[name] = 0 if "INT" in (info[2] or "").upper() else ""
    conn.execute(f"INSERT INTO runs ({','.join(need)}) VALUES ({','.join('?' * len(need))})", list(need.values()))
    G.grant(conn, "computer", "commands", "list the files in Downloads older than 90 days", minutes=30, run_id=run)
    assert reg.computer_ok(t, run) and not reg.computer_ok(t, "run_b")     # only that job's run
    _finish_run(services, run, "done", "finished")
    assert not reg.computer_ok(t, run)                                      # the job ended, so did the access
    assert G.listing(conn, include_ended=True)[0]["ended_reason"].startswith("the job's run finished")


def test_access_ends_at_the_time_limit_and_when_you_end_it(services):
    conn, reg = services.db.conn, services.tools
    services.settings.computer.access = "read"
    g = G.grant(conn, "computer", "commands", "check the disk usage of my projects folder", minutes=30)
    assert reg.computer_ok(_shell(services))
    conn.execute("UPDATE grants SET expires_at='2000-01-01T00:00:00+00:00' WHERE id=?", (g["id"],))
    assert not reg.computer_ok(_shell(services)) and G.listing(conn) == []
    g2 = G.grant(conn, "computer", "commands", "check the disk usage of my projects folder", minutes=30)
    assert G.end(conn, g2["id"]) and not reg.computer_ok(_shell(services))


def test_a_money_connector_is_hidden_without_a_grant(services):
    from kbos.config import ConnectorCfg
    from kbos.connectors import blocked
    bank = ConnectorCfg(name="bank", transport="stdio", command="bank-mcp", needs_grant=True)
    from kbos.storage import Database
    assert "needs a grant" in (blocked(services.settings, bank) or "")
    G.grant(Database(services.settings.db_path).conn, "connector:bank", "use", "find subscriptions I have not used in 90 days and list them", minutes=20)
    assert blocked(services.settings, bank) is None


async def test_no_ai_tool_can_grant_itself_access(services):
    from mcp import Client

    from kbos.mcp import build_server
    async with Client(build_server(services)) as c:
        tools = {t.name: t for t in (await c.list_tools()).tools}
    assert tools["grants"].annotations.read_only_hint is True
    assert not [n for n in tools if "grant" in n and not tools[n].annotations.read_only_hint]
