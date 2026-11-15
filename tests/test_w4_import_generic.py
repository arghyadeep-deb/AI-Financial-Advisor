"""W4: bank-independent import behaviour on FICTIONAL fixtures only (tests/fixtures/statements/).

Nothing here recognises a real bank layout; T201/T205 stay pending on an authorised redacted sample.
"""
import pytest
from sqlalchemy.orm import Session
from backend.core.config import config
from backend.finance.importers import mapped
from backend.finance.importers.synthetic import parse, ParseError
from backend.models.models import LedgerEntry
from backend.schemas.statements import ReportCreate
from backend.services import monthly_report_service as reports
from tests.test_stage_c_platform import auth
from tests.test_stage_c_statements import FIXTURES, synthetic_config, load, setup, imported, publish  # noqa: F401
from tests.test_stage_l import SIGNED, DC, body, account

GEN = FIXTURES / 'generic'
TOTAL = 10000050 - 250025 - 1000     # signed_dmy.csv net paise


def gen(name):
    return (GEN / name).read_bytes()


def run(name, mapping=None, **kw):
    return mapped.preview(gen(name), mapped.Mapping(**(mapping or SIGNED)), max_rows=100, max_bytes=100000, **kw)


# ---- canonical grammar: parser-level rejection, one fixture per case ----------------------------------------
@pytest.mark.parametrize('name,code', [
    ('out_of_period.csv', 'out_of_period'), ('ambiguous_date.csv', 'invalid_date'),
    ('three_decimals.csv', 'invalid_statement'), ('one_balance_missing.csv', 'missing_balance'),
    ('direction_conflict.csv', 'invalid_direction'), ('duplicate_reference.csv', 'duplicate_reference'),
    ('zero_amount.csv', 'invalid_row')])
def test_canonical_fixture_rejections(name, code):
    with pytest.raises(ParseError, match=code):
        parse(load(name), 100, 10000)


@pytest.mark.parametrize('name,diff', [('month_boundary.csv', 0), ('leap_day.csv', 0), ('unverified_balances.csv', None),
                                       ('overlap_earlier_period.csv', 0), ('overlap_later_period.csv', 0)])
def test_canonical_fixture_acceptance_and_exact_reconciliation(name, diff):
    result = parse(load(name), 100, 10000)
    assert result['difference_paise'] == diff
    assert all(isinstance(r['amount_paise'], int) for r in result['rows'])


def test_missing_balances_are_unknown_not_zero():
    result = parse(load('unverified_balances.csv'), 100, 10000)
    assert result['opening_paise'] is None and result['closing_paise'] is None and result['difference_paise'] is None


# ---- month boundary and overlapping periods through the ledger ----------------------------------------------
def test_month_end_rows_land_in_their_own_month_and_leap_day_is_valid(db_engine):
    with Session(db_engine) as db:
        owner, acct = setup(db)
        job = imported(db, owner, acct, load('month_boundary.csv'))
        assert (job.start_date, job.end_date, job.difference_paise) == ('2026-01-01', '2026-02-28', 0)
        publish(db, owner, job)
        for month, spend in (('2026-01', 100000), ('2026-02', 50000)):
            snap = reports.create(db, owner.id, ReportCreate(month=month, account_ids=[acct.id],
                                                             expected_vector=reports.vector(db, owner.id)))['snapshot']
            assert snap['metrics']['spending_paise'] == spend
        leap = imported(db, owner, acct, load('leap_day.csv'))
        assert leap.error_code is None and leap.end_date == '2024-02-29'


def test_overlapping_periods_with_stable_references_do_not_double_count(db_engine):
    with Session(db_engine) as db:
        owner, acct = setup(db)
        publish(db, owner, imported(db, owner, acct, load('overlap_earlier_period.csv')))
        publish(db, owner, imported(db, owner, acct, load('overlap_later_period.csv')))
        assert db.query(LedgerEntry).filter_by(active=True).count() == 2   # P-1 corroborated, P-2 added


def test_unverified_balances_need_explicit_acknowledgement(db_engine):
    with Session(db_engine) as db:
        owner, acct = setup(db)
        unverified = imported(db, owner, acct, load('unverified_balances.csv'))
        assert unverified.error_code == 'unverified_balance'
        with pytest.raises(Exception) as exc:
            publish(db, owner, unverified)
        assert exc.value.status_code == 409


# ---- generic mapped CSV --------------------------------------------------------------------------------------
def test_mapped_fixtures_signed_and_semicolon_debit_credit():
    r = run('signed_dmy.csv')
    assert r['ok'] and [x['amount_paise'] for x in r['all_rows']] == [10000050, -250025, -1000]
    assert r['months'] == ['2025-10']                      # 31 Oct stays in October
    d = run('debit_credit_semicolon.csv', {**DC, 'delimiter': ';'})
    assert d['ok'] and [x['amount_paise'] for x in d['all_rows']] == [-1500000, 30050]


def test_negative_value_in_debit_or_credit_column_is_rejected_not_flipped():
    r = run('negative_in_debit_column.csv', DC)
    assert not r['ok'] and r['errors'][0]['code'] == 'invalid_amount'
    credit = mapped.preview(b'd,n,debit,credit\n2025-10-01,x,,-5.00\n', mapped.Mapping(**DC), max_rows=5, max_bytes=999)
    assert not credit['ok']


@pytest.mark.parametrize('name,code', [('impossible_date.csv', 'invalid_date'), ('two_digit_year.csv', 'invalid_date'),
    ('three_decimals.csv', 'invalid_amount'), ('parentheses_negative.csv', 'invalid_amount'),
    ('dr_cr_suffix.csv', 'invalid_amount'), ('duplicate_reference.csv', 'duplicate_reference')])
def test_mapped_fixture_rejections(name, code):
    r = run(name)
    assert not r['ok'] and r['errors'][0]['code'] == code


def test_all_ambiguous_dates_flagged_and_unambiguous_not():
    assert run('ambiguous_all_dmy.csv')['date_order_ambiguous'] is True
    assert run('signed_dmy.csv')['date_order_ambiguous'] is False   # 31/10 is unambiguous
    iso = mapped.preview(b'd,n,r,a\n2025-02-03,x,,5\n', mapped.Mapping(**{**SIGNED, 'date_format': '%Y-%m-%d'}),
                         max_rows=5, max_bytes=999)
    assert iso['date_order_ambiguous'] is False


def test_repeated_rows_without_reference_warn_but_are_kept_and_month_span_reported():
    r = run('repeated_rows_no_reference.csv')
    assert r['ok'] and r['row_count'] == 2 and r['warnings'][0]['code'] == 'possible_duplicate_of_line'
    s = run('spans_two_months.csv')
    assert s['months'] == ['2025-11', '2025-12'] and (s['start_date'], s['end_date']) == ('2025-11-30', '2025-12-01')


def test_formula_nul_and_scanned_inputs_never_parse():
    assert run('formula_text.csv')['all_rows'][0]['description'].startswith("'")
    with pytest.raises(mapped.MappingError, match='quarantined_scan'):
        run('nul_byte.csv')
    with pytest.raises(mapped.MappingError, match='unsupported_scanned_or_image'):
        run('scanned_placeholder.pdf')


def test_mapped_balances_reconcile_exactly_and_unknown_stays_unknown():
    r = run('signed_dmy.csv', opening_paise=100000, closing_paise=100000 + TOTAL)
    assert r['balance_check'] == 'verified' and r['difference_paise'] == 0
    bad = run('signed_dmy.csv', opening_paise=0, closing_paise=1)
    assert bad['balance_check'] == 'mismatch' and bad['difference_paise'] != 0
    assert {'line': 0, 'code': 'balance_mismatch'} in bad['warnings']
    none = run('signed_dmy.csv')
    assert none['balance_check'] == 'unverified' and none['difference_paise'] is None
    with pytest.raises(mapped.MappingError, match='missing_balance'):
        run('signed_dmy.csv', opening_paise=5)


def test_mapped_canonical_carries_balances_into_the_parser():
    r = run('signed_dmy.csv', opening_paise=-100, closing_paise=TOTAL - 100)
    parsed = parse(mapped.to_canonical('MAP_A', r), 100, 100000)
    assert (parsed['opening_paise'], parsed['difference_paise']) == (-100, 0)


@pytest.mark.parametrize('text', ['1.005', 'abc', '', '1e3', '--5'])
def test_balance_input_validation(text):
    with pytest.raises(mapped.MappingError, match='invalid_balance'):
        mapped.balance_paise(text)


# ---- API: balances, owner isolation, limits -----------------------------------------------------------------
def _signed_body(**extra):
    return body((GEN / 'signed_dmy.csv').read_text(), **extra)


def test_api_mapped_balances_verified_mismatch_and_foreign_owner_denied(client):
    a, b = auth(client, 'w4a@example.com'), auth(client, 'w4b@example.com')
    path = f"/statement-accounts/{account(client, a, 'W4_A')['id']}"
    closing = 100000 + TOTAL
    good = _signed_body(opening_rupees='1000.00', closing_rupees=f'{closing // 100}.{closing % 100:02d}')
    preview = client.post(path + '/mapped-preview', headers=a, json=good).json()
    assert preview['balance_check'] == 'verified' and preview['difference_paise'] == 0
    bad = client.post(path + '/mapped-preview', headers=a, json=_signed_body(opening_rupees='1.00', closing_rupees='2.00')).json()
    assert bad['balance_check'] == 'mismatch'
    one = client.post(path + '/mapped-preview', headers=a, json=_signed_body(opening_rupees='1.00'))
    assert one.status_code == 422 and one.json()['detail']['code'] == 'missing_balance'
    junk = client.post(path + '/mapped-preview', headers=a, json=_signed_body(opening_rupees='1.005', closing_rupees='2.00'))
    assert junk.status_code == 422 and junk.json()['detail']['code'] == 'invalid_balance'
    assert client.post(path + '/mapped-preview', headers=b, json=good).status_code == 404
    up = client.post(path + '/mapped-uploads', headers=a, json={**good, 'confirm': True, 'expected_rows': 3})
    assert up.status_code == 202, up.text


def test_api_mapped_row_limit_and_size_limit(client, monkeypatch):
    a = auth(client, 'w4lim@example.com')
    path = f"/statement-accounts/{account(client, a, 'W4_L')['id']}"
    monkeypatch.setattr(config, 'STATEMENT_MAX_ROWS', 2)
    r = client.post(path + '/mapped-preview', headers=a, json=_signed_body())
    assert r.status_code == 422 and r.json()['detail']['code'] == 'row_limit'
    monkeypatch.setattr(config, 'STATEMENT_MAX_ROWS', 100)
    monkeypatch.setattr(config, 'STATEMENT_MAX_BYTES', 20)
    r = client.post(path + '/mapped-preview', headers=a, json=_signed_body())
    assert r.status_code == 422 and r.json()['detail']['code'] == 'file_too_large'


# ---- API end to end: a balance mismatch can never reach the ledger ------------------------------------------
def _process_all(db_engine):
    from backend.services import statement_service
    from backend.workers import queue
    with Session(db_engine) as db:
        while (claimed := queue.claim(db, kind='statement')):
            statement_service.process_claimed(db, *claimed)


def _review_payload(client, headers, import_id, **extra):
    from uuid import uuid4
    from tests.helpers_statement_receipt import statement_review_receipt
    receipt = statement_review_receipt(client, import_id, headers=headers)
    rev = client.get(f'/statement-imports/{import_id}', headers=headers).json()['revision']
    return {'expected_revision': rev, 'idempotency_key': str(uuid4()), 'reason': 'Synthetic verification',
            **receipt, **extra}


def test_api_mismatching_mapped_upload_is_held_and_never_publishes(client, db_engine):
    """Direct API (no browser): upload is accepted, but the parser re-reconciles the canonical header, so the
    import is parked as balance_mismatch and every publish attempt is refused. Ledger stays empty."""
    a = auth(client, 'w4mm@example.com')
    path = f"/statement-accounts/{account(client, a, 'W4_MM')['id']}"
    bad = _signed_body(opening_rupees='1.00', closing_rupees='2.00')
    preview = client.post(path + '/mapped-preview', headers=a, json=bad).json()
    assert preview['balance_check'] == 'mismatch'
    up = client.post(path + '/mapped-uploads', headers=a, json={**bad, 'confirm': True, 'expected_rows': 3})
    assert up.status_code == 202, up.text                      # accepted for staging only
    import_id = up.json()['id']
    _process_all(db_engine)
    job = client.get(f'/statement-imports/{import_id}', headers=a).json()
    assert job['state'] == 'needs_review' and job['error_code'] == 'balance_mismatch', job
    for ack in (False, True):                                    # acknowledging "unverified" must not bypass it
        r = client.post(f'/statement-imports/{import_id}/resume', headers=a,
                        json=_review_payload(client, a, import_id, acknowledge_unverified=ack))
        assert r.status_code == 409, r.text
    assert client.get('/ledger', headers=a).json() == []


def test_api_mapped_upload_without_balances_is_unverified_and_publishable_only_with_acknowledgement(client, db_engine):
    a = auth(client, 'w4unk@example.com')
    path = f"/statement-accounts/{account(client, a, 'W4_UK')['id']}"
    up = client.post(path + '/mapped-uploads', headers=a, json=_signed_body(confirm=True, expected_rows=3))
    assert up.status_code == 202, up.text
    import_id = up.json()['id']
    _process_all(db_engine)
    job = client.get(f'/statement-imports/{import_id}', headers=a).json()
    assert job['state'] == 'needs_review' and job['error_code'] == 'unverified_balance'
    assert job['difference_paise'] is None                       # unknown, not zero
    refused = client.post(f'/statement-imports/{import_id}/resume', headers=a, json=_review_payload(client, a, import_id))
    assert refused.status_code == 409 and client.get('/ledger', headers=a).json() == []
    ok = client.post(f'/statement-imports/{import_id}/resume', headers=a,
                     json=_review_payload(client, a, import_id, acknowledge_unverified=True))
    assert ok.status_code == 200, ok.text
    assert len(client.get('/ledger', headers=a).json()) == 3
