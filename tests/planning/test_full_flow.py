"""Planning acceptance through persisted ledger, budget, goal and capacity services."""
import json
from pathlib import Path
import pytest
from sqlalchemy.orm import Session
from backend.core import telemetry
from backend.schemas import planning as p
from backend.services import planning_service as planning, planning_calculations as calculations
from tests.test_stage_c_statements import synthetic_config, setup, imported, publish
from tests.test_stage_d import write, report, future, ist_today

CASES = json.loads((Path(__file__).resolve().parents[2]/'evals/planning/acceptance-v1.json').read_text())['cases']


@pytest.mark.parametrize('case', CASES, ids=lambda c: c['id'])
def test_no_capacity_flow_preserves_golden_totals_and_private_trace(db_engine, case, synthetic_config, caplog):
    assert max(0, case['spending_paise'] - case['income_paise']) == case['shortfall_paise']
    marker = 'PRIVATE-PLANNING-FIXTURE'
    telemetry.events.clear()
    with Session(db_engine) as db:
        owner, account = setup(db)
        job = imported(db, owner, account)
        publish(db, owner, job)
        planning.write(db, owner.id, 'budget', write(p.BudgetWrite,
            {'month': '2026-01', 'lines': {'grocery': 500000}}))
        planning.write(db, owner.id, 'goal', write(p.GoalWrite,
            {'label': marker, 'target_paise': 1200000, 'target_date': ist_today().replace(year=ist_today().year+1),
             'funding_account_id': account.id}))
        current = report(db, owner, account)
        assert current['snapshot']['metrics']['shortfall_paise'] == 1000000
        request = future(db, owner, current['id'])
        request.update(income_paise=case['income_paise'], spending_paise=case['spending_paise'])
        view = calculations.goal_plan(db, owner.id, p.GoalPlan(**request, as_of=ist_today()))
        assert view['capacity']['available_paise'] == case['capacity_paise']
        assert sum(g['suggested_monthly_paise'] for g in view['goals']) == 0
        assert view['goals'][0]['status'] == 'shortfall'
        # Querying another owner cannot reveal the first owner's planning labels.
        assert planning.current(db, owner.id + 1) == []
    assert marker not in repr(list(telemetry.events)) + caplog.text
    assert all(set(span) <= set(telemetry.ALLOWED_META_KEYS) for span in telemetry.events)


def test_goal_without_account_saves_and_unknown_account_is_friendly(db_engine, synthetic_config):
    from fastapi import HTTPException
    with Session(db_engine) as db:
        owner, _account = setup(db)
        base = {'label': 'Trip', 'target_paise': 100000, 'target_date': ist_today().replace(year=ist_today().year+1)}
        row = planning.write(db, owner.id, 'goal', write(p.GoalWrite, dict(base)))
        assert row['data'].get('funding_account_id') is None
        with pytest.raises(HTTPException) as err:
            planning.write(db, owner.id, 'goal', write(p.GoalWrite, {**base, 'label': 'Trip 2', 'funding_account_id': 'My Savings'}))
        assert err.value.status_code == 404 and 'leave the account blank' in err.value.detail
