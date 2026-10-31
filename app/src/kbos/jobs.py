"""Background jobs (import, sync, relabel, wiki build) — visible and one at a time.

Every job writes `job` events (started → progress → done/failed) to the activity log, so the dashboard shows what is
running, how far along it is, the current item, and the ETA. Only one heavy job writes to the database at a time:
a second job waits (and says so) instead of fighting the first one for SQLite's write lock. While it waits it leaves
a note (`data/job.wanted`); a long, resumable job (the wiki build) checks for that note, steps aside, and carries on
after the other job is done, so a nightly sync never waits a whole day behind it.
"""

from __future__ import annotations

import ctypes
import os
import sys
import threading
import time
import uuid
from pathlib import Path

from .storage import activity

LOCK_NAME = "job.lock"
WANT_NAME = "job.wanted"
POLL = 3.0          # seconds between tries while waiting for the slot


def _alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if sys.platform == "win32":
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, pid)        # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = ctypes.c_ulong()
        k.GetExitCodeProcess(h, ctypes.byref(code))
        k.CloseHandle(h)
        return code.value == 259                     # STILL_ACTIVE
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


class Job:
    """with Job(svc, "Sync", total=7) as job: ... job.progress(done, current="E:/Plant Pilot") ..."""

    def __init__(self, svc, name: str, total: int = 0, unit: str = "items", kind: str = "ingest", exclusive: bool = True):
        """exclusive=False: work that never writes the database (a network upload of a file already on disk) shows up on
        the Jobs screen like any job but doesn't take the one-at-a-time slot, so it never holds the others up."""
        self.svc, self.name, self.total, self.unit, self.kind = svc, name, total, unit, kind
        self.exclusive = exclusive
        self.id = "job_" + uuid.uuid4().hex[:10]
        self.done = 0
        self.started = 0.0
        self._last = 0.0
        self._lock = Path(svc.settings.data_dir) / LOCK_NAME
        self._nested = False

    # ---------------------------------------------------------------- one at a time
    def _acquire(self) -> None:
        self._lock.parent.mkdir(parents=True, exist_ok=True)
        told = False
        while True:
            try:
                fd = os.open(self._lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, f"{os.getpid()}\n{self.name}\n{threading.get_ident()}\n".encode())
                os.close(fd)
                self._unwant()
                return
            except FileExistsError:
                try:
                    pid_s, other, tid = (self._lock.read_text(encoding="utf-8").split("\n") + ["", "", ""])[:3]
                    pid = int(pid_s or 0)
                except (OSError, ValueError):
                    pid, other, tid = 0, "?", ""
                if pid == os.getpid() and tid == str(threading.get_ident()):   # a job inside a job on this thread: share the lock
                    self._nested = True
                    return
                if not _alive(pid):                   # left behind by a crashed/killed job
                    self._lock.unlink(missing_ok=True)
                    continue
                if not told:
                    self._emit("waiting", f"{self.name}: waiting for “{other}” to finish (one job at a time)")
                    told = True
                self._want()
                time.sleep(POLL)

    # ---------------------------------------------------------------- taking turns
    def _want_file(self) -> Path:
        return self._lock.with_name(WANT_NAME)

    def _read_want(self) -> tuple[int, str, str]:
        try:
            pid_s, name, tid = (self._want_file().read_text(encoding="utf-8").split("\n") + ["", "", ""])[:3]
            return int(pid_s or 0), name, tid
        except (OSError, ValueError):
            return 0, "", ""

    def _mine(self, pid: int, tid: str) -> bool:
        return pid == os.getpid() and tid == str(threading.get_ident())

    def _want(self) -> None:
        """Leave a note that this job is waiting for the slot (unless another live job already asked)."""
        pid, _, tid = self._read_want()
        if pid and not self._mine(pid, tid) and _alive(pid):
            return
        try:
            self._want_file().write_text(f"{os.getpid()}\n{self.name}\n{threading.get_ident()}\n", encoding="utf-8")
        except OSError:
            pass

    def _unwant(self) -> None:
        pid, _, tid = self._read_want()
        if pid and self._mine(pid, tid):
            self._want_file().unlink(missing_ok=True)

    def wanted(self) -> str | None:
        """The name of another live job waiting for the slot, or None."""
        pid, name, tid = self._read_want()
        if not pid or self._mine(pid, tid) or not _alive(pid):
            return None
        return name or "another job"

    def yield_turn(self, handover: float = 60.0) -> bool:
        """Hand the slot to the job that is waiting, wait for it to finish, then take the slot back and carry on.
        Call it only between units of work (nothing half-written). False when nobody is waiting."""
        other = self.wanted()
        if not other or self._nested or not self.exclusive:      # a non-exclusive job holds no slot to hand over
            return False
        self._emit("waiting", f"{self.name}: paused so “{other}” can run — carries on after it")
        self._lock.unlink(missing_ok=True)
        t0 = time.time()
        while self.wanted() and time.time() - t0 < handover:   # let the waiting job take the slot first
            time.sleep(min(1.0, POLL))
        self._acquire()
        self._emit("progress", f"{self.name}: resumed after “{other}”", detail=f"resumed after {other}")
        return True

    def __enter__(self) -> "Job":
        if self.exclusive:
            self._acquire()
        self.started = time.time()
        self._emit("started", f"{self.name}: started" + (f" ({self.total} {self.unit})" if self.total else ""))
        return self

    def __exit__(self, et, ev, tb) -> bool:
        try:
            if et is None:
                self._emit("done", f"{self.name}: done in {self._elapsed()}")
            elif et is KeyboardInterrupt:
                self._emit("failed", f"{self.name}: stopped")
            else:
                self._emit("failed", f"{self.name}: failed — {ev}")
        finally:
            if self.exclusive and not self._nested:
                self._lock.unlink(missing_ok=True)
        return False

    # ---------------------------------------------------------------- progress
    def progress(self, done: int | None = None, current: str = "", detail: str = "", force: bool = False,
                 total: int | None = None) -> None:
        """Report progress; throttled to one event per ~1.5 s unless force."""
        if done is not None:
            self.done = done
        if total is not None:
            self.total = total
        now = time.time()
        if not force and now - self._last < 1.5:
            return
        self._last = now
        pct = f" {self.done}/{self.total}" if self.total else f" {self.done} {self.unit}"
        self._emit("progress", f"{self.name}:{pct}" + (f" — {current}" if current else ""), current=current, detail=detail)

    def log(self, message: str) -> None:
        """A one-off line in the dashboard's thought stream (e.g. a folder finished)."""
        self._emit("progress", f"{self.name}: {message}", detail=message)

    def _elapsed(self) -> str:
        s = int(time.time() - self.started)
        return f"{s // 60}m {s % 60}s" if s >= 60 else f"{s}s"

    def _emit(self, status: str, message: str, current: str = "", detail: str = "") -> None:
        elapsed = time.time() - self.started if self.started else 0
        eta = int(elapsed / self.done * (self.total - self.done)) if self.done and self.total and status == "progress" else None
        activity(self.svc.db.conn, "job", message, {
            "job_id": self.id, "name": self.name, "kind": self.kind, "status": status, "done": self.done,
            "total": self.total, "unit": self.unit, "current": current[:200], "detail": detail[:300],
            "elapsed_s": int(elapsed), "eta_s": eta, "pid": os.getpid()})


def busy(svc) -> bool:
    """True while another live job holds the lock (background loops use this to stay out of the way)."""
    lock = Path(svc.settings.data_dir) / LOCK_NAME
    try:
        pid = int(lock.read_text(encoding="utf-8").split("\n")[0] or 0)
    except (OSError, ValueError):
        return False
    return _alive(pid)


def current_jobs(conn, hours: int = 24) -> list[dict]:
    """Latest state of every job seen recently (running first). A 'running' job whose process is gone is 'stopped'."""
    import json
    from datetime import datetime, timedelta, timezone
    since = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat(timespec="seconds")
    rows = conn.execute("SELECT data, created_at FROM events WHERE type='job' AND created_at >= ? ORDER BY id", (since,)).fetchall()
    jobs: dict[str, dict] = {}
    for data, at in rows:
        d = json.loads(data)
        jobs[d["job_id"]] = {**jobs.get(d["job_id"], {}), **d, "updated_at": at}
    out = []
    for j in jobs.values():
        if j["status"] in ("started", "progress", "waiting") and not _alive(int(j.get("pid") or 0)):
            j["status"] = "stopped"
        out.append(j)
    order = {"progress": 0, "started": 0, "waiting": 1}
    out.sort(key=lambda j: j["updated_at"], reverse=True)          # newest first…
    return sorted(out, key=lambda j: order.get(j["status"], 2))    # …with running jobs on top
