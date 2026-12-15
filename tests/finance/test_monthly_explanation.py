import pytest
from fastapi import HTTPException
from sqlalchemy.orm import Session
from agents.monthly_finance_graph import explain_report, category_suggestions
from agents.monthly_finance_explanation import explain
from backend.services import monthly_report_service as reports
from backend.schemas.statements import Operation
from backend.finance import ledger
from tests.test_stage_c_statements import synthetic_config, setup, imported, publish, op
from tests.test_stage_d import report


def test_owned_narrative_fallback_stale_and_frozen_export(db_engine):
    with Session(db_engine) as db:
        owner, account = setup(db)
        job = imported(db, owner, account)
        publish(db, owner, job)
        saved = report(db, owner, account)
        assert 'Shortfall: INR 10000.00.' in saved['snapshot']['narrative']
        before = reports.export_csv(db, owner.id, saved['id'])
        calls = []
        def selector(context):
            calls.append(context)
            return {'metric_ids': ['shortfall_paise']}
        result = explain_report(db, owner.id, saved['id'], selector=selector)
        assert result['narrative_status'] == 'model_ordered_facts'
        assert result['narrative_segments'][0]['value_paise'] == 1000000
        with pytest.raises(HTTPException) as err:
            explain_report(db, owner.id+1, saved['id'], selector=selector)
        assert err.value.status_code == 404 and len(calls) == 1
        assert category_suggestions(db, owner.id+1) == []
        ledger.reverse(db, owner.id, job.id, Operation(**op(job.revision)))
        assert explain_report(db, owner.id, saved['id'], selector=selector) == {
            'narrative_status': 'unavailable', 'reason': 'stale_sources'}
        assert len(calls) == 1
        assert reports.export_csv(db, owner.id, saved['id']) == before


def test_unknown_remains_unknown():
    result = explain({'selected_scope_complete': False, 'metrics': {'income_paise': None}})
    assert result['narrative_segments'][0]['value_paise'] is None
    assert 'unavailable' in result['narrative']
    assert 'incomplete' in result['narrative']
