"""Dated manual credit acceptance, using isolated migrated databases."""
from datetime import date, timedelta
import pytest
from alembic import command
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.orm import Session
from backend.core.migrations_runner import _alembic_cfg
from backend.core.owned_stores import _registry
from backend.models.models import ManualCreditEntry
from tests.test_stage_c_platform import auth


def test_manual_scale_discrepancy_dates_limits_and_privacy(client, db_engine):
    a, b = auth(client, 'credit-a@example.com'), auth(client, 'credit-b@example.com')
    assert client.get('/credit/manual', headers=a).json()['latest']['score'] is None
    day = date.today().isoformat()
    body = dict(score=750, bureau_label='CIBIL', as_of=day, evidence_reference='fictional-report-1',
        discrepancy='User reports an incorrect balance', cards=[dict(label='Synthetic card', balance_paise=25001,
        limit_paise=100000, minimum_due_paise=500, due_date=day), dict(label='Missing limit', balance_paise=500)])
    r = client.post('/credit/manual', headers=a, json=body)
    assert r.status_code == 201, r.text
    value = r.json()
    assert (value['source'], value['verification'], value['status']) == ('user_reported', 'unverified', 'current')
    assert value['cards'][0]['utilization_percent'] == '25.001'
    assert value['cards'][1]['utilization_percent'] is None
    assert value['discrepancy_status'] == 'user_reported_requires_bureau_review'
    assert value['dispute_route'].startswith('https://www.cibil.com/')
    assert value['loan_eligibility'] is value['trend'] is None
    other_scale = {**body, 'score': 50, 'scale_min': 0, 'scale_max': 100, 'bureau_label': 'Synthetic bureau'}
    assert client.post('/credit/manual', headers=a, json=other_scale).status_code == 201
    history = client.get('/credit/manual', headers=a).json()['history']
    assert {r['scale_max'] for r in history} == {100, 900}
    assert all(r['trend'] is None for r in history)
    assert client.get('/credit/manual', headers=b).json()['history'] == []
    with Session(db_engine) as db:
        owner = db.query(ManualCreditEntry).first().user_id
        exported = _registry['manual_credit'].export(db, owner)['manual_credit_entries']
        assert exported[0]['details']['evidence_reference'] == 'fictional-report-1'
        _registry['manual_credit'].purge(db, owner)
        db.commit()
        assert db.query(ManualCreditEntry).count() == 0


@pytest.mark.parametrize('change', [dict(score=299), dict(score=True), dict(scale_min=900),
    dict(scale_max=700), dict(as_of='2099-01-01'), dict(cards=[dict(label='X', limit_paise=0)]),
    dict(cards=[dict(label='X', balance_paise=1.1)]), dict(source='provider_verified'),
    dict(evidence_reference='https://private.example/report')])
def test_invalid_evidence_never_persists(client, change):
    a = auth(client)
    r = client.post('/credit/manual', headers=a, json={**dict(score=750, as_of=date.today().isoformat()), **change})
    assert r.status_code == 422
    assert client.get('/credit/manual', headers=a).json()['history'] == []


def test_stale_card_utilization_and_unknown_score_remain_unavailable(client):
    a = auth(client)
    r = client.post('/credit/manual', headers=a, json=dict(as_of=(date.today()-timedelta(days=91)).isoformat(),
        score=700, cards=[dict(label='Old card', balance_paise=50, limit_paise=100)]))
    assert r.json()['status'] == 'stale'
    assert r.json()['cards'][0]['utilization_percent'] is None
    unknown = client.post('/credit/manual', headers=a, json={'as_of': date.today().isoformat()}).json()
    assert unknown['status'] == 'unknown' and unknown['score'] is None
    assert unknown['loan_eligibility'] is None


def test_credit_migration_legacy_unknown_roundtrip_and_evidence_preservation(tmp_path):
    url = 'sqlite:///' + (tmp_path/'credit.db').as_posix()
    cfg = _alembic_cfg(url)
    command.upgrade(cfg, '0232')
    engine = create_engine(url)
    with engine.begin() as db:
        db.execute(text("INSERT INTO users (id,email,full_name,hashed_password,is_active,created_at) "
                        "VALUES (1,'fictional@example.com','Synthetic','fake',1,'2026-11-01')"))
        db.execute(text("INSERT INTO manual_credit_entries (id,user_id,score,as_of,source,created_at) "
                        "VALUES ('old',1,NULL,'2026-11-01','user_reported','2026-11-01')"))
    command.upgrade(cfg, '0260')
    with Session(engine) as db:
        row = db.get(ManualCreditEntry, 'old')
        assert row.score is row.details is None
        row.details = {'evidence_reference': 'synthetic-evidence'}
        db.commit()
    with pytest.raises(RuntimeError, match='evidence exists'):
        command.downgrade(cfg, '0232')
    with engine.begin() as db:
        db.execute(text('UPDATE manual_credit_entries SET details=NULL'))
    command.downgrade(cfg, '0232')
    assert 'details' not in {c['name'] for c in inspect(engine).get_columns('manual_credit_entries')}
    command.upgrade(cfg, '0260')
    engine.dispose()


def test_india_today_is_accepted_before_utc_midnight_catches_up(client, monkeypatch):
    """At 02:00 IST on 14 Dec the server's UTC date is still 13 Dec; India's today is not a future date."""
    from datetime import datetime as real_datetime, timezone
    import backend.controllers.pilot_controller as controller
    import backend.services.credit as credit
    utc_now = real_datetime(2026, 12, 13, 20, 30, tzinfo=timezone.utc)  # 02:00 IST on 14 Dec

    class ServerDate(date):
        @classmethod
        def today(cls):
            return utc_now.date()

    class ServerClock(real_datetime):
        @classmethod
        def now(cls, tz=None):
            return utc_now.astimezone(tz) if tz else utc_now.replace(tzinfo=None)

    for module in (credit, controller):
        monkeypatch.setattr(module, 'date', ServerDate, raising=False)
        monkeypatch.setattr(module, 'datetime', ServerClock)
    a = auth(client, 'credit-ist@example.com')
    r = client.post('/credit/manual', headers=a, json=dict(score=720, as_of='2026-12-14'))
    assert r.status_code == 201, r.text
    assert r.json()['status'] == 'current'
    assert client.post('/credit/manual', headers=a, json=dict(score=720, as_of='2026-12-15')).status_code == 422
