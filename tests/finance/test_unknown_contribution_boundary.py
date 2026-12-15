"""Persistent REVIEW-NOTHING probes: synthetic data, disabled providers, isolated DBs."""
from dataclasses import replace

import pytest

from backend.schemas.schemas import AnalysisResponse, LastAnalysisResponse
from backend.services.chat_service import deterministic_reply, snapshot_figures
from engines.cashflow import build_snapshot
from tests.finance.test_analysis_api import run, save, user
from tests.test_stage_c_statements import synthetic_config  # noqa: F401 — isolated synthetic storage fixture


@pytest.fixture
def unknown_snapshot():
    return build_snapshot({
        "income_paise": 10_000_000, "expenses_paise": 4_000_000,
        "savings_paise": 24_000_000, "investments_paise": 0,
        "debt_balance_paise": 50_000_000, "monthly_debt_payment_paise": None,
    })


def test_run_response_serializes_unknown_contribution_as_null(unknown_snapshot):
    response = AnalysisResponse(success=False, analysis_type="investment", results={},
                                snapshot=unknown_snapshot.to_dict()).model_dump(mode="json")
    assert "available_contribution_paise" in response["snapshot"]
    assert response["snapshot"]["available_contribution_paise"] is None
    assert response["snapshot"]["contribution_status"] == "unavailable"


def test_last_response_serializes_unknown_contribution_as_null(unknown_snapshot):
    response = LastAnalysisResponse(found=True, snapshot=unknown_snapshot.to_dict()).model_dump(mode="json")
    assert "available_contribution_paise" in response["snapshot"]
    assert response["snapshot"]["available_contribution_paise"] is None


def test_chat_unknown_fallback_reports_missing_input_not_zero(unknown_snapshot):
    reply = deterministic_reply("Fictional", unknown_snapshot)
    assert unknown_snapshot.contribution_reason in reply
    assert "monthly debt payment" in reply.lower()
    assert "nothing" not in reply.lower()
    assert "start sip" not in reply.lower()


def test_chat_unknown_receipt_keeps_unknown(unknown_snapshot):
    figures = {row["label"]: row for row in snapshot_figures(unknown_snapshot)}
    assert figures["Available to invest/month"]["value"] == "unknown"
    assert figures["Available to invest/month"]["status"] == "unknown"


def test_chat_ledger_unknown_fallback_preserves_uncertainty(unknown_snapshot):
    snap = replace(unknown_snapshot, coverage="observed_ledger;historical_month", as_of="2026-01",
                   contribution_reason="Historical surplus does not establish future income or investment capacity.")
    reply = deterministic_reply("Fictional", snap)
    assert snap.contribution_reason in reply
    assert "nothing" not in reply.lower()


def test_chat_missing_snapshot_requests_profile():
    reply = deterministic_reply("Fictional", None)
    assert "complete your profile" in reply.lower()
    assert "nothing" not in reply.lower()


@pytest.mark.parametrize("payment", [None, "omitted"])
def test_unknown_contribution_is_present_and_null_in_run_and_saved_http(client, payment):
    headers, _ = user(client)
    inputs = dict(monthly_income="100000", monthly_expenses="40000", existing_savings="240000",
                  existing_investments="0", existing_debts="500000")
    if payment is None:
        inputs["monthly_debt_payment"] = None
    save(client, headers, **inputs)
    result = run(client, headers, "investment")
    saved = client.get("/analysis/last", headers=headers)
    assert saved.status_code == 200
    for response in [result, saved.json()]:
        snap = response["snapshot"]
        assert "available_contribution_paise" in snap
        assert snap["available_contribution_paise"] is None
        assert snap["shortfall_paise"] == 0
        assert snap["contribution_status"] == "unavailable"
        assert "monthly_debt_payment" in snap["missing_inputs"]
        assert "monthly payment" in snap["contribution_reason"]
        assert response["results"]["investment"]["contribution"]["available_monthly_paise"] is None
        assert response["results"]["investment"]["monthly_sip_plan"] == []


def test_no_shortfall_observed_ledger_capacity_stays_null(client, synthetic_config):
    from backend.services.finance_snapshot_service import current_snapshot
    from tests.api.test_statements_reports_contract import account, confirm, process, report, upload
    from tests.test_stage_c_statements import load

    # Use the existing synthetic-only importer fixture with an independently chosen surplus.
    headers, owner = user(client)
    save(client, headers, monthly_income="100000", monthly_expenses="40000", existing_savings="240000",
         existing_debts="0", monthly_debt_payment="0")
    acct = account(client, headers)
    content = load().replace(b"45000", b"100000").replace(b"20000.00,10000.00", b"20000.00,65000.00")
    job = process(client, headers, upload(client, headers, acct["id"], content))
    confirm(client, headers, job)
    view = report(client, headers, [acct["id"]])
    assert view["snapshot"]["metrics"]["shortfall_paise"] == 0
    assert view["snapshot"]["metrics"]["recognized_surplus_paise"] == 4_500_000
    with client.session_factory() as db:
        snap = current_snapshot(db, owner)
        assert snap.coverage.startswith("observed_ledger")
        assert snap.available_contribution_paise is None
        assert snap.contribution_status == "unavailable"
        # Says why the amount is unknown (local e2e run, 14 Dec 2026: it said "Your profile figures drive the plan").
        assert "does not work out a monthly investment amount from bank entries" in snap.contribution_reason
        assert "replace the income and expenses in your profile" in snap.contribution_reason
        assert "Your profile figures drive the plan" not in snap.contribution_reason


def test_unverified_ledger_month_keeps_profile_figures(client, synthetic_config):
    """A month with an uncategorised row must not zero income or spending; the profile stays in charge."""
    from backend.services.finance_snapshot_service import current_snapshot, sources_changed, source_note
    from tests.api.test_statements_reports_contract import account, confirm, process, report, upload
    from tests.test_stage_c_statements import load

    headers, owner = user(client)
    save(client, headers, monthly_income="85000", monthly_expenses="52000", existing_savings="40000",
         existing_debts="0", monthly_debt_payment="0")
    acct = account(client, headers)
    content = load().replace(b"-55000.00,purchase", b"-55000.00,unknown")
    job = process(client, headers, upload(client, headers, acct["id"], content))
    confirm(client, headers, job)
    view = report(client, headers, [acct["id"]])
    assert view["snapshot"]["metrics"]["classification_complete"] is False
    with client.session_factory() as db:
        snap = current_snapshot(db, owner)
        assert not snap.coverage.startswith("observed_ledger")
        assert "ledger_month_unverified" in snap.coverage
        assert snap.income_paise == 85_000 * 100 and snap.expenses_paise == 52_000 * 100
        assert snap.source_revision_vector["ledger_report_id"] == view["id"]
        assert not sources_changed(db, owner, snap.to_dict())
        assert "January 2026" in source_note(snap)
