"""Synthetic API regressions for unknown profile values and resumable onboarding."""
import uuid

import pytest

from backend.models.models import FinancialProfile, ProfileRevision
from backend.services.profile_service import profile_money, to_agent_dict


BASE = {
    "age": 30, "employment_type": "salaried",
    "monthly_income": "65000.00", "monthly_expenses": "55000.00",
    "existing_savings": "30000.00", "existing_investments": "0",
    "existing_debts": "0", "monthly_debt_payment": "0",
    "risk_tolerance": "moderate", "investment_horizon": "long",
}


def account(client):
    response = client.post("/auth/signup", json={"adult_confirmed": True, 
        "email": f"profile-contract-{uuid.uuid4().hex}@example.com",
        "full_name": "Synthetic Profile", "password": "Correct-Horse-9",
    })
    assert response.status_code == 200, response.text
    body = response.json()
    return {"Authorization": f"Bearer {body['access_token']}"}, body["user_id"]


@pytest.mark.parametrize("value", ["", "  ", None, "omitted"])
def test_blank_credit_spend_stays_unknown_end_to_end(client, value):
    headers, owner = account(client)
    payload = dict(BASE)
    if value != "omitted":
        payload["monthly_credit_spend"] = value
    saved = client.post("/profile", headers=headers, json=payload)
    assert saved.status_code == 200, saved.text
    for body in (saved.json(), client.get("/profile", headers=headers).json()):
        assert body["monthly_credit_spend"] is None
        assert body["monthly_credit_spend_paise"] is None
        assert "monthly_credit_spend" not in body["needs_reentry"]
    with client.session_factory() as db:
        row = db.query(FinancialProfile).filter_by(user_id=owner).one()
        assert row.monthly_credit_spend_paise is None
        assert row.monthly_credit_spend is None
        assert db.query(ProfileRevision).filter_by(user_id=owner).one().snapshot[
            "monthly_credit_spend_paise"] is None
        assert profile_money(row)["credit_spend_paise"] is None
        assert to_agent_dict(row)["monthly_credit_spend"] is None
    analysis = client.post("/analysis", headers=headers, json={"analysis_type": "health"})
    assert analysis.status_code == 200, analysis.text
    assert analysis.json()["snapshot"]["available_contribution_paise"] == 0
    assert client.get("/profile", headers=headers).json()["monthly_credit_spend_paise"] is None


def test_explicit_zero_and_exact_credit_spend_are_distinct_from_unknown(client):
    headers, _ = account(client)
    for value, expected, revision in [(None, None, 1), ("0", 0, 2),
                                      ("1,18,24,657.23", 1182465723, 3), ("", None, 4)]:
        saved = client.post("/profile", headers=headers,
                            json={**BASE, "monthly_credit_spend": value})
        assert saved.status_code == 200, saved.text
        assert saved.json()["monthly_credit_spend_paise"] == expected
        assert saved.json()["revision"] == revision


def test_optional_balances_and_score_can_be_unknown_without_zero_defaults(client):
    headers, owner = account(client)
    payload = {k: v for k, v in BASE.items() if k not in {
        "existing_savings", "existing_investments", "existing_debts", "monthly_debt_payment"}}
    payload["credit_score"] = " "
    saved = client.post("/profile", headers=headers, json=payload)
    assert saved.status_code == 200, saved.text
    for field in ("existing_savings", "existing_investments", "existing_debts", "monthly_debt_payment"):
        assert saved.json()[field] is None
        assert saved.json()[field + "_paise"] is None
    assert saved.json()["credit_score"] is None
    # Blank optional balances stay unknown in storage but no longer block analysis:
    # they are counted as 0 for the run and disclosed with what each affects.
    assert saved.json()["needs_reentry"] == []
    assert {n["field"] for n in saved.json()["assumed_zero_inputs"]} == {
        "existing_savings", "existing_investments", "existing_debts"}
    ran = client.post("/analysis", headers=headers, json={"analysis_type": "investment"})
    assert ran.status_code == 200, ran.text
    assert {n["field"] for n in ran.json()["assumed_zero_inputs"]} == {
        "existing_savings", "existing_investments", "existing_debts"}
    with client.session_factory() as db:
        row = db.query(FinancialProfile).filter_by(user_id=owner).one()
        assert row.existing_savings is None and row.existing_debts is None


def test_blank_investments_are_a_disclosed_zero_not_a_stored_zero(client):
    headers, owner = account(client)
    saved = client.post("/profile", headers=headers, json={**BASE, "existing_investments": None})
    assert saved.status_code == 200, saved.text
    with client.session_factory() as db:
        row = db.query(FinancialProfile).filter_by(user_id=owner).one()
        assert row.existing_investments_paise is None          # stored as unknown
        assert profile_money(row)["investments_paise"] == 0    # counted as 0 for analysis
    result = client.post("/analysis", headers=headers, json={"analysis_type": "health"})
    assert result.status_code == 200, result.text
    notes = result.json()["assumed_zero_inputs"]
    assert [n["field"] for n in notes] == ["existing_investments"]
    assert notes[0]["assumed"] == "0" and notes[0]["effect"]


def test_credit_analysis_with_unknown_spend_withholds_reward_estimates(client):
    headers, _ = account(client)
    saved = client.post("/profile", headers=headers, json={**BASE, "monthly_credit_spend": ""})
    assert saved.status_code == 200, saved.text
    result = client.post("/analysis", headers=headers, json={"analysis_type": "credit"})
    assert result.status_code == 200, result.text
    body = result.json()
    assert body["status"] in {"partial", "degraded"}
    assert body["results"]["credit"]["recommendations"] == []


@pytest.mark.parametrize("field", ["existing_savings", "existing_investments", "existing_debts",
                                   "monthly_debt_payment", "credit_score"])
def test_optional_blank_inputs_round_trip_as_unknown(client, field):
    headers, _ = account(client)
    result = client.post("/profile", headers=headers, json={**BASE, field: "  "})
    assert result.status_code == 200, result.text
    read = client.get("/profile", headers=headers).json()
    assert read[field] is None
    if field != "credit_score":
        assert read[field + "_paise"] is None


@pytest.mark.parametrize("field", ["monthly_income", "monthly_expenses"])
def test_required_money_blanks_are_rejected_without_saving_zero(client, field):
    headers, _ = account(client)
    result = client.post("/profile", headers=headers, json={**BASE, field: ""})
    assert result.status_code == 422, result.text
    assert client.get("/profile", headers=headers).status_code == 404


@pytest.mark.parametrize("value", ["abc", "-1", "1.001", "NaN", True, "100000000001"])
def test_invalid_optional_money_is_rejected(client, value):
    headers, _ = account(client)
    response = client.post("/profile", headers=headers, json={**BASE, "monthly_credit_spend": value})
    assert response.status_code == 422, response.text


def test_onboarding_progress_saves_before_profile_and_survives_reopen(client):
    headers, owner = account(client)
    initial = client.get("/profile/onboarding", headers=headers)
    assert initial.status_code == 200, initial.text
    assert initial.json()["revision"] == 0
    assert initial.json()["schema_version"] == 1
    assert initial.json()["completed_essential_steps"] == []
    assert initial.json()["updated_at"] is None
    payload = {"schema_version": 1, "expected_revision": 0,
               "completed_essential_steps": ["personal_details", "monthly_money"],
               "completed_optional_sections": ["goals"], "skipped_optional_sections": ["credit"]}
    saved = client.put("/profile/onboarding", headers=headers, json=payload)
    assert saved.status_code == 200, saved.text
    assert saved.json()["revision"] == 1 and saved.json()["updated_at"]
    assert client.get("/profile/onboarding", headers=headers).json() == saved.json()
    assert client.get("/profile", headers=headers).status_code == 404
    same = client.put("/profile/onboarding", headers=headers, json={**payload, "expected_revision": 1})
    assert same.json() == saved.json()
    assert client.post("/profile", headers=headers, json=BASE).status_code == 200
    assert client.get("/profile/onboarding", headers=headers).json() == saved.json()
    next_payload = {**payload, "expected_revision": 1, "skipped_optional_sections": [],
                    "completed_optional_sections": ["credit", "goals"]}
    updated = client.put("/profile/onboarding", headers=headers, json=next_payload)
    assert updated.json()["revision"] == 2
    assert updated.json()["skipped_optional_sections"] == []
    assert client.get("/profile", headers=headers).json()["revision"] == 1
    with client.session_factory() as db:
        assert db.query(ProfileRevision).filter_by(user_id=owner).count() == 1


def test_onboarding_progress_is_owner_scoped_and_rejects_stale_writes(client):
    first, _ = account(client)
    second, _ = account(client)
    payload = {"schema_version": 1, "expected_revision": 0,
               "completed_essential_steps": ["monthly_money"], "skipped_optional_sections": ["credit"]}
    assert client.put("/profile/onboarding", headers=first, json=payload).status_code == 200
    stale = client.put("/profile/onboarding", headers=first, json=payload)
    assert stale.status_code == 409, stale.text
    assert stale.json()["code"] == "onboarding_revision_conflict"
    assert client.get("/profile/onboarding", headers=second).json()["revision"] == 0
    assert client.put("/profile/onboarding", headers=second, json=payload).json()["revision"] == 1
    assert client.get("/profile/onboarding").status_code == 401
    assert client.put("/profile/onboarding", json=payload).status_code == 401


@pytest.mark.parametrize("invalid", [
    {"schema_version": 2}, {"completed_essential_steps": ["imaginary"]},
    {"skipped_optional_sections": ["monthly_money"]},
    {"completed_optional_sections": ["credit"], "skipped_optional_sections": ["credit"]},
    {"completed_essential_steps": ["monthly_money", "monthly_money"]},
    {"expected_revision": -1}, {"user_id": 123}, {"expected_revision": True},
])
def test_onboarding_progress_rejects_invalid_or_conflicting_states(client, invalid):
    headers, _ = account(client)
    response = client.put("/profile/onboarding", headers=headers,
                          json={"schema_version": 1, "expected_revision": 0, **invalid})
    assert response.status_code == 422, response.text


def test_onboarding_partial_essentials_reopen_exactly_without_creating_profile(client):
    headers, owner = account(client)
    draft = {"age": 30, "employment_type": "salaried", "monthly_income": "65000.23",
             "monthly_expenses": "55000.01", "existing_savings": "30000.09",
             "existing_investments": None, "existing_debts": "0.00",
             "monthly_debt_payment": None, "reserve_months": 6,
             "monthly_reserve_funding": "3000.07", "credit_score": None,
             "monthly_credit_spend": None, "financial_goals": None}
    payload = {"schema_version": 1, "expected_revision": 0,
               "draft_essentials": draft, "skipped_optional_sections": ["investment_preferences"]}
    saved = client.put("/profile/onboarding", headers=headers, json=payload)
    assert saved.status_code == 200, saved.text
    assert saved.json()["draft_essentials"] == draft
    assert saved.json()["skipped_optional_sections"] == ["investment_preferences"]
    assert client.get("/profile/onboarding", headers=headers).json() == saved.json()
    assert client.get("/profile/status", headers=headers).json() == {"exists": False, "revision": None}
    assert client.get("/profile", headers=headers).status_code == 404
    with client.session_factory() as db:
        assert db.query(FinancialProfile).filter_by(user_id=owner).count() == 0
        assert db.query(ProfileRevision).filter_by(user_id=owner).count() == 0
    same = client.put("/profile/onboarding", headers=headers,
                      json={**payload, "expected_revision": 1})
    assert same.json() == saved.json()
    other, _ = account(client)
    assert client.get("/profile/onboarding", headers=other).json()["draft_essentials"]["monthly_income"] is None
    stale = client.put("/profile/onboarding", headers=headers,
                       json={**payload, "draft_essentials": {"monthly_income": "1.00"}})
    assert stale.status_code == 409, stale.text
    assert stale.json()["code"] == "onboarding_revision_conflict"
    assert stale.json()["current_revision"] == 1
    assert client.get("/profile/onboarding", headers=headers).json() == saved.json()


@pytest.mark.parametrize("blank", [None, "", "  "])
def test_onboarding_draft_blanks_stay_null_and_explicit_zero_stays_zero(client, blank):
    headers, _ = account(client)
    draft = {"monthly_income": blank, "monthly_expenses": blank,
             "existing_savings": blank, "monthly_debt_payment": blank,
             "reserve_months": blank, "monthly_reserve_funding": blank,
             "existing_debts": "0"}
    saved = client.put("/profile/onboarding", headers=headers, json={
        "schema_version": 1, "expected_revision": 0, "draft_essentials": draft})
    assert saved.status_code == 200, saved.text
    read = client.get("/profile/onboarding", headers=headers).json()["draft_essentials"]
    for field in draft:
        assert read[field] == ("0.00" if field == "existing_debts" else None)
    assert read["existing_investments"] is None
    cleared = client.put("/profile/onboarding", headers=headers, json={
        "schema_version": 1, "expected_revision": 1})
    assert cleared.status_code == 200, cleared.text
    assert all(value is None for value in cleared.json()["draft_essentials"].values())


@pytest.mark.parametrize("field", ["risk_tolerance", "investment_horizon"])
def test_profile_creation_still_requires_preferences_after_draft_save(client, field):
    headers, _ = account(client)
    draft = client.put("/profile/onboarding", headers=headers, json={
        "schema_version": 1, "expected_revision": 0,
        "draft_essentials": {"monthly_income": "65000.00"},
        "skipped_optional_sections": ["investment_preferences"]})
    assert draft.status_code == 200, draft.text
    response = client.post("/profile", headers=headers,
                           json={key: value for key, value in BASE.items() if key != field})
    assert response.status_code == 422, response.text
    assert client.get("/profile", headers=headers).status_code == 404


@pytest.mark.parametrize("draft", [
    {"monthly_income": 65000.23}, {"monthly_income": 65000},
    {"monthly_income": True}, {"monthly_income": "-1"},
    {"monthly_expenses": "-1"}, {"existing_savings": "1.001"},
    {"monthly_reserve_funding": "NaN"}, {"existing_debts": "100000000001"},
    {"reserve_months": 6.5}, {"reserve_months": True}, {"reserve_months": 37},
    {"user_id": 123}, {"risk_tolerance": "moderate"},
])
def test_onboarding_draft_rejects_inexact_invalid_or_unknown_fields(client, draft):
    headers, _ = account(client)
    response = client.put("/profile/onboarding", headers=headers, json={
        "schema_version": 1, "expected_revision": 0, "draft_essentials": draft})
    assert response.status_code == 422, response.text
    assert client.get("/profile/onboarding", headers=headers).json()["revision"] == 0


def test_onboarding_credit_and_goals_survive_reopen_without_creating_profile(client):
    headers, owner = account(client)
    initial = client.get("/profile/onboarding", headers=headers).json()
    for field in ("credit_score", "monthly_credit_spend", "financial_goals"):
        assert initial["draft_essentials"][field] is None
    payload = {"schema_version": 1, "expected_revision": 0,
               "completed_optional_sections": ["credit", "goals"],
               "draft_essentials": {"credit_score": 740,
                                    "monthly_credit_spend": "1,18,24,657.23",
                                    "financial_goals": ["house", "retirement"]}}
    saved = client.put("/profile/onboarding", headers=headers, json=payload)
    assert saved.status_code == 200, saved.text
    draft = saved.json()["draft_essentials"]
    assert draft["credit_score"] == 740
    assert draft["monthly_credit_spend"] == "11824657.23"
    assert draft["financial_goals"] == ["house", "retirement"]
    assert client.get("/profile/onboarding", headers=headers).json() == saved.json()
    same = client.put("/profile/onboarding", headers=headers,
                      json={**payload, "expected_revision": 1})
    assert same.json() == saved.json()
    other, _ = account(client)
    assert client.get("/profile/onboarding", headers=other).json() == initial
    assert client.get("/profile/status", headers=headers).json() == {"exists": False, "revision": None}
    with client.session_factory() as db:
        assert db.query(FinancialProfile).filter_by(user_id=owner).count() == 0
        assert db.query(ProfileRevision).filter_by(user_id=owner).count() == 0
    assert client.post("/profile", headers=headers, json=BASE).status_code == 200
    assert client.get("/profile/onboarding", headers=headers).json() == saved.json()


@pytest.mark.parametrize("blank", [None, "", "  "])
def test_onboarding_credit_and_goals_blanks_remain_null_on_replacement(client, blank):
    headers, owner = account(client)
    saved = client.put("/profile/onboarding", headers=headers, json={
        "schema_version": 1, "expected_revision": 0,
        "draft_essentials": {"credit_score": 900, "monthly_credit_spend": "0",
                             "financial_goals": []}})
    assert saved.status_code == 200, saved.text
    assert saved.json()["draft_essentials"]["monthly_credit_spend"] == "0.00"
    assert saved.json()["draft_essentials"]["financial_goals"] == []
    cleared = client.put("/profile/onboarding", headers=headers, json={
        "schema_version": 1, "expected_revision": 1,
        "draft_essentials": {"credit_score": blank, "monthly_credit_spend": blank,
                             "financial_goals": blank}})
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["revision"] == 2
    assert client.get("/profile/onboarding", headers=headers).json() == cleared.json()
    with client.session_factory() as db:
        from backend.services.profile_onboarding_service import ProfileOnboardingProgress
        draft = db.get(ProfileOnboardingProgress, owner).progress["draft_essentials"]
        for field in ("credit_score", "monthly_credit_spend", "financial_goals"):
            assert cleared.json()["draft_essentials"][field] is None
            assert draft[field] is None


@pytest.mark.parametrize("value", [0, 299, 901, 740.0, 740.5, True, "740"])
def test_onboarding_credit_score_requires_explicit_bounded_integer(client, value):
    headers, _ = account(client)
    response = client.put("/profile/onboarding", headers=headers, json={
        "schema_version": 1, "expected_revision": 0, "draft_essentials": {"credit_score": value}})
    assert response.status_code == 422, response.text
    assert client.get("/profile/onboarding", headers=headers).json()["revision"] == 0


@pytest.mark.parametrize("value", [100.01, 100, True, "-1", "1.001", "NaN", "Infinity",
                                   "abc", "100000000001"])
def test_onboarding_credit_money_rejects_numeric_inexact_or_invalid_values(client, value):
    headers, _ = account(client)
    response = client.put("/profile/onboarding", headers=headers, json={
        "schema_version": 1, "expected_revision": 0,
        "draft_essentials": {"monthly_credit_spend": value}})
    assert response.status_code == 422, response.text
    assert client.get("/profile/onboarding", headers=headers).json()["revision"] == 0


@pytest.mark.parametrize("value", ["house", [1.25], [1], [None], {"house": "100.00"},
                                   ["house"] * 21])
def test_onboarding_goals_keep_existing_profile_list_contract(client, value):
    headers, _ = account(client)
    response = client.put("/profile/onboarding", headers=headers, json={
        "schema_version": 1, "expected_revision": 0,
        "draft_essentials": {"financial_goals": value}})
    assert response.status_code == 422, response.text
    assert client.get("/profile/onboarding", headers=headers).json()["revision"] == 0


def test_onboarding_credit_and_goals_reject_stale_revision_before_noop_or_clear(client):
    headers, _ = account(client)
    payload = {"schema_version": 1, "expected_revision": 0,
               "draft_essentials": {"credit_score": 300, "monthly_credit_spend": "0.01",
                                    "financial_goals": ["house"]}}
    saved = client.put("/profile/onboarding", headers=headers, json=payload)
    assert saved.status_code == 200, saved.text
    for stale_payload in (payload, {**payload, "draft_essentials": {}}):
        stale = client.put("/profile/onboarding", headers=headers, json=stale_payload)
        assert stale.status_code == 409, stale.text
        assert stale.json()["code"] == "onboarding_revision_conflict"
        assert stale.json()["current_revision"] == 1
    assert client.get("/profile/onboarding", headers=headers).json() == saved.json()
    cleared = client.put("/profile/onboarding", headers=headers,
                         json={"schema_version": 1, "expected_revision": 1})
    assert cleared.status_code == 200, cleared.text
    assert all(value is None for value in cleared.json()["draft_essentials"].values())


@pytest.mark.parametrize("field", ["risk_tolerance", "investment_horizon"])
def test_credit_and_goals_draft_does_not_supply_required_profile_preferences(client, field):
    headers, _ = account(client)
    saved = client.put("/profile/onboarding", headers=headers, json={
        "schema_version": 1, "expected_revision": 0,
        "draft_essentials": {"credit_score": 740, "monthly_credit_spend": "100.01",
                             "financial_goals": ["retirement"]},
        "completed_optional_sections": ["credit", "goals"],
        "skipped_optional_sections": ["investment_preferences"]})
    assert saved.status_code == 200, saved.text
    response = client.post("/profile", headers=headers,
                           json={key: value for key, value in BASE.items() if key != field})
    assert response.status_code == 422, response.text
    assert any(error["field"] == field and error["type"] == "missing"
               for error in response.json()["field_errors"])
    assert client.get("/profile/status", headers=headers).json() == {"exists": False, "revision": None}
    assert client.get("/profile/onboarding", headers=headers).json() == saved.json()
