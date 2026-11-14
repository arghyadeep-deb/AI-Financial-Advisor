"""Versioned inventory; additions require an explicit reviewed catalog change.

This describes local synthetic defaults. It does not approve legal retention.
Existing lifecycle hooks remain the sole purge implementation.
"""
import json
from pathlib import Path
from backend.models.models import Base
from backend.core import owned_stores
from backend.services import profile_onboarding_service  # noqa: F401; registers its owned model

CATALOG = Path(__file__).resolve().parents[2] / 'docs/privacy/data-inventory.json'


def load(path=CATALOG):
    catalog = json.loads(Path(path).read_text(encoding='utf-8'))
    validate(catalog)
    return catalog


def validate(catalog, *, model_tables=None):
    tables = set(Base.metadata.tables) if model_tables is None else set(model_tables)
    entries = catalog['entries']
    names = [entry['surface'] for entry in entries]
    if len(names) != len(set(names)):
        raise ValueError('Duplicate inventory surface')
    covered = {e['surface'] for e in entries if e['kind'] == 'table'}
    if tables != covered:
        raise ValueError('Inventory model coverage differs: ' + ','.join(sorted(tables ^ covered)))
    hooks = set(owned_stores._registry)
    for entry in entries:
        if any(not entry.get(field) for field in ('owner', 'purpose', 'retention', 'purge_hook', 'processor', 'location')):
            raise ValueError('Incomplete inventory entry')
        retention = entry['retention']
        if retention['status'] != 'proposed_local_default' or retention['trigger'] not in {
                'account_deletion', 'expiry', 'process_exit', 'operator_review'}:
            raise ValueError('Unapproved retention configuration')
        seconds = retention.get('seconds')
        if seconds is not None and (type(seconds) is not int or seconds <= 0):
            raise ValueError('Invalid retention duration')
        hook = entry['purge_hook']
        if hook.startswith('owned_store:') and hook.split(':', 1)[1] not in hooks:
            raise ValueError('Unknown purge hook')
    return True


def retention(surface, *, catalog=None):
    """Resolve explicit per-surface settings; unknown surfaces never default."""
    catalog = load() if catalog is None else catalog
    validate(catalog)
    for entry in catalog['entries']:
        if entry['surface'] == surface:
            return dict(entry['retention'])
    raise ValueError('Uninventoried storage surface')
