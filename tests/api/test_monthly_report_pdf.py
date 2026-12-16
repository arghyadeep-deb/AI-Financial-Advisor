"""PDF receipts from fictional, isolated frozen monthly reports."""
import io
from uuid import uuid4

import pytest
from pypdf import PdfReader

from backend.models.models import MonthlyReport
from tests.api.test_statements_reports_contract import (
    account, auth, confirm, csv_rows, process, report, upload,
)
from tests.test_stage_c_statements import synthetic_config  # noqa: F401


def finalized(client):
    headers = auth(client, 'pdf-fiction@example.com')
    acct = account(client, headers)
    job = process(client, headers, upload(client, headers, acct['id']))
    confirm(client, headers, job)
    return headers, acct, report(client, headers, [acct['id']])


def pdf_text(response):
    assert response.status_code == 200, response.text
    assert response.headers['content-type'] == 'application/pdf'
    assert response.headers['cache-control'] == 'no-store'
    assert response.headers['x-content-type-options'] == 'nosniff'
    assert 'attachment;' in response.headers['content-disposition']
    assert response.content.startswith(b'%PDF-') and len(response.content) > 1000
    return '\n'.join(page.extract_text() for page in PdfReader(io.BytesIO(response.content)).pages)


@pytest.mark.parametrize('suffix', ['/export.pdf', '/export?format=pdf'])
def test_pdf_header_and_csv_totals_match_frozen_snapshot(client, suffix):
    headers, acct, view = finalized(client)
    _, rows = csv_rows(client, headers, view['id'])
    receipt = {row['metric']: row['value'] for row in rows if row['row_type'] == 'metric'}
    expected = {'income_paise': ('4500000', '₹45,000.00'),
                'spending_paise': ('5500000', '₹55,000.00'),
                'recognized_surplus_paise': ('-1000000', '-₹10,000.00'),
                'shortfall_paise': ('1000000', '₹10,000.00'),
                'eligible_contribution_paise': ('0', '₹0.00')}
    text = pdf_text(client.get(f"/monthly-reports/{view['id']}{suffix}", headers=headers))
    for metric, (paise, display) in expected.items():
        assert receipt[metric] == paise
        assert f'{metric.removesuffix("_paise").replace("_", " ").capitalize()}: {display}' in text
    for value in ('2026-01', acct['id'], view['id'], view['rule_version'],
                  'Coverage', 'Categories', 'Transactions summary', 'Generated at',
                  'Source revisions', '31/31', 'undeclared_inventory'):
        assert value in text
    for source in view['snapshot']['sources']:
        assert source['entry_id'] in text
    assert 'SIP' not in text


def test_pdf_unknown_balance_prints_unknown(client):
    headers, _, view = finalized(client)
    assert view['snapshot']['net_worth']['value_paise'] is None
    text = pdf_text(client.get(f"/monthly-reports/{view['id']}/export.pdf", headers=headers))
    assert 'Net worth balance: Unknown' in text


def test_pdf_foreign_owner_gets_same_404_as_missing(client):
    _, _, view = finalized(client)
    other = auth(client, 'pdf-foreign@example.com')
    for suffix in ('/export.pdf', '/export?format=pdf'):
        foreign = client.get(f"/monthly-reports/{view['id']}{suffix}", headers=other)
        missing = client.get(f'/monthly-reports/missing{suffix}', headers=other)
        assert foreign.status_code == missing.status_code == 404
        assert foreign.json()['message'] == missing.json()['message']


def test_pdf_stale_snapshot_refused(client):
    headers, _, view = finalized(client)
    account(client, headers, 'SYNTH_B')
    for suffix in ('/export.pdf', '/export?format=pdf'):
        response = client.get(f"/monthly-reports/{view['id']}{suffix}", headers=headers)
        assert response.status_code == 409
        assert 'stale' in response.json()['message'].lower()
    assert csv_rows(client, headers, view['id'])[0].status_code == 200


def test_pdf_draft_snapshot_refused(client):
    headers, _, view = finalized(client)
    # No draft report API exists. Explicit draft metadata must fail closed.
    with client.session_factory() as db:
        row = db.get(MonthlyReport, view['id'])
        draft_id = str(uuid4())
        db.add(MonthlyReport(id=draft_id, user_id=row.user_id, month=row.month,
                            rule_version=row.rule_version, vector=row.vector,
                            snapshot={**row.snapshot, 'status': 'draft'}))
        db.commit()
    response = client.get(f'/monthly-reports/{draft_id}/export.pdf', headers=headers)
    assert response.status_code == 409
    assert 'finalized' in response.json()['message'].lower()


@pytest.mark.parametrize('paise,expected', [
    (1182465700, '₹1,18,24,657.00'), (1182465789, '₹1,18,24,657.89'),
    (-101, '-₹1.01'), (0, '₹0.00'), (None, 'Unknown'),
])
def test_pdf_money_uses_exact_paise_and_indian_grouping(paise, expected):
    from backend.services.monthly_report_service import pdf_money
    assert pdf_money(paise) == expected


def test_pdf_cash_summary_shows_spending_debt_and_cash_remaining_separately(client):
    headers, _, view = finalized(client)
    facts = view['snapshot']['metrics']
    debt = facts['debt_payment_paise']
    assert debt == facts['principal_paise'] + facts['unsplit_debt_paise']
    assert facts['cash_remaining_paise'] == facts['income_paise'] - facts['spending_paise'] - debt
    text = pdf_text(client.get(f"/monthly-reports/{view['id']}/export.pdf", headers=headers))
    from backend.services.monthly_report_service import pdf_money
    assert 'Cash summary' in text
    assert f"Spending: {pdf_money(facts['spending_paise'])}" in text
    assert f"Debt payments (EMIs): {pdf_money(debt)}" in text
    assert f"Cash remaining: {pdf_money(facts['cash_remaining_paise'])}" in text
    _, rows = csv_rows(client, headers, view['id'])
    receipt = {row['metric']: row['value'] for row in rows if row['row_type'] == 'metric'}
    assert receipt['debt_payment_paise'] == str(debt)
    assert receipt['cash_remaining_paise'] == str(facts['cash_remaining_paise'])
