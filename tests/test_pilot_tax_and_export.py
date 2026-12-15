"""Tax suggestions (FY 2026-27 estimate) and analysis PDF export: pilot preview only."""
import io
import uuid

import pytest
from pypdf import PdfReader

from backend.core.config import config
from engines.tax import estimate_fy2026_27 as tax

LAKH = 100_000 * 100


def _pilot(monkeypatch, on=True):
    monkeypatch.setattr(config, 'PILOT_PREVIEW_FEATURES', on)
    monkeypatch.setattr(config, 'SIGNUP_INVITE_ONLY', on)
    monkeypatch.setattr(config, 'SIGNUP_ALLOWED_EMAILS', frozenset({'owner@example.com'}) if on else frozenset())


# ── engine ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize('salary_lakh,new_tax,old_tax', [
    (7.75, 0, 59_800),        # new: 7 lakh taxable, rebate; old: 7.25 lakh taxable
    (12.75, 0, 187_200),      # new: exactly 12 lakh taxable, full rebate
    (12.85, 10_400, 190_320), # new: marginal relief caps tax at the 10,000 excess, plus cess
    (15, 97_500, 257_400),
    (30, 475_800, 725_400),
])
def test_regime_figures(salary_lakh, new_tax, old_tax):
    result = tax.estimate({'annual_salary_paise': int(salary_lakh * LAKH), 'age': 30})
    assert result['status'] == 'estimate'
    assert result['new']['total_tax_paise'] == new_tax * 100
    assert result['old']['total_tax_paise'] == old_tax * 100
    assert result['lower_regime'] == 'new'
    assert result['tax_advice'] is False and result['filing_enabled'] is False
    assert 'Not tax advice' in result['label']


def test_old_regime_caps_and_senior_slabs():
    inputs = {'annual_salary_paise': 10 * LAKH, 'age': 65, 'section_80c_paise': 3 * LAKH,
              'nps_80ccd1b_paise': LAKH, 'health_self_paise': LAKH, 'health_parents_paise': LAKH,
              'parents_senior': True, 'home_loan_interest_paise': 5 * LAKH}
    d = tax.old_regime(inputs)['deductions_paise']
    assert d['section_80c'] == 150_000 * 100 and d['nps_80ccd1b'] == 50_000 * 100
    assert d['health_self'] == 50_000 * 100 and d['health_parents'] == 50_000 * 100
    assert d['home_loan_interest'] == 2 * LAKH
    # Senior basic exemption is 3 lakh: taxable 4.5 lakh -> rebate applies.
    assert tax.old_regime(inputs)['taxable_income_paise'] == 450_000 * 100
    assert tax.old_regime(inputs)['total_tax_paise'] == 0


def test_old_regime_can_win_and_room_suggestions():
    inputs = {'annual_salary_paise': 15 * LAKH, 'age': 30, 'section_80c_paise': 150_000 * 100,
              'nps_80ccd1b_paise': 50_000 * 100, 'health_self_paise': 25_000 * 100,
              'health_parents_paise': 25_000 * 100, 'hra_exemption_paise': 3 * LAKH,
              'home_loan_interest_paise': 2 * LAKH}
    result = tax.estimate(inputs)
    assert result['lower_regime'] == 'old'
    assert result['suggestions'][0]['title'].startswith('Old regime looks lower')
    assert not any(s['id'].startswith('room_') for s in result['suggestions'])  # every cap used


def test_room_break_even_and_cash_first_note():
    result = tax.estimate({'annual_salary_paise': 15 * LAKH, 'age': 30, 'section_80c_paise': 50_000 * 100},
                          can_invest=False)
    ids = [s['id'] for s in result['suggestions']]
    assert ids[0] == 'regime'
    assert {'room_section_80c', 'room_nps_80ccd1b', 'room_health_self', 'room_health_parents', 'cash_first'} <= set(ids)
    room = next(s for s in result['suggestions'] if s['id'] == 'room_section_80c')
    assert room['room_paise'] == 100_000 * 100 and room['saving_paise'] == 31_200 * 100  # 30% band plus cess
    even = next(s for s in result['suggestions'] if s['id'] == 'break_even')
    extra = even['break_even_extra_paise']
    assert tax.old_regime({'annual_salary_paise': 15 * LAKH, 'age': 30, 'section_80c_paise': 50_000 * 100},
                          flat_extra=extra)['total_tax_paise'] <= result['new']['total_tax_paise']


def test_outside_scope_above_50_lakh():
    result = tax.estimate({'annual_salary_paise': 60 * LAKH, 'age': 40})
    assert result['status'] == 'outside_scope' and result['old'] is None and result['suggestions'] == []


def test_rounding_to_ten():
    assert tax.round_ten(12_345_67) == 12_350_00
    assert tax.round_ten(12_344_99) == 12_340_00
    assert tax.round_ten(5_00) == 10_00


# ── API ───────────────────────────────────────────────────────────────────

PROFILE = dict(age=30, employment_type="salaried", monthly_income="65000", monthly_expenses="55000",
               existing_savings="30000", existing_investments="0", existing_debts="0", monthly_debt_payment="0",
               risk_tolerance="moderate", investment_horizon="long")


def account(client, profile=True):
    body = client.post("/auth/signup", json={"adult_confirmed": True, "email": f"taxpilot-{uuid.uuid4().hex}@example.com",
                                             "full_name": "Synthetic Owner", "password": "Correct-Horse-9"}).json()
    headers = {"Authorization": f"Bearer {body['access_token']}"}
    if profile:
        assert client.post("/profile", headers=headers, json=PROFILE).status_code == 200
    return headers


def put(client, headers, revision, key=None, **overrides):
    inputs = {'annual_salary_paise': 15 * LAKH, 'age': 30, 'section_80c_paise': 50_000 * 100, **overrides}
    return client.put('/tax-suggestions', headers=headers, json={
        'expected_revision': revision, 'idempotency_key': key or uuid.uuid4().hex, 'inputs': inputs})


def test_tax_routes_closed_by_default(client):
    headers = account(client)
    assert client.get('/capabilities/tax-suggestions', headers=headers).json()['state'] == 'disabled'
    assert client.get('/tax-suggestions', headers=headers).status_code == 404
    assert put(client, headers, 0).status_code == 404
    assert client.get('/capabilities/analysis-export', headers=headers).json()['state'] == 'disabled'
    assert client.get('/analysis/last/export.pdf', headers=headers).status_code == 404
    assert client.get('/tax-suggestions').status_code == 401


def test_tax_save_read_revision_and_isolation(client, monkeypatch):
    headers, other = account(client), account(client)
    _pilot(monkeypatch)
    assert client.get('/capabilities/tax-suggestions', headers=headers).json()['state'] == 'empty'
    empty = client.get('/tax-suggestions', headers=headers).json()
    assert empty['state'] == 'empty' and empty['estimate'] is None
    assert empty['prefill'] == {'age': 30, 'annual_salary_paise': 65_000 * 100 * 12}

    key = uuid.uuid4().hex
    saved = put(client, headers, 0, key)
    assert saved.status_code == 200, saved.text
    body = saved.json()
    assert body['revision'] == 1 and body['estimate']['status'] == 'estimate'
    assert body['estimate']['new']['total_tax_paise'] == 97_500 * 100
    assert put(client, headers, 0, key).json()['revision'] == 1          # same request replays
    assert put(client, headers, 0, key, age=31).status_code == 409       # key reused with other input
    assert put(client, headers, 0).status_code == 409                    # stale revision
    assert put(client, headers, 1, age=31).json()['inputs']['age'] == 31
    assert client.get('/capabilities/tax-suggestions', headers=headers).json()['state'] == 'data'
    assert client.get('/tax-suggestions', headers=other).json()['state'] == 'empty'
    assert put(client, headers, 2, age=17).status_code == 422


def test_tax_off_again_when_sign_up_opens(client, monkeypatch):
    headers = account(client)  # sign up before the invite list applies
    _pilot(monkeypatch)
    assert put(client, headers, 0).status_code == 200
    monkeypatch.setattr(config, 'SIGNUP_INVITE_ONLY', False)
    assert client.get('/tax-suggestions', headers=headers).status_code == 404
    assert client.get('/capabilities/tax-suggestions', headers=headers).json()['state'] == 'disabled'


def pdf_text(response):
    assert response.status_code == 200, response.text
    assert response.headers['content-type'] == 'application/pdf'
    assert response.headers['cache-control'] == 'no-store'
    assert 'attachment;' in response.headers['content-disposition']
    return '\n'.join(page.extract_text() for page in PdfReader(io.BytesIO(response.content)).pages)


def test_analysis_export_pdf(client, monkeypatch):
    headers = account(client)  # sign up before the invite list applies
    _pilot(monkeypatch)
    assert client.get('/capabilities/analysis-export', headers=headers).json()['state'] == 'empty'
    assert client.get('/analysis/last/export.pdf', headers=headers).status_code == 404
    run = client.post('/analysis', headers=headers, json={'analysis_type': 'full'})
    assert run.status_code == 200, run.text
    assert client.get('/capabilities/analysis-export', headers=headers).json()['state'] == 'data'
    text = pdf_text(client.get('/analysis/last/export.pdf', headers=headers))
    for value in ('Advisor analysis report', 'Summary', 'Financial health', 'Investment plan',
                  'Ways to improve', 'Growth outlook', 'Sources and assumptions', 'Not licensed investment'):
        assert value in text
    assert 'Tax estimate' not in text
    assert put(client, headers, 0).status_code == 200
    text = pdf_text(client.get('/analysis/last/export.pdf', headers=headers))
    assert 'Tax estimate, FY 2026-27' in text and '₹97,500' in text



def test_analysis_export_safe_amount_matches_app_whole_rupees(client, monkeypatch):
    """Safe to invest is 2,09,999 paise here. The app and Goals show ₹2,099 (cut to whole rupees), so the PDF must too."""
    headers = account(client, profile=False)
    _pilot(monkeypatch)
    profile = dict(PROFILE, age=23, monthly_income="85000", monthly_expenses="52000", existing_savings="40000",
                   existing_debts="200000", monthly_debt_payment="8000")
    assert client.post("/profile", headers=headers, json=profile).status_code == 200
    snap = client.get('/finance-snapshot', headers=headers).json()['snapshot']
    assert snap['available_contribution_paise'] == 209999
    assert client.post('/analysis', headers=headers, json={'analysis_type': 'full'}).status_code == 200
    text = pdf_text(client.get('/analysis/last/export.pdf', headers=headers))
    assert 'Safe to invest each month\n₹2,099\n' in text
    assert '₹2,099.99' not in text

def test_analysis_export_counts_against_export_limit(client, monkeypatch):
    headers = account(client)
    _pilot(monkeypatch)
    monkeypatch.setattr(config, 'EXPORT_DAILY_LIMIT', 1)
    assert client.post('/analysis', headers=headers, json={'analysis_type': 'full'}).status_code == 200
    assert client.get('/analysis/last/export.pdf', headers=headers).status_code == 200
    assert client.get('/analysis/last/export.pdf', headers=headers).status_code == 429
