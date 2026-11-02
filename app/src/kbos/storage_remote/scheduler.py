"""Background loop started by `kbos up` (embedded mode): every 10 minutes, one `sync_pass` in a thread.

Does nothing — not even a Job — while Telegram storage is off or there's no work.
"""

from __future__ import annotations

import asyncio
import logging

from .archive import sync_pass
from .store import enabled

log = logging.getLogger("kbos.storage_remote")
INTERVAL_S = 600


async def storage_loop(svc, interval: float = INTERVAL_S) -> None:
    await asyncio.sleep(60)                    # let startup (and the worker) settle first
    while True:
        if enabled(svc.settings):
            try:
                await asyncio.to_thread(sync_pass, svc)
            except Exception as exc:  # noqa: BLE001 - a failed pass is reported by its Job; try again next time
                log.warning("telegram storage pass failed: %s", exc)
        await asyncio.sleep(interval)
