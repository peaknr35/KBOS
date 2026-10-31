"""Pocket Mission Control's door (M27): the second listener `tailscale serve` points at.

`kbos up` opens 127.0.0.1:[remote] port (8789) next to the main port when [remote] trust_tailnet is on. Tailscale
forwards your phone's requests there over your private tailnet and adds the `Tailscale-User-Login` header of the person
signed in. On THAT port only, a request counts as you when the header is your [remote] owner_login and the Host is your
[remote] tailnet_host; anything else there is refused. The main port is unchanged: it still needs the API token.

Honest limit: a program running on this PC could connect to 127.0.0.1:8789 and send that header itself — the same trust
you already give software on this machine (it could read data/ directly). Nothing outside your tailnet can reach it.
"""

from __future__ import annotations

from fastapi import Request


def on_remote_port(request: Request, settings) -> bool:
    server = request.scope.get("server") or (None, 0)
    return bool(settings.remote.trust_tailnet) and int(server[1] or 0) == int(settings.remote.port)


def host_of(request: Request) -> str:
    return (request.headers.get("host") or "").rsplit(":", 1)[0].strip("[]").lower()


def tailnet_owner(request: Request, settings) -> bool:
    """True for your own signed-in Tailscale login, through `tailscale serve`, on the remote port."""
    if not on_remote_port(request, settings):
        return False
    want, host = settings.remote.owner_login.strip().lower(), settings.remote.tailnet_host.strip().lower().rstrip(".")
    login = (request.headers.get("tailscale-user-login") or "").strip().lower()
    return bool(want and host) and login == want and host_of(request) == host
