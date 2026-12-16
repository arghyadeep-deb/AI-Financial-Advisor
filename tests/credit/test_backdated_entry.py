"""QA: a backdated credit entry goes to history only; the current score follows the latest-dated entry."""
from datetime import date, timedelta

from tests.test_stage_c_platform import auth


def post(client, headers, score, as_of):
    r = client.post('/credit/manual', headers=headers, json={'score': score, 'as_of': as_of.isoformat()})
    assert r.status_code == 201, r.text
    return r.json()


def test_backdated_entry_is_flagged_and_does_not_become_latest(client):
    h = auth(client, 'credit-backdated@example.com')
    today = date.today()
    first = post(client, h, 300, today)
    assert (first['backdated'], first['updates_current_score'], first['latest_dated']) == (False, True, None)
    older = post(client, h, 550, today - timedelta(days=60))
    assert older['backdated'] is True and older['updates_current_score'] is False
    assert older['latest_dated'] == {'score': 300, 'as_of': today.isoformat()}
    view = client.get('/credit/manual', headers=h).json()
    assert view['latest']['score'] == 300                      # Health/current follows the latest-dated entry
    assert [e['score'] for e in view['history']] == [300, 550]  # the older one is kept in history


def test_same_day_or_newer_entry_is_not_backdated(client):
    h = auth(client, 'credit-not-backdated@example.com')
    today = date.today()
    post(client, h, 700, today - timedelta(days=30))
    newer = post(client, h, 720, today)
    assert newer['backdated'] is False and newer['updates_current_score'] is True
    same_day = post(client, h, 730, today)
    assert same_day['backdated'] is False
    assert client.get('/credit/manual', headers=h).json()['latest']['score'] == 730


def test_backdated_flag_is_owner_scoped(client):
    a, b = auth(client, 'credit-bd-a@example.com'), auth(client, 'credit-bd-b@example.com')
    today = date.today()
    post(client, a, 800, today)
    assert post(client, b, 600, today - timedelta(days=10))['backdated'] is False
