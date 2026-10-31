"""Background worker process: `kbos worker` (compose service `worker`).

Claims runnable tasks (≤ max_parallel_tasks across all workers), runs each with a heartbeat that extends its lease,
and stops a task when its run is canceled. Crash-safe: an expired lease is reclaimed and resumes from its checkpoint.
"""

from __future__ import annotations

import asyncio
import logging
import os
import socket

from .scheduler import claim_next, execute_task, heartbeat

log = logging.getLogger("kbos.worker")


async def _run_with_heartbeat(svc, task: dict, worker_id: str) -> None:
    job = asyncio.create_task(execute_task(svc, task, worker_id))
    interval = max(1.0, svc.settings.runtime.lease_seconds / 3)
    while not job.done():
        done, _ = await asyncio.wait({job}, timeout=interval)
        if done:
            break
        if not heartbeat(svc, task["id"], worker_id, task.get("attempt")):
            log.info("task %s canceled or reclaimed — stopping this copy", task["id"])
            job.cancel()
    try:
        await job
    except asyncio.CancelledError:
        pass


async def worker_main(svc, once: bool = False, poll: float = 1.0, worker_id: str | None = None) -> None:
    worker_id = worker_id or f"{socket.gethostname()}-{os.getpid()}"
    log.info("worker %s started", worker_id)
    if not once:   # connectors' tool lists: refresh missing or day-old ones in the background (never blocks claiming)
        from ..connectors import refresh_stale
        refresher = asyncio.create_task(refresh_stale(svc.settings))   # noqa: F841 - held for the worker's lifetime
    running: set[asyncio.Task] = set()
    while True:
        while len(running) < svc.settings.runtime.max_parallel_tasks:
            task = claim_next(svc, worker_id)
            if task is None:
                break
            log.info("claimed %s (%s)", task["id"], task["role"])
            running.add(asyncio.create_task(_run_with_heartbeat(svc, task, worker_id)))
        if not running:
            if once:
                return
            await asyncio.sleep(poll)
            continue
        done, running = await asyncio.wait(running, timeout=poll, return_when=asyncio.FIRST_COMPLETED)
        for d in done:
            if d.exception():
                log.error("task crashed: %s", d.exception())


def run_worker(svc, once: bool = False) -> None:
    from ..logging_setup import setup_logging
    setup_logging()
    asyncio.run(worker_main(svc, once=once))
