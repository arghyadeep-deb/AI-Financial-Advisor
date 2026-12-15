from tests.api.test_statements_reports_contract import account, upload, process, confirm, report
from tests.test_stage_c_platform import auth
from tests.test_stage_c_statements import synthetic_config


def test_metric_evidence_exact_deficit_and_tenant_scope(client):
    headers = auth(client, 'metric-owner@example.com')
    acct = account(client, headers)
    job = process(client, headers, upload(client, headers, acct['id']))
    confirm(client, headers, job)
    saved = report(client, headers, [acct['id']])
    path = f"/monthly-reports/{saved['id']}/transactions"
    evidence = client.get(path+'?metric=recognized_surplus_paise', headers=headers)
    assert evidence.status_code == 200, evidence.text
    data = evidence.json()
    assert data['metric']['value_paise'] == -1000000
    assert sum(r['amount_paise'] for r in data['sources']) == -1000000
    assert data['total_sources'] == 2 and data['next_offset'] is None
    assert data['metric']['evidence_scope'] == 'complete_snapshot'
    assert client.get(path+'?metric=invented_paise', headers=headers).status_code == 422
    assert client.get(path+'?metric=spending_paise&category=purchase', headers=headers).status_code == 422
    other = auth(client, 'metric-other@example.com')
    assert client.get(path+'?metric=income_paise', headers=other).status_code == 404
    assert client.get('/monthly-reports/missing/transactions?metric=income_paise', headers=other).status_code == 404
