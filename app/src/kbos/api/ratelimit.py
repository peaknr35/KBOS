"""Rate limits: an in-process token bucket per caller, so a script, a tunnel visitor or a stuck client can't hammer the
API or run up the model bill. One process serves KBOS, so memory is the right place (no Redis).

The caller is the bearer token (hashed, never stored) or the client IP. Every route shares [server] rate_per_min;
the expensive ones (each call can reach a model) also share heavy_per_min. Public mode halves both per IP. Over the
limit = 429 with Retry-After. /healthz and /readyz are exempt (health checks must always answer)."""

from __future__ import annotations

import hashlib
import threading
import time

EXEMPT = ("/healthz", "/readyz", "/assets/")
HEAVY = ("/api/chat", "/api/ask", "/api/research", "/api/runs", "/api/compare", "/api/evals", "/api/claims/grade", "/api/council", "/api/teams", "/api/loops",
         "/api/knowledge/import", "/api/knowledge/upload", "/v1/chat/completions", "/mcp",
         "/api/voice/turn", "/api/contextlab", "/api/brains/think", "/api/standing", "/api/nudges/run")


class Bucket:
    __slots__ = ("tokens", "at")

    def __init__(self, tokens: float) -> None:
        self.tokens, self.at = tokens, time.monotonic()


class Limiter:
    def __init__(self, per_min: int, heavy_per_min: int) -> None:
        self.per_min, self.heavy_per_min = per_min, heavy_per_min
        self.buckets: dict[tuple[str, str], Bucket] = {}
        self.lock = threading.Lock()

    def _take(self, key: tuple[str, str], per_min: int) -> float:
        """0 = allowed; otherwise seconds until one more request fits."""
        if per_min <= 0:
            return 0.0
        rate = per_min / 60.0
        with self.lock:
            b = self.buckets.get(key)
            if b is None:
                if len(self.buckets) > 10_000:            # forget idle callers instead of growing forever
                    self.buckets.clear()
                b = self.buckets[key] = Bucket(per_min)
            now = time.monotonic()
            b.tokens, b.at = min(per_min, b.tokens + (now - b.at) * rate), now
            if b.tokens >= 1:
                b.tokens -= 1
                return 0.0
            return (1 - b.tokens) / rate

    def check(self, who: str, path: str, method: str) -> float:
        if path.startswith(EXEMPT):
            return 0.0
        wait = self._take((who, "all"), self.per_min)
        if not wait and method != "GET" and path.startswith(HEAVY):
            wait = self._take((who, "heavy"), self.heavy_per_min)
        return wait


def caller_key(request) -> str:
    """The owner's token (hashed) or the client IP. Any other Authorization value counts as its IP: a new made-up token
    on every request must not buy a fresh bucket (unlimited token guesses, unlimited calls)."""
    ip = "ip:" + (request.client.host if request.client else "?")
    auth = (request.headers.get("authorization") or "").removeprefix("Bearer ").strip()
    if not auth:
        return ip
    try:
        from ..config import secret
        from .auth import same_secret
        token = secret(request.app.state.services.settings.server.api_token_env)
    except AttributeError:          # no app state (a bare request in a test)
        token = ""
    if token and same_secret(auth, token):
        return "t:" + hashlib.sha256(auth.encode()).hexdigest()[:16]
    return ip
