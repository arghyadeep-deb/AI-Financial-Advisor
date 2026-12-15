"""007/011 handoff contracts; no consumer can turn partial declared facts into verified assets."""
import pytest
from sqlalchemy.orm import Session
from fastapi import HTTPException
from backend.services import portfolio_service as store, allocation_service as allocation
from tests.test_stage_e import DAY, book, observation, save_inputs, scenario


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    monkeypatch.setattr(store, 'today', lambda: DAY)


def test_consumers_source_revision_correction_and_historical_snapshot(db_engine, monkeypatch):
    monkeypatch.setenv('ALLOCATION_SANDBOX_ENABLED', 'true')
    with Session(db_engine) as db:
        save_inputs(db)
        plan = allocation.create_owned_scenario(db, 1, scenario())
        snapshots = [store.consumer_snapshot(db, 1, consumer=c) for c in ('007', '011')]
        for snap in snapshots:
            assert snap['value_paise'] == 100000 and snap['observation_date'] == DAY.isoformat()
            assert snap['projected'] is snap['verified_net_worth_eligible'] is False
            assert snap['returns_method'] == 'unavailable_without_dated_performance_evidence'
            assert snap['source_revision_vector']['quotes']['0']['version'] == 1
            assert not store.consumer_stale(db, 1, snap)
            with pytest.raises(HTTPException) as err:
                store.consumer_stale(db, 2, snap)
            assert err.value.status_code == 404
        store.write(db, 1, 'holdings', book(1, observations=[observation(price_paise=30000, price_version=2)]))
        assert all(store.consumer_stale(db, 1, snap) for snap in snapshots)
        assert allocation.read_owned_plan(db, 1, plan['id'])['stale']
        historical = store.valuation(db, 1, DAY, revision=1, details=True)
        assert historical['superseded'] and historical['total_value_paise'] == 100000
        assert historical['position_valuations'][0]['value_paise'] == 100000
        assert store.consumer_snapshot(db, 1, consumer='011')['value_paise'] == 75000


@pytest.mark.parametrize('changes', [dict(inventory_complete=False),
    dict(observations=[observation(price_paise=None)]),
    dict(observations=[observation(price_expires=DAY.isoformat(), price_date='2026-11-06')])])
def test_partial_inputs_never_become_complete_consumer_total(db_engine, changes):
    with Session(db_engine) as db:
        save_inputs(db)
        store.write(db, 1, 'holdings', book(1, **changes))
        for consumer in ('007', '011'):
            snap = store.consumer_snapshot(db, 1, consumer=consumer)
            assert snap['value_paise'] is None and snap['status'] != 'complete'
            assert not snap['public_eligible'] and not snap['projected']
        value = store.valuation(db, 1, DAY)
        assert value['absolute_gain_paise'] is None


def test_networth_reconciliation_blocks_duplicates_and_never_adds(db_engine):
    with Session(db_engine) as db:
        save_inputs(db)
        snap = store.consumer_snapshot(db, 1, consumer='011')
        key = 'folio-A/synthetic-A'
        none = store.networth_reconciliation(snap, ['mf-1'])
        assert none['positions'] == {key: 'identity_unreconciled'}
        assert none['blocked_reasons'] == ['identity_unreconciled'] and none['net_worth_addition_paise'] is None
        dup = store.networth_reconciliation(snap, ['mf-1'], {key: 'mf-1'})
        assert dup['positions'] == {key: 'duplicate_of_declared'} and dup['net_worth_addition_paise'] is None
        distinct = store.networth_reconciliation(snap, ['mf-1'], {key: None})
        assert distinct['positions'] == {key: 'owner_confirmed_distinct'} and not distinct['blocked_reasons']
        assert distinct['net_worth_addition_paise'] is None
        assert distinct['source_revision_vector'] == snap['source_revision_vector']
        with pytest.raises(HTTPException) as err:
            store.networth_reconciliation(snap, ['mf-1'], {key: 'unknown'})
        assert err.value.status_code == 422


def test_networth_reconciliation_ambiguous_and_partial(db_engine):
    with Session(db_engine) as db:
        save_inputs(db)
        store.write(db, 1, 'holdings', book(1, observations=[
            observation(), observation(instrument_id='synthetic-B', price_paise=None)]))
        snap = store.consumer_snapshot(db, 1, consumer='011')
        assert snap['status'] != 'complete' and snap['value_paise'] is None
        out = store.networth_reconciliation(snap, ['mf-1'], {'folio-A/synthetic-A': 'mf-1',
                                                             'folio-A/synthetic-B': 'mf-1'})
        assert set(out['positions'].values()) == {'ambiguous_identity'}
        assert 'identity_unreconciled' in out['blocked_reasons']
        assert out['blocked_reasons'][0].startswith('portfolio_coverage_') and out['net_worth_addition_paise'] is None


def test_source_date_future_and_correction_invalidate_without_fabricated_quote(db_engine, monkeypatch):
    from datetime import timedelta
    with Session(db_engine) as db:
        save_inputs(db)
        with pytest.raises(HTTPException) as err:
            store.consumer_snapshot(db, 1, consumer='011', as_of=DAY + timedelta(days=1))
        assert err.value.status_code == 422
        snap = store.consumer_snapshot(db, 1, consumer='007')
        store.write(db, 1, 'holdings', book(1, observations=[observation(price_paise=None)]))
        assert store.consumer_stale(db, 1, snap)
        after = store.consumer_snapshot(db, 1, consumer='007')
        assert after['value_paise'] is None and after['projected'] is False  # no carried-forward price
