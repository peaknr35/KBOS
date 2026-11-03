"""KBOS Slim Core (M68): what a default install loads, and the add-ons that stay off until you turn them on.

The wedge that sells is trusted memory: remember / recall / as_of, the review inbox, "still true?", provenance
(`kbos memory why`), cited answers over your documents, MCP for every AI tool, and export. Everything else is an
add-on, off by default and frozen (no new features) until FROZEN_UNTIL while the pre-sale gate runs:

    [features]
    addons = ["crew", "wiki"]      # or ["all"]

An add-on that is off has no API routes (404), no background loop, no MCP tools, no dashboard screen, and its CLI
commands are hidden from `kbos --help` and say how to turn it on. Its code and tests stay: turning it on is one line.
"""

from __future__ import annotations

FROZEN_UNTIL = "2027-01-30"

# name → what it is, its API path prefixes, CLI commands, MCP tools, dashboard routes
ADDONS: dict[str, dict] = {
    "crew": {"what": "research crew: director + workers, runs, dispatch",
             "api": ["/api/runs", "/api/brainstorm", "/api/inbox", "/api/workers", "/api/tasks", "/api/artifacts",
                     "/api/research", "/api/crew"],
             "cli": ["worker", "brainstorm", "dispatch", "monitor", "runs", "answer", "cancel", "retry", "revise"],
             "mcp": ["dispatch", "monitor", "questions", "answer", "report", "spec_start"],
             "web": ["/research", "/workers", "/agents"]},
    "council": {"what": "council: advisors argue a decision, then a scored verdict",
                "api": ["/api/council", "/api/specialists"], "cli": ["council", "agents"],
                "mcp": ["council", "council_ask"], "web": ["/council"]},
    "board": {"what": "the shared board for people and agents",
              "api": ["/api/board"], "cli": ["board", "people"],
              "mcp": ["board", "board_add", "board_context", "board_move", "board_comment", "board_claim", "board_next"],
              "web": ["/board"]},
    "loop": {"what": "the KBOS Loop, saved teams, Station and schedules",
             "api": ["/api/loops", "/api/loop", "/api/teams", "/api/daily-log"], "cli": ["loop", "team", "log"],
             "mcp": ["loop", "team_run"], "web": ["/loop", "/station"]},
    "wiki": {"what": "the LLM wiki", "api": ["/api/wiki"], "cli": ["wiki"], "mcp": ["wiki_page"], "web": ["/wiki"]},
    "voice": {"what": "voice: talk to KBOS, wake word, Telegram voice notes",
              "api": ["/api/voice"], "cli": ["voice", "listen"], "mcp": [], "web": []},
    "brain": {"what": "the live brain: 71 brains, brain-cell gauges, background reflection",
              "api": ["/api/brain", "/api/brains"], "cli": ["reflect"], "mcp": ["brain_state"],
              "web": ["/brain", "/brainmap"]},
    "graph": {"what": "the code graph (graphify)", "api": [], "cli": ["graphify", "graph"],
              "mcp": ["graph_list", "graph_explain", "graph_path", "graph_impact", "find_symbol", "graph_ask"], "web": []},
    "contextlab": {"what": "Context Lab: which context works, measured", "api": ["/api/contextlab"],
                   "cli": ["contextlab"], "mcp": ["context_lab"], "web": ["/contextlab"]},
    "whatsapp": {"what": "WhatsApp replies", "api": ["/api/integrations/whatsapp"], "cli": [], "mcp": [], "web": []},
    "telegram": {"what": "Telegram: phone alerts and encrypted backups", "api": [], "cli": ["notify", "store"],
                 "mcp": [], "web": []},
}


def on(settings, name: str) -> bool:
    """Is this add-on turned on? Anything not in ADDONS is core and always on."""
    if name not in ADDONS:
        return True
    chosen = set(getattr(getattr(settings, "features", None), "addons", None) or [])
    return "all" in chosen or name in chosen


def enabled(settings) -> list[str]:
    return [n for n in ADDONS if on(settings, n)]


def _off(settings, key: str) -> dict[str, str]:
    return {item: name for name, a in ADDONS.items() if not on(settings, name) for item in a[key]}


def api_off(settings, path: str) -> str | None:
    """The add-on that owns this API path when it is off, else None."""
    for prefix, name in _off(settings, "api").items():
        if path == prefix or path.startswith(prefix + "/"):
            return name
    return None


def cli_off(settings) -> dict[str, str]:
    """CLI command → its add-on, for every add-on that is off."""
    return _off(settings, "cli")


def mcp_off(settings) -> dict[str, str]:
    return _off(settings, "mcp")


def message(name: str) -> str:
    return (f'"{name}" is an add-on ({ADDONS[name]["what"]}), off in KBOS Slim Core and frozen until {FROZEN_UNTIL}. '
            f'Turn it on in settings.toml: [features] addons = ["{name}"]')


def describe(settings) -> list[dict]:
    """For /api/config, `kbos doctor` and docs: each add-on, whether it is on, and the dashboard routes it owns."""
    return [{"name": n, "what": a["what"], "on": on(settings, n), "web": a["web"]} for n, a in ADDONS.items()]
