"""Slow read-only payloads (brain counts, the Knowledge overview) that must never hang the dashboard.

While computing is fast the payload is computed on every request (always exact). Once one compute takes longer than
SLOW_S (a big library on a slow or busy disk: whole-table counts can take minutes while a wiki build writes), requests
get the last snapshot at once and a background thread refreshes it, no more often than every MAX_AGE_S or
REFRESH_FACTOR × the last count's duration (a 5-minute count reruns at most every ~50 minutes, so it never hogs the disk). The last slow snapshot is
kept in data/cache/<name>.json so a restart serves it immediately instead of waiting on the first count."""

from __future__ import annotations

import json
import logging
import threading
import time
from pathlib import Path

log = logging.getLogger(__name__)
SLOW_S = 1.0
MAX_AGE_S = 30.0
REFRESH_FACTOR = 10


class Snapshot:
    def __init__(self, name: str, compute, cache_dir: Path | None):
        self.name, self.compute = name, compute
        self.file = cache_dir / f"{name}.json" if cache_dir else None
        self.value: dict | None = None
        self.at = 0.0
        self.slow = False
        self.took = 0.0
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._load()

    def get(self, svc) -> dict:
        if not self.slow:
            self._refresh(svc)
            if not self.slow:
                return self.value
        with self._lock:
            stale = time.time() - self.at > max(MAX_AGE_S, self.took * REFRESH_FACTOR)
            if stale and not (self._thread and self._thread.is_alive()):
                self._thread = threading.Thread(target=self._refresh, args=(svc,), name=f"snapshot-{self.name}", daemon=True)
                self._thread.start()
            value, thread = self.value, self._thread
        if value is None and thread:  # nothing to show yet: wait for the first count
            thread.join()
        return self.value

    def warm(self, svc) -> None:
        """Start the first count in the background (server start); requests meanwhile wait for it, not race it."""
        with self._lock:
            if self.value is not None or (self._thread and self._thread.is_alive()):
                return  # a saved snapshot is served at once; get() refreshes it when due
            self.slow = True  # until the count says otherwise
            self._thread = threading.Thread(target=self._refresh, args=(svc,), name=f"snapshot-{self.name}", daemon=True)
            self._thread.start()

    def invalidate(self) -> None:
        """A write just changed what this payload shows: the next request refreshes it."""
        self.at = 0.0

    def _refresh(self, svc) -> None:
        t = time.time()
        try:
            value = self.compute(svc)
        except Exception:  # noqa: BLE001 - keep serving the last snapshot
            log.exception("snapshot %s failed", self.name)
            if self.value is None:
                raise
            return
        took = time.time() - t
        self.value, self.at, self.slow, self.took = value, time.time(), took > SLOW_S, took
        if self.slow:
            log.info("snapshot %s took %.1fs: serving it in the background from now on", self.name, took)
            self._save(took)

    def _load(self) -> None:
        try:
            d = json.loads(self.file.read_text(encoding="utf-8"))
            self.value, self.slow, self.took = d["value"], True, float(d.get("took_s") or 0)
            self.at = self.file.stat().st_mtime  # as old as the file: get() decides when it is due
        except (AttributeError, OSError, ValueError, KeyError):
            pass

    def _save(self, took: float) -> None:
        if not self.file:
            return
        try:
            self.file.parent.mkdir(parents=True, exist_ok=True)
            self.file.write_text(json.dumps({"took_s": round(took, 1), "value": self.value}, default=str), encoding="utf-8")
        except OSError:
            pass


def snapshot(app, name: str, compute) -> Snapshot:
    """The app's Snapshot for `name` (one per app, so tests never share one)."""
    st = app.state
    snaps = getattr(st, "snapshots", None)
    if snaps is None:
        snaps = st.snapshots = {}
    if name not in snaps:
        data_dir = getattr(st.services.settings, "data_dir", None)
        snaps[name] = Snapshot(name, compute, Path(data_dir) / "cache" if data_dir else None)
    return snaps[name]
