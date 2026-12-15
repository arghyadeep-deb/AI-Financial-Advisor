from dataclasses import replace

from backend.services.chat_service import snapshot_figures
from engines.cashflow import build_snapshot


def test_ledger_figure_receipt_preserves_mixed_and_partial_provenance():
    snap = build_snapshot({'income_paise': 4500000, 'expenses_paise': 5500000}, owner_id=1)
    snap = replace(snap, coverage='observed_ledger;partial_or_unverified;stale_sources',
                   as_of='2026-01', metric_provenance={'emergency_gap': 'profile_estimate_not_ledger_verified'})
    figures = {f['label']: f for f in snapshot_figures(snap)}
    assert figures['Monthly income']['source'] == 'observed_ledger'
    assert figures['Monthly income']['status'] == 'unverified'
    assert figures['Monthly income']['as_of'] == '2026-01'
    assert figures['Emergency fund gap']['source'] == 'declared_profile'
    assert figures['Emergency fund gap']['status'] != 'checked'


def test_missing_ledger_profile_does_not_invent_emergency_or_credit_figures():
    snap = build_snapshot({'income_paise': 4500000, 'expenses_paise': 5500000}, owner_id=1)
    snap = replace(snap, coverage='observed_ledger', profile_revision=None)
    figures = {f['label']: f for f in snapshot_figures(snap)}
    assert figures['Emergency fund gap']['value'] == 'unknown'
    assert figures['Emergency fund gap']['status'] == 'unknown'
    assert figures['Credit score']['value'] == 'unknown'
