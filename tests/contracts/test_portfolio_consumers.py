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
