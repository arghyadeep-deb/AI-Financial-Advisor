"""Operations inside the web process, for hosts with no worker (Render free).

Runs the same tick as `python -m backend.workers.operations`, the statement reader (when imports are on), the
notification tick and, when live mail is set up, the mail outbox, once at start-up and then
every OPERATIONS_TICK_SECONDS while the process is awake. Retention itself is rate-limited in the database
(RETENTION_INTERVAL_SECONDS), so extra ticks or several instances do not repeat work. A failed tick is logged and retried.
On a host that sleeps, the first tick after wake-up catches up.
"""
import asyncio
import logging

from backend.core.config import config

log = logging.getLogger("advisor.operations")

# Upper bound per tick so one busy tick cannot hold the thread for long.
STATEMENTS_PER_TICK = 10
MAIL_PER_TICK = 20


def tick() -> dict:
    from backend.core.database import SessionLocal
    from backend.services.privacy.lifecycle import configured_journal
    from backend.workers import notifications, operations, statements
    result = {}
    with SessionLocal() as db:
        try:
            result["operations"] = operations.run_once(db, configured_journal())
        except Exception:
            log.exception("operations tick failed; will retry")
    if config.STATEMENT_IMPORT_ENABLED:
        result["statements"] = read_statements()
    with SessionLocal() as db:
        try:
            result["notifications"] = notifications.run_once(db)
        except Exception:
            db.rollback()
            log.exception("notifications tick failed; will retry")
    if config.reset_email_enabled:
        # No mail worker on free hosting: the mail outbox is sent from here.
        from backend.services.mail_service import deliver_pending
        result["mail"] = deliver_pending(SessionLocal, MAIL_PER_TICK)
    return result


def read_statements(limit: int = STATEMENTS_PER_TICK) -> int:
    """Read queued statement uploads; on a host with no worker nothing else would. Returns how many were read."""
    from backend.core.database import SessionLocal
    from backend.workers import statements
    processed = 0
    while processed < limit:
        with SessionLocal() as db:
            try:
                if not statements.run_once(db):
                    break
            except Exception:
                log.exception("statement read failed; the upload is retried or marked failed")
                break
        processed += 1
    return processed


def read_statements_soon() -> None:
    """Called after an upload so the user is not left waiting for the next tick (in-process hosts only)."""
    if config.OPERATIONS_IN_PROCESS and config.STATEMENT_IMPORT_ENABLED:
        read_statements()


async def run_forever() -> None:
    while True:
        try:
            await asyncio.to_thread(tick)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("operations loop error")
        await asyncio.sleep(config.OPERATIONS_TICK_SECONDS)
