from backend.models.models import ConsentRecord
from backend.services.consent_service import allowed
from tests.test_stage_c_platform import auth


def test_consent_never_chosen_allowed_denied_and_owner_isolation(client):
    a, b = auth(client), auth(client, 'other-synthetic@example.com')
    initial = client.get('/privacy/consents', headers=a).json()
    assert initial['model_inference'] is False and initial['tracing'] is False
    assert initial['choices']['model_inference'] == {'state': 'never_chosen', 'granted': None}
    with client.session_factory() as db:
        assert db.query(ConsentRecord).count() == 0
        assert allowed(db, 1, 'model_inference') is False
    for granted, state in [(True, 'allowed'), (False, 'denied')]:
        posted = client.post('/privacy/consents', headers=a, json={
            'purpose': 'model_inference', 'granted': granted, 'notice_version': 'synthetic-inr-v1'})
        assert posted.status_code == 201 and posted.json()['state'] == state
        current = client.get('/privacy/consents', headers=a).json()
        assert current['model_inference'] is granted
        assert current['choices']['model_inference'] == {'state': state, 'granted': granted}
        assert client.get('/privacy/consents', headers=b).json()['choices']['model_inference']['state'] == 'never_chosen'
    with client.session_factory() as db:
        assert [r.granted for r in db.query(ConsentRecord).order_by(ConsentRecord.id)] == [True, False]
        assert allowed(db, 1, 'model_inference') is False
