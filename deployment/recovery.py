"""Offline SQLite restore drill helpers. Synthetic data only; no deployment.

Refuse overwrite and never restore over a live database. Production encrypted
backups and managed-key recovery are deliberately not represented by this helper.
"""
import sqlite3
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from backend.services.privacy.lifecycle import resume_delete

def backup(source, destination):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if not source.is_file() or destination.exists() or source == destination:
        raise ValueError('Existing source and unused destination required')
    # Exclusive creation prevents races from overwriting a different file.
    destination.touch(exist_ok=False)
    with sqlite3.connect(source.as_uri() + '?mode=ro', uri=True) as src, sqlite3.connect(destination) as dst:
        src.backup(dst)
        if dst.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise ValueError('Backup integrity failure')

def restore(source, destination, journal):
    if journal.path in {Path(source).resolve(), Path(destination).resolve()}:
        raise ValueError('Journal must be outside restore set')
    backup(source, destination)
    engine = create_engine('sqlite:///' + Path(destination).resolve().as_posix())
    try:
        with Session(engine) as db:
            journal.replay(db)
            for owner in journal.owners():
                resume_delete(db, owner, journal)
    finally:
        engine.dispose()


BACKUP_PATTERN = 'backup-*.sqlite'


def prune_backups(directory, retention_days, *, now=None, journal=None, dry_run=False):
    """Delete local drill backups older than `retention_days` (Config.BACKUP_RETENTION_DAYS).

    Only regular, non-symlink files named `backup-*.sqlite` directly inside
    `directory` are considered, so the suppression journal, restored copies and
    unrelated files are never touched. The journal path is refused as a target.
    Local synthetic mechanism; the retention period is PROPOSED, not approved.
    """
    import time
    if type(retention_days) is not int or not 1 <= retention_days <= 3650:
        raise ValueError('Retention days must be an integer from 1 to 3650')
    directory = Path(directory).resolve()
    if not directory.is_dir():
        raise ValueError('Backup directory must exist')
    cutoff = (time.time() if now is None else now) - retention_days * 86400
    removed = []
    for path in sorted(directory.glob(BACKUP_PATTERN)):
        if path.is_symlink() or not path.is_file() or (journal and path.resolve() == journal.path):
            continue
        if path.stat().st_mtime < cutoff:
            if not dry_run:
                path.unlink()
            removed.append(path.name)
    return removed
