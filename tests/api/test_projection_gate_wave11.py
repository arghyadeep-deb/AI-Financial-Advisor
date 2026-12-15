"""Real saved-result and nullable scenario boundaries for SOL-W11."""
from copy import deepcopy
from datetime import datetime
from uuid import uuid4

import pytest

from backend.models.models import Analysis
from engines.advice import projection_availability
from backend.services.output_guard import enforce
from tests.finance.test_money_correctness_wave11 import profile, snapshot
from tests.finance.test_analysis_api import save, user


def test_cached_legacy_simulation_uses_fresh_gate_with_positive_capacity(client):
    headers, owner = user(client)
    saved = save(client, headers, monthly_income=65000, monthly_expenses=55000,
                 existing_savings=330000, monthly_debt_payment=0)
    payload = {"simulation": {"current_trajectory": {"10": 111111},
                              "optimized_trajectory": {"10": 11824657},
                              "key_insight": "Start now to build Rs 1,18,24,657 in 10 years."}}
    before = deepcopy(payload)
    key = str(uuid4())
    with client.session_factory() as db:
        db.add(Analysis(id=key, user_id=owner, kind="simulation", status="complete",
                        profile_revision=saved["revision"], rule_version="legacy",
                        is_scenario=False, started_at=datetime(2026, 1, 1),
                        completed_at=datetime(2026, 1, 1), snapshot={"available_contribution_paise": 900000},
                        results=payload, section_status={"simulation": {"status": "complete"}}))
        db.commit()
    response = client.get("/analysis/last", headers=headers)
    assert response.status_code == 200, response.text
    sim = response.json()["results"]["simulation"]
    assert sim["projection"] == projection_availability({})
    fresh, _, _ = enforce(before, {}, snapshot(900000), profile(), {})
    assert sim["projection"] == fresh["simulation"]["projection"]
    assert "retirement_age" in sim["projection"]["missing_inputs"]
    assert sim["current_trajectory"] is sim["optimized_trajectory"] is None
    assert "11824657" not in str(sim) and "1,18,24,657" not in str(sim)
    assert response.json()["section_status"]["_meta"]["simulation"]["publication"]["stored_record_unchanged"]
    with client.session_factory() as db:
        assert db.get(Analysis, key).results == before


@pytest.mark.parametrize("payment", [None, "0.00"])
def test_scenario_explicit_null_payment_stays_unknown_without_mutating_profile(client, payment):
    headers, owner = user(client)
    saved = save(client, headers, monthly_income=65000, monthly_expenses=55000,
                 existing_savings=330000, existing_debts=100000, monthly_debt_payment=1000)
    response = client.post("/analysis", headers=headers, json={
        "analysis_type": "investment", "scenario": {"monthly_debt_payment": payment}})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["is_scenario"] is True
    snap = result["snapshot"]
    assert snap["monthly_debt_payment_paise"] == (None if payment is None else 0)
    assert snap["available_contribution_paise"] == (None if payment is None else 900000)
    with client.session_factory() as db:
        row = db.get(Analysis, result["analysis_id"])
        assert row.snapshot["monthly_debt_payment_paise"] == snap["monthly_debt_payment_paise"]
    current = client.get("/profile", headers=headers).json()
    assert current["revision"] == saved["revision"]
    assert current["monthly_debt_payment_paise"] == 100000


def test_unknown_sip_is_null_in_run_storage_and_saved_response(client):
    headers, owner = user(client)
    save(client, headers, monthly_income=65000, monthly_expenses=55000,
         existing_savings=330000, existing_debts=100000, monthly_debt_payment=None)
    response = client.post("/analysis", headers=headers, json={"analysis_type": "full"})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["errors"] == {}
    last = client.get("/analysis/last", headers=headers)
    assert last.status_code == 200, last.text
    with client.session_factory() as db:
        record = db.get(Analysis, result["analysis_id"])
        stored = {"snapshot": record.snapshot, "results": record.results}
    for view in (result, stored, last.json()):
        assert view["snapshot"]["available_contribution_paise"] is None
        assert view["results"]["investment"]["total_monthly_investment"] is None
        assert view["results"]["summary"]["key_numbers"]["recommended_sip"] is None
