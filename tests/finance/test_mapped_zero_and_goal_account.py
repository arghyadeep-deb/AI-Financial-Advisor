"""Zero in the unused debit/credit column, actionable CSV row errors, and optional goal funding account."""
import pytest
from pydantic import ValidationError

from backend.finance.importers import mapped
from backend.schemas.planning import Goal

MAP = mapped.Mapping(date_column=0, date_format='%Y-%m-%d', description_column=1,
                     amount_mode='debit_credit', debit_column=2, credit_column=3)


def run(csv_text):
    return mapped.preview(csv_text.encode(), MAP, max_rows=100, max_bytes=10_000)


HEAD = 'Date,Description,Debit,Credit,Balance\n'


@pytest.mark.parametrize('debit,credit', [('0', '100.00'), ('0.00', '100'), ('', '100'), ('100', '0'), ('100', '0.00'), ('100', '')])
def test_zero_or_blank_unused_column_accepted(debit, credit):
    r = run(HEAD + f'2025-01-05,Shop,{debit},{credit},500\n')
    assert r['ok'] and r['row_count'] == 1
    assert r['rows'][0]['amount_paise'] == (10000 if credit not in ('', '0', '0.00') else -10000)


def test_both_zero_or_both_filled_gives_actionable_error():
    r = run(HEAD + '2025-01-05,Shop,0,0.00,500\n2025-01-06,Shop,5,5,500\n')
    assert not r['ok']
    msgs = {e['line']: e['message'] for e in r['errors']}
    assert "Row 2" in msgs[2] and "column" in msgs[2] and 'empty or zero' in msgs[2]
    assert "Row 3" in msgs[3] and 'clear' in msgs[3]
    assert all(e['code'] == 'invalid_amount' for e in r['errors'])


def test_invalid_amount_names_header_column():
    r = run(HEAD + '2025-01-05,Shop,abc,,500\n')
    e = r['errors'][0]
    assert e['column'] == 'Debit' and "Row 2, column 'Debit'" in e['message']


def test_goal_account_is_optional():
    g = Goal(label='Trip', target_paise=100000, target_date='2030-01-01')
    assert g.funding_account_id is None
    assert Goal(label='Trip', target_paise=100000, target_date='2030-01-01', funding_account_id='x').funding_account_id == 'x'
