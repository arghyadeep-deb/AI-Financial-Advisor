"""Analysis summaries make no model call without the model_inference choice; the rules-based result is used.

Synthetic data only. The provider call is replaced by a function that fails the test if it is called.
"""
import json
import uuid

import pytest

PW = "Correct-Horse-9"
PROFILE = {"age": 30, "employment_type": "salaried", "monthly_income": 100000, "monthly_expenses": 40000,
           "risk_tolerance": "moderate", "investment_horizon": "long"}


@pytest.fixture
def account(client):
    body = client.post("/auth/signup", json={"adult_confirmed": True, "email": f"c-{uuid.uuid4().hex[:8]}@example.com",
                                             "full_name": "Consent User", "password": PW}).json()
    h = {"Authorization": f"Bearer {body['access_token']}"}
    assert client.post("/profile", json=PROFILE, headers=h).status_code == 200
    return h


def forbid(monkeypatch):
    def model(**kw):
        pytest.fail("No model call without model_inference consent")
    import agents.credit_agent, agents.health_agent, agents.investment_agent, agents.optimizer_agent
    import agents.rebalance_agent, agents.summary_agent
    for mod in (agents.credit_agent, agents.health_agent, agents.investment_agent, agents.optimizer_agent,
                agents.rebalance_agent, agents.summary_agent):
        monkeypatch.setattr(mod, "call_llm", model)


@pytest.mark.parametrize("choice", [None, False], ids=["never_chosen", "denied"])
@pytest.mark.parametrize("kind", ["full", "summary"])
def test_analysis_makes_no_model_call_without_consent(client, account, monkeypatch, choice, kind):
    if choice is not None:
        client.post("/privacy/consents", headers=account, json={
            "purpose": "model_inference", "granted": choice, "notice_version": "synthetic-inr-v1"})
    forbid(monkeypatch)
    r = client.post("/analysis", json={"analysis_type": kind}, headers=account)
    assert r.status_code == 200, r.text
    assert r.json()["results"]["summary"]["narrative_source"] == "deterministic_fallback"


def test_analysis_calls_the_model_when_consent_is_granted(client, account, monkeypatch):
    calls = []
    import agents.summary_agent as sa
    monkeypatch.setattr(sa, "call_llm", lambda **kw: calls.append(kw) or json.dumps(
        {"executive_summary": "Okay.", "top_priorities": [], "quick_wins": [], "personalized_message": "ok", "key_numbers": {}}))
    client.post("/privacy/consents", headers=account, json={
        "purpose": "model_inference", "granted": True, "notice_version": "synthetic-inr-v1"})
    assert client.post("/analysis", json={"analysis_type": "summary"}, headers=account).status_code == 200
    assert calls


def test_consent_status_lists_providers_without_secrets(client, account, monkeypatch):
    import utils.llm_brain as lb
    monkeypatch.setattr(lb, "GROQ_KEYS", ["gsk_secret_value"])
    out = client.get("/privacy/consents", headers=account).json()
    assert {"name": "Groq", "country": "United States"} in out["providers"]
    assert "gsk_secret_value" not in json.dumps(out)
