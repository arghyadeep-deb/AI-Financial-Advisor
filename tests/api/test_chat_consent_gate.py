"""Chat makes no model call without the model_inference choice; the rules-only reply says consent is why.

Synthetic data only; providers are replaced by a function that fails the test if it is called.
"""
import uuid

import pytest

import backend.services.chat_service as cs

PW = "Correct-Horse-9"
DEFICIT = {"age": 30, "employment_type": "salaried", "monthly_income": 45000, "monthly_expenses": 55000,
           "risk_tolerance": "moderate", "investment_horizon": "long"}


@pytest.fixture
def account(client):
    body = client.post("/auth/signup", json={"adult_confirmed": True, "email": f"g-{uuid.uuid4().hex[:8]}@example.com",
                                             "full_name": "Gate User", "password": PW}).json()
    h = {"Authorization": f"Bearer {body['access_token']}"}
    assert client.post("/profile", json=DEFICIT, headers=h).status_code == 200
    return h


def forbid(monkeypatch):
    def model(**kw):
        pytest.fail("No model call without model_inference consent")
    monkeypatch.setattr(cs, "call_llm", model)
    monkeypatch.setattr(cs, "stream_llm", model)


@pytest.mark.parametrize("choice", [None, False], ids=["never_chosen", "denied"])
def test_no_model_call_without_consent(client, account, monkeypatch, choice):
    if choice is not None:
        client.post("/privacy/consents", headers=account, json={
            "purpose": "model_inference", "granted": choice, "notice_version": "synthetic-inr-v1"})
    forbid(monkeypatch)
    out = client.post("/chat", json={"message": "How do I reduce my spending?", "client_message_id": uuid.uuid4().hex},
                      headers=account).json()
    assert out["status"] == "degraded"
    assert "AI explanations are off in your privacy settings" in out["reply"]
    assert "temporarily unable" not in out["reply"]


def test_no_model_call_without_consent_on_stream(client, account, monkeypatch):
    forbid(monkeypatch)
    response = client.post("/chat/stream", json={"message": "hello", "client_message_id": uuid.uuid4().hex},
                           headers=account)
    assert response.status_code == 200
    assert "AI explanations are off" in response.text


def test_consent_off_reply_is_stored_with_its_own_source(client, account, monkeypatch):
    forbid(monkeypatch)
    out = client.post("/chat", json={"message": "What next?", "client_message_id": uuid.uuid4().hex},
                      headers=account).json()
    assert out["reply_source"] == "rules_consent_off"
    history = client.get(f"/chat/history/{out['thread_id']}", headers=account).json()
    assert history["messages"][-1]["reply_source"] == "rules_consent_off"
