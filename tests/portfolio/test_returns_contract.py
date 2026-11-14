from datetime import date, timedelta
from decimal import Decimal
import pytest
from engines.portfolio.returns import compare_benchmark, xirr

START, END = date(2025, 1, 1), date(2026, 1, 1)
ACTUAL = ((START, -10000), (END, 11000))
BENCH = ((START, -10000), (END, 10500))


def compare(**changes):
    return compare_benchmark(**{**dict(portfolio_flows=ACTUAL, benchmark_flows=BENCH,
        currency='INR', benchmark_currency='INR', source_id='synthetic-index', source_version=1,
        corporate_actions_supported=True), **changes})


def test_independent_benchmark_ten_less_five_percent():
    result = compare()
    assert result['status'] == 'calculated'
    assert Decimal(result['excess_annual_rate']) == Decimal('.05')
    assert result['start_date'] == START.isoformat() and result['end_date'] == END.isoformat()
    assert result['source_version'] == 1


@pytest.mark.parametrize('changes', [dict(currency='USD'), dict(benchmark_currency='USD'),
    dict(source_id=None), dict(source_version=None), dict(source_version=True),
    dict(benchmark_flows=((START, -9999), (END, 10500))),
    dict(benchmark_flows=((START, -10000), (END+timedelta(days=1), 10500))),
    dict(benchmark_flows=()), dict(corporate_actions_supported=False)])
def test_noncomparable_or_missing_evidence_withheld(changes):
    result = compare(**changes)
    assert result['status'] == 'unavailable' and result['excess_annual_rate'] is None


@pytest.mark.parametrize('flows,reason', [
    (((START, -10000), (END, -100)), 'no_solution_or_multiple_roots_unsupported'),
    (((START, -10000), (END, 0)), 'no_solution_or_multiple_roots_unsupported'),
    (((START, -10000), (START, 11000)), 'distinct_ordered_dates_required'),
    (((START, -10000), (START+timedelta(days=1), 1000000000)), 'no_root_in_supported_domain')])
def test_no_solution_is_not_a_return(flows, reason):
    result = xirr(flows, corporate_actions_supported=True)
    assert result['annual_rate'] is None and result['reason'] == reason
