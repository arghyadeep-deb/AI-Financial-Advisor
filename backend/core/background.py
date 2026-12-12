"""Operations inside the web process, for hosts with no worker (Render free).

Runs the same tick as `python -m backend.workers.operations` plus the notification tick, once at start-up and then
every OPERATIONS_TICK_SECONDS while the process is awake. Retention itself is rate-limited in the database
(RETENTION_INTERVAL_SECONDS), so extra ticks or several instances do not repeat work. A failed tick is logged and retried.
On a host that sleeps, the first tick after wake-up catches up.
"""
import asyncio
import logging

from backend.core.config import config

log = logging.getLogger("advisor.operations")


def tick() -> dict:
    from backend.core.database import SessionLocal
    from backend.services.privacy.lifecycle import configured_journal
    from backend.workers import notifications, operations
    result = {}
    with SessionLocal() as db:
        try:
            result["operations"] = operations.run_once(db, configured_journal())
        except Exception:
            log.exception("operations tick failed; will retry")
    with SessionLocal() as db:
        try:
            result["notifications"] = notifications.run_once(db)
        except Exception:
            db.rollback()
            log.exception("notifications tick failed; will retry")
    return result


async def run_forever() -> None:
    while True:
        try:
            await asyncio.to_thread(tick)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("operations loop error")
        await asyncio.sleep(config.OPERATIONS_TICK_SECONDS)
