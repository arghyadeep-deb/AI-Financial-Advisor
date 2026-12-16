"""QA: valid profiles must reach an analysis.

(i)  Zero income (a student with Rs0 income and Rs5,000 expenses) is a valid
     declared income: onboarding draft, saved profile and analysis accept it.
(ii) A blank optional balance (e.g. "Total outstanding debt") no longer blocks
     analysis: it is counted as 0 and disclosed; an explicit 0 is not "assumed".
"""
import uuid

import pytest

from backend.models.models import FinancialProfile

STUDENT = {
    "age": 19, "employment_type": "salaried",
    "monthly_income": "0", "monthly_expenses": "5000",
    "existing_savings": "0", "existing_investments": "0",
    "existing_debts": "0", "monthly_debt_payment": "0",
    "risk_tolerance": "low", "investment_horizon": "short",
}


def account(client):
    r = client.post("/auth/signup", json={"adult_confirmed": True,
        "email": f"zero-income-{uuid.uuid4().hex}@example.com",
        "full_name": "Synthetic Student", "password": "Correct-Horse-9"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}, r.json()["user_id"]


def test_onboarding_draft_accepts_zero_income_and_rejects_negative(client):
    h, _ = account(client)
    ok = client.put("/profile/onboarding", headers=h, json={
        "schema_version": 1, "expected_revision": 0,
        "completed_essential_steps": ["monthly_money"],
        "draft_essentials": {"monthly_income": "0", "monthly_expenses": "5000"}})
    assert ok.status_code == 200, ok.text
    assert ok.json()["draft_essentials"]["monthly_income"] == "0.00"
    bad = client.put("/profile/onboarding", headers=h, json={
        "schema_version": 1, "expected_revision": 1,
        "draft_essentials": {"monthly_income": "-1"}})
    assert bad.status_code == 422, bad.text


@pytest.mark.parametrize("kind", ["full", "health", "investment"])
def test_zero_income_profile_saves_and_runs_analysis(client, kind):
    h, _ = account(client)
    saved = client.post("/profile", headers=h, json=STUDENT)
    assert saved.status_code == 200, saved.text
    assert saved.json()["monthly_income_paise"] == 0 and saved.json()["needs_reentry"] == []
    # Saving it again later (Profile page) is also accepted.
    again = client.post("/profile", headers=h, json={**STUDENT, "monthly_expenses": "5500",
                                                     "expected_revision": 1})
    assert again.status_code == 200, again.text
    r = client.post("/analysis", headers=h, json={"analysis_type": kind})
    assert r.status_code == 200, r.text
    snap = r.json()["snapshot"]
    assert snap["income_paise"] == 0
    assert snap["shortfall_paise"] == 550_000
    assert snap["available_contribution_paise"] == 0
    assert r.json()["assumed_zero_inputs"] == []          # every balance was given explicitly


def test_negative_income_still_rejected(client):
    h, _ = account(client)
    r = client.post("/profile", headers=h, json={**STUDENT, "monthly_income": "-1"})
    assert r.status_code == 422


def test_blank_outstanding_debt_runs_analysis_with_disclosure(client):
    h, owner = account(client)
    profile = {**STUDENT, "age": 27, "monthly_income": "30000", "monthly_expenses": "18000",
               "existing_debts": "", "monthly_debt_payment": None}
    saved = client.post("/profile", headers=h, json=profile)
    assert saved.status_code == 200, saved.text
    assert saved.json()["existing_debts_paise"] is None      # still stored as unknown
    assert saved.json()["needs_reentry"] == []
    assert [n["field"] for n in saved.json()["assumed_zero_inputs"]] == ["existing_debts"]
    r = client.post("/analysis", headers=h, json={"analysis_type": "full"})
    assert r.status_code == 200, r.text
    notes = r.json()["assumed_zero_inputs"]
    assert [n["field"] for n in notes] == ["existing_debts"]
    assert "debt" in notes[0]["effect"].lower()
    assert r.json()["snapshot"]["income_paise"] == 3_000_000
    last = client.get("/analysis/last", headers=h).json()
    assert [n["field"] for n in last["assumed_zero_inputs"]] == ["existing_debts"]
    with client.session_factory() as db:
        assert db.query(FinancialProfile).filter_by(user_id=owner).one().existing_debts_paise is None


def test_explicit_zero_debt_is_not_reported_as_assumed(client):
    h, _ = account(client)
    saved = client.post("/profile", headers=h, json={**STUDENT, "monthly_income": "30000"})
    assert saved.status_code == 200, saved.text
    assert saved.json()["assumed_zero_inputs"] == []
    r = client.post("/analysis", headers=h, json={"analysis_type": "health"})
    assert r.status_code == 200 and r.json()["assumed_zero_inputs"] == []


def test_unverified_legacy_balance_still_requires_reentry(client):
    """A migrated value that could not be verified was really supplied: never 0."""
    h, owner = account(client)
    client.post("/profile", headers=h, json={**STUDENT, "monthly_income": "30000"})
    with client.session_factory() as db:
        row = db.query(FinancialProfile).filter_by(user_id=owner).one()
        row.existing_debts_paise = None                     # legacy float left in place
        db.commit()
    assert client.get("/profile", headers=h).json()["needs_reentry"] == ["existing_debts"]
    r = client.post("/analysis", headers=h, json={"analysis_type": "health"})
    assert r.status_code == 422 and "existing_debts" in r.json()["fields"]
