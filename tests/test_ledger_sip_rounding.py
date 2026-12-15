from decimal import Decimal

import pytest

from engines.investment_engine import InvestmentEngine


@pytest.mark.parametrize('amount', [43200, 43201, 1, 499, 200000])
def test_sip_rows_conserve_budget_and_stated_asset_split(amount):
    allocation = {'equity': 74, 'debt': 16, 'gold': 10}
    result = InvestmentEngine().build_sip_plan({
        'monthly_income': 100000, 'monthly_expenses': 40000,
        'existing_savings': 0, 'available_monthly_contribution': amount,
        'employment_type': 'salaried',
    }, allocation)
    rows = result['sip_plan']
    assert sum(r['monthly_amount'] for r in rows) == result['total_sip'] == amount
    for category, percent in [('Equity', 74), ('Fixed Income', 16), ('Gold', 10)]:
        actual = sum(r['monthly_amount'] for r in rows if r['category'].startswith(category))
        assert abs(Decimal(actual) - Decimal(amount) * percent / 100) < 1
    assert all(isinstance(r['monthly_amount'], int) and r['monthly_amount'] > 0 for r in rows)
    assert 'whole rupees' in result['rounding_note']


def test_sip_largest_remainder_ties_are_stable():
    from engines.investment_engine import apportion_rupees
    assert apportion_rupees(2, [1, 1, 1]) == [1, 1, 0]


@pytest.mark.parametrize('amount', [None, 0, -1])
def test_sip_unavailable_or_nonpositive_budget_has_no_rows(amount):
    result = InvestmentEngine().build_sip_plan({'available_monthly_contribution': amount},
                                              {'equity': 74, 'debt': 16, 'gold': 10})
    # Unavailable (None) budget stays unknown: total is null, not 0 (FR-15). Zero and negative
    # budgets still total 0. Updated because the old assertion pinned the zero-for-unknown defect.
    if amount is None:
        assert result['total_sip'] is None and result['sip_plan'] == []
    else:
        assert result['total_sip'] == 0 and result['sip_plan'] == []


def test_backend_defensive_sip_cap_conserves_whole_rupees():
    from backend.services.output_guard import _guard_investment
    from engines.cashflow import build_snapshot
    from dataclasses import replace
    snap = replace(build_snapshot({'income_paise': 10000000, 'expenses_paise': 1000000}),
                   available_contribution_paise=4320000)
    result = _guard_investment({'monthly_sip_plan': [
        {'instrument': str(i), 'monthly_amount': 20000} for i in range(7)]}, snap, {})
    assert result['total_monthly_investment'] == 43200
    assert [r['monthly_amount'] for r in result['monthly_sip_plan']] == [6172, 6172, 6172, 6171, 6171, 6171, 6171]


def test_model_written_sip_rows_are_replaced_by_engine_rows():
    from agents.investment_agent import _parse_response
    engine = InvestmentEngine()
    allocation = {'equity': 74, 'debt': 16, 'gold': 10}
    profile = {'age': 30, 'available_monthly_contribution': 43200}
    sip = engine.build_sip_plan(profile, allocation)
    result = _parse_response('{"monthly_sip_plan": [{"monthly_amount": 999999}]}', profile,
                             allocation, sip, {'optimized': {}}, {}, engine)
    assert result['monthly_sip_plan'] == sip['sip_plan']
    assert result['total_monthly_investment'] == 43200
    assert result['rounding_note'] == sip['rounding_note']


def test_sip_exact_decimal_string_budget_retains_existing_whole_rupee_boundary():
    result = InvestmentEngine().build_sip_plan({'available_monthly_contribution': '43200.99'},
                                              {'equity': 74, 'debt': 16, 'gold': 10})
    assert result['investable'] == result['total_sip'] == 43200
    assert sum(row['monthly_amount'] for row in result['sip_plan']) == 43200
