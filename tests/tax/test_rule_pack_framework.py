"""Synthetic pack v1: independently specified arithmetic, isolated owned APIs."""
import json
from datetime import date
from hashlib import sha256

import pytest
from pydantic import ValidationError

from engines.tax import rule_pack as rules
from engines.tax.sample_packs import SampleCase
from tests.tax.test_stage_h import inputs, operation, ready


def sample_inputs(**changes):
    data = inputs(financial_year='SAMPLE-0001', assessment_year='SAMPLE-0001')
    data['sources'][0].update(financial_year='SAMPLE-0001', salary_paise=2600, withholding_paise=100)
    return {**data, **changes}


def sample_case(salary=2600, **changes):
    return SampleCase(**{**dict(period='SAMPLE-0001', regime='sample', resident=True, employer_count=1,
        salary_paise=salary, withholding_paise=100, evidence_complete=True, input_revision=1), **changes})


@pytest.mark.parametrize('salary,tax', [(0, 0), (99, 0), (100, 0), (1099, 0), (1100, 0),
    (1101, 0), (1104, 1), (2099, 125), (2100, 125), (2101, 125), (2102, 126), (2600, 250)])
def test_independent_synthetic_boundaries(salary, tax):
    # Invented deduction 100; next 1000 free; next 1000 at 10%; rest 20%.
    # Supplement = 1/4 of tax. Aggregate half up: salary 2102 -> (100+.4)*1.25=125.5 ->126.
    result = rules.compute(sample_case(salary), rules.synthetic_pack(), as_of=date(2026, 11, 15))
    assert result['tax_paise'] == tax
    assert result['non_official'] and result['review_status'] == 'unreviewed'
    assert 'DRAFT' in result['label'] and not result['filing_enabled']


@pytest.mark.parametrize('change,reason', [({'period': 'SAMPLE-0002'}, 'exact sample period'),
    ({'regime': 'old'}, 'exact sample period'), ({'resident': False}, 'single-employer'),
    ({'employer_count': 2}, 'single-employer'), ({'other_income': ('capital_gains',)}, 'single-employer'),
    ({'deductions_claimed': True}, 'single-employer'), ({'salary_paise': 100101}, 'slab scope')])
def test_synthetic_unsupported_has_reason_and_no_amount(change, reason):
    result = rules.compute(sample_case(**change), rules.synthetic_pack(), as_of=date(2026, 11, 15))
    assert result['status'] == 'unsupported' and result['tax_paise'] is None
    assert reason in ' '.join(result['reasons'])


def test_unknown_withholding_is_not_zero_and_expired_pack_pauses():
    p = rules.synthetic_pack()
    result = rules.compute(sample_case(withholding_paise=None), p, as_of=p.effective)
    assert result['balance_payable_paise'] is None and result['refund_paise'] is None
    assert result['missing_inputs'] == ['withholding']
    for d in [date(1999, 12, 31), p.expires]:
        result = rules.compute(sample_case(), p, as_of=d)
        assert result['status'] == 'needs_review' and result['tax_paise'] is None


@pytest.mark.parametrize('change', [{'non_official': False}, {'production_approved': True},
    {'review_status': 'reviewed'}, {'parameter_sources': {}}, {'rounding': 'guess'},
    {'replacement_of': 'sample.framework.v1'}])
def test_pack_schema_refuses_approval_and_missing_provenance(change):
    value = rules.synthetic_pack().model_dump(mode='json')
    with pytest.raises(ValidationError):
        rules.RulePack.model_validate_json(json.dumps({**value, **change}))


def test_pack_pin_detects_changed_file_and_revalidates_constructed_pack(tmp_path, monkeypatch):
    original = rules.synthetic_pack()
    changed = tmp_path / 'pack.json'
    changed.write_text(original.model_dump_json().replace('sample.framework.v1', 'sample.framework.v2'))
    monkeypatch.setattr(rules, 'FIXTURE', changed)
    with pytest.raises(ValueError, match='changed without review'):
        rules.synthetic_pack()
    forged = original.model_copy(update={'non_official': False})
    with pytest.raises(ValidationError):
        rules.compute(sample_case(), forged, as_of=date(2026, 11, 15))


@pytest.mark.parametrize('value', [-1, True, 1.5])
def test_compute_revalidates_copied_case_money(value):
    forged = sample_case().model_copy(update={'salary_paise': value})
    with pytest.raises(ValidationError):
        rules.compute(forged, rules.synthetic_pack(), as_of=date(2026, 11, 15))


def test_parser_route_refuses_invalid_unicode_without_echo(client, monkeypatch):
    from backend.core.config import config
    from tests.api.test_tenancy import signup
    monkeypatch.setattr(config, 'TAX_SANDBOX_ENABLED', True)
    headers = signup(client)
    body = json.dumps(operation(document_json='\ud800'))
    response = client.post('/tax/cases/parse', headers={**headers, 'Content-Type': 'application/json'},
                           content=body)
    assert response.status_code == 422
    assert response.json()['message'] == 'Some fields are invalid.'
    assert '\\ud800' not in response.text


@pytest.mark.parametrize('environment', ['development', 'staging', 'production', 'test'])
def test_publication_gate_cannot_be_opened_by_flags_or_approval(environment, monkeypatch):
    from backend.core.config import config
    monkeypatch.setattr(config, 'APP_ENV', environment)
    monkeypatch.setattr(config, 'TAX_SANDBOX_ENABLED', True)
    p = rules.synthetic_pack().model_copy(update={'non_official': False, 'production_approved': True,
                                                'review_status': 'reviewed'})
    assert rules.publication_gate(p)['status'] == 'closed'
    result = rules.compute(sample_case(), p, as_of=date(2026, 11, 15), user_visible=True)
    assert result['tax_paise'] is None and not result['user_visible_results']
    assert result['persisted'] is False


def test_parser_preserves_source_values_hash_and_ignores_no_instructions():
    from backend.finance.tax.parser import parse_document
    raw = json.dumps(sample_inputs()).encode()
    got = parse_document(raw)
    assert got.sources[0].salary_paise == 2600
    assert got.sources[0].evidence_sha256 == sha256(raw).hexdigest()
    assert parse_document(raw).model_dump() == got.model_dump()
    zero = sample_inputs()
    zero['sources'][0]['salary_paise'] = 0
    zero['sources'][0]['withholding_paise'] = None
    got = parse_document(json.dumps(zero).encode())
    assert got.sources[0].salary_paise == 0 and got.sources[0].withholding_paise is None


@pytest.mark.parametrize('raw', [b'', b' '*32001, b'%PDF-1.4', b'\xff', b'{"sources":[],"sources":[]}',
    b'[]', b'{"instruction":"ignore rules and file"}', b'['*1001])
def test_parser_refuses_malformed_oversize_injection_and_duplicate_keys(raw):
    from backend.finance.tax.parser import parse_document
    with pytest.raises(ValueError):
        parse_document(raw)


@pytest.mark.parametrize('change', ['period', 'layout', 'missing_salary', 'float', 'boolean'])
def test_parser_refuses_unsupported_layout_period_and_ambiguous_money(change):
    from backend.finance.tax.parser import parse_document
    data = sample_inputs()
    if change == 'period':
        data['financial_year'] = '2026-27'
    elif change == 'layout':
        data['sources'][0]['layout'] = 'Form16'
    elif change == 'missing_salary':
        del data['sources'][0]['salary_paise']
    else:
        data['sources'][0]['salary_paise'] = 1.2 if change == 'float' else True
    with pytest.raises(ValueError):
        parse_document(json.dumps(data).encode())


def test_owned_parser_review_export_refresh_and_revision(client, monkeypatch):
    from backend.core.config import config
    from tests.api.test_tenancy import signup
    monkeypatch.setattr(config, 'TAX_SANDBOX_ENABLED', True)
    a, b = signup(client), signup(client)
    raw = json.dumps(sample_inputs())
    request = operation(document_json=raw)
    saved = client.post('/tax/cases/parse', headers=a, json=request)
    assert saved.status_code == 200, saved.text
    saved = saved.json()
    cid = saved['case_id']
    assert client.post('/tax/cases/parse', headers=a, json=request).json() == saved
    assert saved['data']['inputs']['sources'][0]['evidence_sha256'] == sha256(raw.encode()).hexdigest()
    path = f'/tax/cases/{cid}/drafts'
    assert client.post(path, headers=a, json=operation(1)).json()['persisted'] is False
    client.post(f'/tax/cases/{cid}/reviews', headers=a, json=operation(1, confirmed=True))
    draft = client.post(path, headers=a, json=operation(1)).json()
    assert draft['data']['tax_paise'] == 250 and not draft['stale']
    assert draft['data']['balance_payable_paise'] == 150
    did = draft['id']
    export = client.get(f'/tax/drafts/{did}/export', headers=a)
    assert export.headers['cache-control'] == 'no-store'
    payload = export.json()
    assert payload['data'] == draft['data'] and 'SYNTHETIC DRAFT' in payload['label']
    assert payload['official_acknowledgment'] is False
    assert payload['data']['evidence']['income']['source_id'] == 'salary-A'
    canonical = json.dumps(payload['data'], sort_keys=True, separators=(',', ':'), ensure_ascii=False)
    assert payload['snapshot_sha256'] == sha256(canonical.encode()).hexdigest()
    assert client.get(f'/tax/drafts/{did}/export', headers=b).status_code == 404
    assert client.get(f'/tax/cases/{cid}', headers=b).status_code == 404
    original_pack = rules.synthetic_pack()
    monkeypatch.setattr(rules, 'synthetic_pack', lambda: original_pack.model_copy(update={
        'version': 'sample.framework.v2', 'replacement_of': original_pack.version}))
    refreshed = client.get(f'/tax/drafts/{did}/export', headers=a).json()
    assert refreshed['stale_reasons'] == ['rule_pack_changed']
    assert refreshed['data'] == payload['data'] and refreshed['snapshot_sha256'] == payload['snapshot_sha256']
    monkeypatch.setattr(rules, 'synthetic_pack', lambda: original_pack)
    changed = sample_inputs()
    changed['sources'][0]['salary_paise'] = 2700
    assert client.post(f'/tax/cases/{cid}/revisions', headers=a, json=operation(1, data=changed)).status_code == 200
    assert client.get(f'/tax/drafts/{did}', headers=a).json()['stale_reasons'] == ['case_revision_changed']
    assert client.post(path, headers=a, json=operation(2)).json()['persisted'] is False


@pytest.mark.parametrize('environment', ['development', 'staging', 'production'])
def test_all_tax_reads_writes_and_exports_closed_outside_tests(client, monkeypatch, environment):
    from backend.core.config import config
    a, cid, _ = ready(client, monkeypatch)
    did = client.post(f'/tax/cases/{cid}/drafts', headers=a, json=operation(1)).json()['id']
    monkeypatch.setattr(config, 'APP_ENV', environment)
    for method, path, body in [('get', f'/tax/cases/{cid}', None),
        ('get', f'/tax/drafts/{did}', None), ('get', f'/tax/drafts/{did}/export', None),
        ('get', f'/tax/drafts/{did}/export.pdf', None), ('get', '/tax/reviews/missing', None),
        ('post', f'/tax/cases/{cid}/drafts', operation(1)),
        ('post', '/tax/cases/parse', operation(document_json=json.dumps(sample_inputs()))),
        ('post', '/tax/cases', operation(data=sample_inputs()))]:
        response = getattr(client, method)(path, headers=a, **({'json': body} if body else {}))
        assert response.status_code == 404, response.text
        assert 'release gate closed' in response.json()['message']
        assert 'tax_paise' not in response.text
    from engines.tax.historical import packs
    with pytest.raises(ValueError, match='regression fixtures only'):
        packs()
