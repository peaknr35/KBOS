"""The automatic part, each step a visible Job: archive finished runs, nightly DB snapshot, evict old local run folders,
and restore an evicted run transparently when something opens it.
"""

from __future__ import annotations

import logging
import shutil
import sqlite3
import tempfile
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ..jobs import Job
from .store import RemoteStore, enabled

log = logging.getLogger("kbos.storage_remote")

KEEP_BACKUPS = 30
EVICT_AFTER_DAYS = 7
BACKUP_EVERY_HOURS = 23          # "nightly": one snapshot a day, taken at/after BACKUP_HOUR local time
BACKUP_HOUR = 3                  # after the 2:00 AM nightly sync
FINISHED = ("done", "failed", "canceled")


def store_for(svc) -> RemoteStore:
    st = getattr(svc, "_remote_store", None)
    if st is None:
        st = svc._remote_store = RemoteStore(svc.db, svc.settings.data_dir, transport=getattr(svc, "telegram_transport", None), settings=svc.settings)
    return st


def runs_dir(data_dir: Path) -> Path:
    return Path(data_dir) / "runs"


def _ago(iso: str | None) -> timedelta:
    if not iso:
        return timedelta(0)
    t = datetime.fromisoformat(iso)
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) - t


def _newest_mtime(folder: Path) -> float:
    return max((p.stat().st_mtime for p in folder.rglob("*") if p.is_file()), default=folder.stat().st_mtime)


def _zip_folder(folder: Path, out: Path) -> None:
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(folder.rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(folder).as_posix())


def _unzip_safely(blob: Path, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    root = dest.resolve()
    with zipfile.ZipFile(blob) as z:
        for info in z.infolist():
            target = (dest / info.filename).resolve()
            if root != target and root not in target.parents:
                raise ValueError(f"unsafe path in archive: {info.filename}")
        z.extractall(dest)


# ---------------------------------------------------------------- archive runs
def runs_to_archive(svc) -> list[str]:
    """Finished runs with a local folder that has no archive yet (or changed since it was archived)."""
    st, base = store_for(svc), runs_dir(svc.settings.data_dir)
    out = []
    q = f"SELECT id FROM runs WHERE status IN ({','.join('?' * len(FINISHED))}) ORDER BY COALESCE(finished_at, updated_at)"
    for (run_id,) in svc.db.conn.execute(q, FINISHED).fetchall():
        folder = base / run_id
        if not folder.is_dir():
            continue
        prev = st.latest_for("run", run_id)
        if prev is None or _newest_mtime(folder) > float(prev["meta"].get("mtime", 0)) + 1:
            out.append(run_id)
    return out


def archive_runs(svc, run_ids: list[str] | None = None) -> list[dict]:
    if not enabled(svc.settings):
        return []
    todo = runs_to_archive(svc) if run_ids is None else run_ids
    if not todo:
        return []
    st, base, done = store_for(svc), runs_dir(svc.settings.data_dir), []
    with Job(svc, "Archive runs to Telegram", total=len(todo), unit="runs", kind="storage") as job:
        for n, run_id in enumerate(todo):
            folder = base / run_id
            job.progress(n, current=run_id, force=True)
            with tempfile.TemporaryDirectory(dir=st._tmp_dir()) as d:
                z = Path(d) / f"{run_id}.zip"
                mtime = _newest_mtime(folder)
                _zip_folder(folder, z)
                done.append(st.upload_file(z, name=f"run {run_id}.zip", kind="run", ref=run_id, meta={"mtime": mtime}))
        job.progress(len(todo), force=True)
    return done


# ---------------------------------------------------------------- DB snapshot
def pending_dir(svc) -> Path:
    """Where a snapshot waits while it uploads: kept across restarts, so an upload resumes instead of starting over."""
    return Path(svc.settings.data_dir) / "backups" / "telegram-pending"


def pending_backup(svc) -> Path | None:
    snaps = sorted(pending_dir(svc).glob("kbos-*.sqlite.gz"))
    return snaps[-1] if snaps else None


def _snapshot(svc, out: Path) -> None:
    """A consistent copy via SQLite's backup API, gzip-compressed (a text-heavy database shrinks several times)."""
    import gzip
    raw = out.with_name(out.name.removesuffix(".gz") + ".part")
    from ..storage.db import backup_file
    backup_file(svc.db.conn, raw)              # an encrypted database's snapshot stays encrypted (M62)
    part = out.with_name(out.name + ".part")
    with raw.open("rb") as src, gzip.open(part, "wb", compresslevel=6) as gz:
        shutil.copyfileobj(src, gz, 4 << 20)
    part.replace(out)
    raw.unlink(missing_ok=True)


def backup_db(svc, only_if_due: bool = False) -> dict | None:
    """Snapshot (compressed) → upload (resumable) → pin the recovery manifest; keeps the newest KEEP_BACKUPS.
    Only the snapshot takes the one-job-at-a-time slot: the upload reads a file on disk and talks to Telegram, so it
    runs beside imports, embedding and sleep instead of holding them up for hours, and a restart carries on from the
    last chunk sent. only_if_due (the scheduler): re-checked once the slot is ours, so a queued pass can't start a
    second backup the moment the first is recorded."""
    if not enabled(svc.settings):
        return None
    st = store_for(svc)
    snap = pending_backup(svc)
    if snap is None:
        with Job(svc, "Snapshot database for Telegram", total=1, unit="steps", kind="storage") as job:
            if only_if_due and not backup_due(svc):
                job.log("a backup was just taken; skipping this one")
                return None
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
            pending_dir(svc).mkdir(parents=True, exist_ok=True)
            snap = pending_dir(svc) / f"kbos-{stamp}.sqlite.gz"
            _snapshot(svc, snap)
            job.progress(1, current=f"snapshot taken, {snap.stat().st_size / 1e9:.1f} GB compressed", force=True)
    stamp = snap.name.removeprefix("kbos-").removesuffix(".sqlite.gz")
    resume = snap.with_name(snap.name + ".upload.json")
    total = max(1, -(-snap.stat().st_size // st.chunk_size))
    if not _claim_upload(snap):                  # another process (the scheduler, or `kbos store backup`) is sending it
        return None
    try:
        rec = _send(svc, st, snap, stamp, resume, total)
    finally:
        snap.with_name(snap.name + ".lock").unlink(missing_ok=True)
    snap.unlink(missing_ok=True)
    return rec


def _claim_upload(snap: Path) -> bool:
    import os

    from ..jobs import _alive
    lock = snap.with_name(snap.name + ".lock")
    for _ in range(2):
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            return True
        except FileExistsError:
            try:
                pid = int(lock.read_text(encoding="utf-8") or 0)
            except (OSError, ValueError):
                pid = 0
            if _alive(pid):
                return False
            lock.unlink(missing_ok=True)           # left by a process that was stopped: take over
    return False


def _send(svc, st, snap: Path, stamp: str, resume: Path, total: int) -> dict:
    with Job(svc, "Upload backup to Telegram", total=total, unit="chunks", kind="storage", exclusive=False) as job:
        rec = st.upload_file(snap, name=snap.name, kind="db_backup", ref=stamp, meta={"compressed": "gzip"}, resume=resume,
                             on_chunk=lambda i, t: job.progress(i, current=f"chunk {i}/{t}"))
        if not st.pin_manifest(rec):
            job.log("couldn't pin the recovery manifest — give the bot the channel's \"Edit messages\" admin right")
        old = st.list("db_backup", limit=10_000)[KEEP_BACKUPS:]
        for f in old:
            st.forget(f["id"])
        job.progress(total, force=True)
        if old:
            job.log(f"dropped {len(old)} old snapshot(s), keeping {KEEP_BACKUPS}")
    return rec


def leftover_snapshots(svc) -> list[Path]:
    """Full database copies left in data/tmp by backups that were cut off before this fix (each up to the DB's size)."""
    return sorted(Path(svc.settings.data_dir).glob("tmp/tmp*/kbos-*.sqlite"))


def backup_running(svc) -> bool:
    from ..jobs import current_jobs
    return any(j.get("kind") == "storage" and j.get("status") in ("started", "progress", "waiting")
               for j in current_jobs(svc.db.conn, hours=72))


def remove_leftovers(svc) -> tuple[int, int]:
    """Delete the leftover copies (never while a backup job runs). Returns (files, bytes)."""
    if backup_running(svc):
        raise RuntimeError("a backup is running: try again when the Jobs screen shows it finished or stopped")
    n = size = 0
    for p in leftover_snapshots(svc):
        size += p.stat().st_size
        for extra in p.parent.glob(p.name + "*"):
            extra.unlink(missing_ok=True)
        n += 1
        try:
            p.parent.rmdir()
        except OSError:
            pass
    return n, size


def backup_due(svc, now: datetime | None = None) -> bool:
    if pending_backup(svc) is not None:          # an upload stopped part-way (a restart): finish it first
        return True
    now = now or datetime.now()
    last = store_for(svc).list("db_backup", limit=1)
    if last and _ago(last[0]["created_at"]) < timedelta(hours=BACKUP_EVERY_HOURS):
        return False
    return now.hour >= BACKUP_HOUR or not last


# ---------------------------------------------------------------- eviction + restore
def runs_to_evict(svc, days: int = EVICT_AFTER_DAYS) -> list[tuple[str, dict]]:
    st, base, out = store_for(svc), runs_dir(svc.settings.data_dir), []
    q = f"SELECT id, COALESCE(finished_at, updated_at) t FROM runs WHERE status IN ({','.join('?' * len(FINISHED))})"
    for run_id, t in svc.db.conn.execute(q, FINISHED).fetchall():
        folder = base / run_id
        if not folder.is_dir() or _ago(t) < timedelta(days=days):
            continue
        rec = st.latest_for("run", run_id)
        if rec and _newest_mtime(folder) <= float(rec["meta"].get("mtime", 0)) + 1:   # archive is up to date
            out.append((run_id, rec))
    return out


def evict_runs(svc, days: int = EVICT_AFTER_DAYS) -> list[str]:
    """Remove local folders of archived runs finished more than `days` ago. They come back on open."""
    if not enabled(svc.settings):
        return []
    todo = runs_to_evict(svc, days)
    if not todo:
        return []
    st, base = store_for(svc), runs_dir(svc.settings.data_dir)
    with Job(svc, "Free disk: evict archived runs", total=len(todo), unit="runs", kind="storage") as job:
        for n, (run_id, rec) in enumerate(todo):
            shutil.rmtree(base / run_id)
            st.set_local_state(rec["id"], "evicted")
            job.progress(n + 1, current=run_id, force=True)
    return [r for r, _ in todo]


def ensure_run_local(db, data_dir: Path, run_id: str, transport=None) -> bool:
    """If `data/runs/<run_id>/` was evicted, bring it back from Telegram. True when the folder is (now) there."""
    folder = runs_dir(data_dir) / run_id
    if folder.is_dir():
        return True
    st = RemoteStore(db, data_dir, transport=transport)
    rec = st.latest_for("run", run_id)
    if rec is None or not st.enabled:
        return False
    with tempfile.TemporaryDirectory(dir=st._tmp_dir()) as d:
        z = st.restore_to(rec["id"], Path(d) / "run.zip")
        staging = Path(d) / "out"
        _unzip_safely(z, staging)
        shutil.move(str(staging), str(folder))
    st.set_local_state(rec["id"], "local")
    log.info("restored evicted run %s from Telegram", run_id)
    return True


def restore_file(svc, file_id: str, out: Path | None = None) -> Path:
    """`kbos store restore <id>`: runs go back to data/runs/<id>/, anything else to `out` (default data/restored/)."""
    st = store_for(svc)
    f = st.get(file_id)
    if f is None:
        raise KeyError(file_id)
    with Job(svc, f"Restore {f['name']}", total=len(f["chunks"]), unit="chunks", kind="storage") as job:
        if f["kind"] == "run" and out is None:
            folder = runs_dir(svc.settings.data_dir) / f["ref"]
            if folder.exists():
                shutil.rmtree(folder)
            ensure_run_local(svc.db, svc.settings.data_dir, f["ref"], transport=getattr(svc, "telegram_transport", None))
            return folder
        target = out or Path(svc.settings.data_dir) / "restored" / f["name"].removesuffix(".gz")   # snapshots unpack on restore
        return st.restore_to(file_id, target, on_chunk=lambda i, t: job.progress(i, force=True))


# ---------------------------------------------------------------- one pass (scheduler + `kbos store sync`)
def sync_pass(svc, backup: bool | None = None) -> dict:
    """Archive → (nightly) backup → evict. Each step only opens a Job when it has work."""
    if not enabled(svc.settings):
        return {"enabled": False}
    out = {"archived": [r["ref"] for r in archive_runs(svc)]}
    if backup if backup is not None else backup_due(svc):
        rec = backup_db(svc, only_if_due=backup is None)
        out["backup"] = rec and rec["id"]
    out["evicted"] = evict_runs(svc)
    return out


__all__ = ["archive_runs", "backup_db", "backup_due", "ensure_run_local", "evict_runs", "restore_file", "runs_to_archive",
           "runs_to_evict", "store_for", "sync_pass"]
