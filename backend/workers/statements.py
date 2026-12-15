"""Explicit offline worker CLI. Run with synthetic storage and keys configured."""
from backend.workers import queue
from agents.monthly_finance_graph import run_claimed


def run_once(db, *, scanner_available=True, scanner=None):
    from backend.core.operations import heartbeat
    heartbeat(db, 'statements')
    db.commit()
    claimed = queue.claim(db, kind='statement')
    if claimed is None:
        return False
    try:
        options = {'scanner_available': scanner_available}
        if scanner is not None:
            options['scanner'] = scanner
        run_claimed(db, *claimed, **options)
    except Exception:
        db.rollback()
        queue.fail(db, *claimed)
        raise
    return True


if __name__ == '__main__':
    import argparse
    import time
    from backend.core.database import SessionLocal
    parser = argparse.ArgumentParser(description='Synthetic statement worker')
    parser.add_argument('--loop', action='store_true')
    args = parser.parse_args()
    while True:
        with SessionLocal() as db:
            try:
                run_once(db)
            except Exception:
                # Safe metadata only; run_once already rolled back and retried.
                print('statement_worker_attempt_failed', flush=True)
        if not args.loop:
            break
        time.sleep(5)
