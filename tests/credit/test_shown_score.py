"""Which ONE credit score the Credit page shows, and from where. Made-up data only."""
from datetime import date, timedelta
import inspect
from backend.integrations.credit_bureau import DisabledAdapter
from backend.services.credit import health_points, shown_score
from tests.test_stage_c_platform import auth

PROFILE = {"age": 30, "employment_type": "salaried", "monthly_income": 45000, "monthly_expenses": 25000,
           "existing_savings": 10000, "existing_investments": 0, "existing_debts": 0,
           "risk_tolerance": "moderate", "investment_horizon": "long", "financial_goals": ["retirement"]}


def entry(score, as_of='2026-12-01', **extra):
    return {'score': score, 'as_of': as_of, 'entered_on': '2026-12-02', 'bureau_label': None,
            'status': 'unknown' if score is None else 'current', 'scale_min': 300, 'scale_max': 900, **extra}


# ── the rule, unit by unit ─────────────────────────────────────────────────
def test_a_no_score_anywhere_shows_nothing_and_never_guesses():
    for latest in (None, {'status': 'unknown', 'score': None, 'as_of': None, 'source': None}):
        s = shown_score(None, latest)
        assert (s['score'], s['source'], s['status'], s['counts_for_health']) == (None, None, 'unknown', False)
        assert s['health_points'] is None and s['mismatch'] is False


def test_b_profile_only_is_shown_from_profile_without_a_date():
    s = shown_score(742, None)
    assert (s['score'], s['source'], s['status'], s['as_of']) == (742, 'profile', 'undated', None)
    assert s['counts_for_health'] is True and s['health_points'] == 6 and s['health_points_max'] == 10
    assert s['mismatch'] is False


def test_c_manual_only_is_shown_with_its_dates_but_not_counted_in_health():
    s = shown_score(None, entry(781, bureau_label='Synthetic app'))
    assert (s['score'], s['source'], s['as_of'], s['entered_on']) == (781, 'manual', '2026-12-01', '2026-12-02')
    assert s['bureau_label'] == 'Synthetic app' and s['status'] == 'current'
    assert s['counts_for_health'] is False and s['health_points'] is None


def test_both_same_number_shows_the_dated_entry_and_counts_it():
    s = shown_score(760, entry(760, status='stale'))
    assert (s['score'], s['source'], s['status'], s['as_of']) == (760, 'manual', 'stale', '2026-12-01')
    assert s['counts_for_health'] is True and s['health_points'] == 8 and s['mismatch'] is False


def test_d_both_different_shows_the_profile_one_health_uses_and_flags_the_other():
    s = shown_score(742, entry(805, bureau_label='Synthetic bureau'))
    assert (s['score'], s['source'], s['counts_for_health'], s['health_points']) == (742, 'profile', True, 6)
    assert s['mismatch'] is True
    assert s['other_entry'] == {'score': 805, 'as_of': '2026-12-01', 'bureau_label': 'Synthetic bureau'}


def test_latest_entry_saying_unknown_while_profile_has_a_score_is_a_mismatch():
    s = shown_score(700, entry(None))
    assert (s['score'], s['source'], s['mismatch']) == (700, 'profile', True)
    assert s['other_entry']['score'] is None


def test_latest_entry_unknown_and_no_profile_score_stays_unknown():
    s = shown_score(None, entry(None))
    assert s['score'] is None and s['mismatch'] is False


def test_health_points_match_the_engine_and_800_is_only_full_points():
    from engines.financial_health_engine import FinancialHealthEngine
    for score, pts in ((900, 10), (800, 10), (799, 8), (750, 8), (749, 6), (700, 6), (699, 4), (650, 4), (649, 2), (300, 2)):
        assert health_points(score) == pts == FinancialHealthEngine._score_credit_score(score)
    assert health_points(None) is None
    assert "800+ for full points (750+ is good)" in inspect.getsource(FinancialHealthEngine)


def test_bureau_wording_does_not_imply_a_live_or_coming_connection():
    reason = DisabledAdapter.reason.lower()
    assert 'does not connect' in reason and 'not available yet' not in reason


# ── the endpoint, end to end ───────────────────────────────────────────────
def test_endpoint_shows_one_score_for_each_case(client):
    today = date.today().isoformat()
    # (a) nothing
    a = auth(client, 'shown-a@example.com')
    assert client.get('/credit/manual', headers=a).json()['shown']['score'] is None
    # (b) profile only
    b = auth(client, 'shown-b@example.com')
    assert client.post('/profile', headers=b, json={**PROFILE, 'credit_score': 742}).status_code == 200
    s = client.get('/credit/manual', headers=b).json()['shown']
    assert (s['score'], s['source'], s['health_points']) == (742, 'profile', 6)
    # (c) manual entry only
    c = auth(client, 'shown-c@example.com')
    assert client.post('/credit/manual', headers=c, json={'score': 781, 'as_of': today}).status_code == 201
    s = client.get('/credit/manual', headers=c).json()['shown']
    assert (s['score'], s['source'], s['as_of'], s['counts_for_health']) == (781, 'manual', today, False)
    assert s['entered_on'] is not None          # when it was typed (server date), shown beside the score date
    # (d) both and different
    d = auth(client, 'shown-d@example.com')
    assert client.post('/profile', headers=d, json={**PROFILE, 'credit_score': 742}).status_code == 200
    old = (date.today() - timedelta(days=10)).isoformat()
    assert client.post('/credit/manual', headers=d, json={'score': 805, 'as_of': old}).status_code == 201
    s = client.get('/credit/manual', headers=d).json()['shown']
    assert (s['score'], s['source'], s['mismatch']) == (742, 'profile', True)
    assert s['other_entry']['score'] == 805 and s['other_entry']['as_of'] == old
    # both, same number: the dated entry wins, counted in health
    assert client.post('/credit/manual', headers=d, json={'score': 742, 'as_of': today}).status_code == 201
    s = client.get('/credit/manual', headers=d).json()['shown']
    assert (s['score'], s['source'], s['as_of'], s['mismatch'], s['counts_for_health']) == (742, 'manual', today, False, True)
    # owner-scoped: another person's profile never leaks in
    assert client.get('/credit/manual', headers=a).json()['shown']['score'] is None


# ── bands: one table, edges, and every place agrees ────────────────────────
import re
from pathlib import Path
import pytest
from engines.credit_bands import BANDS, GOOD_FROM, STALE_AFTER_DAYS, band_for
from backend.services.credit import chat_credit_line, describe

EDGES = [(300, 'Very low'), (549, 'Very low'), (550, 'Low'), (649, 'Low'), (650, 'Fair'), (749, 'Fair'),
         (750, 'Good'), (900, 'Good')]


@pytest.mark.parametrize('score,label', EDGES)
def test_band_edges(score, label):
    assert band_for(score)['label'] == label
    s = shown_score(score, None)
    assert s['band']['label'] == label and s['band']['range'] == f"{band_for(score)['min']} to {band_for(score)['max']}"
    assert f'{label} band' in chat_credit_line(s)


@pytest.mark.parametrize('score', [None, 0, 299, 901, 1000, True, 742.5, '742'])
def test_no_band_outside_300_to_900(score):
    assert band_for(score) is None


def test_bands_cover_300_to_900_without_gaps_and_good_starts_at_750():
    assert BANDS[0][0] == 300 and BANDS[-1][1] == 900
    assert all(BANDS[i][1] + 1 == BANDS[i + 1][0] for i in range(len(BANDS) - 1))
    assert [b for b in BANDS if b[2] == 'good'][0][0] == GOOD_FROM == 750


def test_frontend_band_table_matches_the_python_one():
    ts = (Path(__file__).resolve().parents[2] / 'frontend/app/src/views/money/creditShown.ts').read_text()
    found = re.findall(r'\{ key: "(\w+)", label: "([^"]+)", min: (\d+), max: (\d+) \}', ts)
    assert [(k, l, int(lo), int(hi)) for k, l, lo, hi in found] == [(k, l, lo, hi) for lo, hi, k, l in BANDS]
    assert 'CREDIT_GOOD_FROM = 750' in ts and f'CREDIT_STALE_DAYS = {STALE_AFTER_DAYS}' in ts


@pytest.mark.parametrize('score,label', EDGES)
def test_health_component_uses_the_same_band_and_unchanged_points(score, label):
    from engines.financial_health_engine import FinancialHealthEngine
    comp = FinancialHealthEngine().calculate({**PROFILE, 'credit_score': score})['components']['credit_score']
    assert comp['band'] == label
    # "good" in Health exactly when the Credit page says the Good band: never good in one place and needs work in another
    assert comp['status'] == ('good' if label == 'Good' else 'needs_work')
    # points are the long-standing rule, unchanged by this work
    assert comp['score'] == (10 if score >= 800 else 8 if score >= 750 else 6 if score >= 700 else 4 if score >= 650 else 2)


def test_health_agent_words_follow_the_band_not_old_claims():
    import agents.health_agent as ha
    from engines.financial_health_engine import FinancialHealthEngine
    engine = FinancialHealthEngine()
    for score in (500, 640, 680, 742, 760, 900):
        p = {**PROFILE, 'credit_score': score, 'monthly_debt_payment': 0}
        r = engine.calculate(p)
        out = ha._fallback_response(p, r, engine.get_improvement_suggestions(p), r['budget_suggestion'])
        text = ' '.join(map(str, out['strengths'] + out['priority_actions'] + [
            w['title'] + ' ' + w['summary'] + ' ' + w['detail'] + ' ' + w['impact'] for w in ha._generate_detailed_warnings(p, r)]))
        label = band_for(score)['label']
        if score >= 750:
            assert f'Good band' in text and 'Strong credit score' not in text
        else:
            assert f'{label} band' in text
            assert 'Good band' not in text
        assert not re.search(r'\b(ideal|optimal|target 750)\b', text, re.I)


# ── out of range: rejected, with a clear message, nothing stored ───────────
@pytest.mark.parametrize('bad', [299, 901, 950])
def test_out_of_range_entry_is_rejected_with_a_clear_message(client, bad):
    a = auth(client, f'range-{bad}@example.com')
    r = client.post('/credit/manual', headers=a, json={'score': bad, 'as_of': date.today().isoformat()})
    assert r.status_code == 422
    messages = ' '.join(e['message'] for e in r.json()['field_errors'])
    assert 'Enter a score from 300 to 900.' in messages and 'Most Indian credit bureau scores run from 300 to 900.' in messages
    assert 'Value error' not in messages
    assert client.get('/credit/manual', headers=a).json()['shown']['score'] is None
    assert client.post('/profile', headers=a, json={**PROFILE, 'credit_score': bad}).status_code == 422


def test_other_scale_message_names_that_scale_and_gets_no_300_900_band(client):
    a = auth(client, 'range-scale@example.com')
    r = client.post('/credit/manual', headers=a, json={'score': 101, 'scale_min': 0, 'scale_max': 100,
                                                       'as_of': date.today().isoformat()})
    assert r.status_code == 422 and 'Enter a score from 0 to 100.' in r.text and '300 to 900' not in r.text
    assert client.post('/credit/manual', headers=a, json={'score': 72, 'scale_min': 0, 'scale_max': 100,
                                                          'as_of': date.today().isoformat()}).status_code == 201
    s = client.get('/credit/manual', headers=a).json()['shown']
    assert s['score'] == 72 and s['band'] is None
    assert 'no 300 to 900 band' in chat_credit_line(s)


# ── stale: an old entry is called out of date everywhere ───────────────────
class _Row:
    def __init__(self, days, score=760):
        from datetime import datetime
        self.id, self.score, self.bureau_label, self.source, self.details = 'r', score, None, 'user_reported', {}
        self.as_of = datetime.combine(date.today() - timedelta(days=days), datetime.min.time())
        self.created_at = self.as_of


@pytest.mark.parametrize('days,status', [(0, 'current'), (STALE_AFTER_DAYS, 'current'), (STALE_AFTER_DAYS + 1, 'stale'), (400, 'stale')])
def test_stale_boundary_and_wording(days, status):
    latest = describe(_Row(days))
    s = shown_score(760, latest)
    assert (s['status'], s['source'], s['band']['label']) == (status, 'manual', 'Good')
    line = chat_credit_line(s)
    assert ('OUT OF DATE' in line) is (status == 'stale')
    assert ('Older than 90 days; please update it.' in latest['note']) is (status == 'stale')


# ── page, API and chat agree on one score and one band ─────────────────────
def test_api_health_and_chat_agree_on_score_and_band(client, monkeypatch):
    import backend.services.chat_service as cs
    seen = {}
    monkeypatch.setattr(cs, 'call_llm', lambda **kw: seen.update(kw) or 'Your credit score is 742.')
    a = auth(client, 'agree@example.com')
    assert client.post('/profile', headers=a, json={**PROFILE, 'credit_score': 742}).status_code == 200
    old = (date.today() - timedelta(days=120)).isoformat()
    assert client.post('/credit/manual', headers=a, json={'score': 742, 'as_of': old}).status_code == 201
    shown = client.get('/credit/manual', headers=a).json()['shown']
    assert (shown['score'], shown['band']['label'], shown['status'], shown['counts_for_health']) == (742, 'Fair', 'stale', True)
    health = client.post('/analysis', headers=a, json={'analysis_type': 'health'}).json()
    comp = health['results']['health']['components']['credit_score'] if 'results' in health else health['components']['credit_score']
    assert (comp['value'], comp['band'], comp['status'], comp['score']) == ('742', 'Fair', 'needs_work', shown['health_points'])
    assert client.post('/privacy/consents', headers=a, json={'purpose': 'model_inference', 'granted': True,
                                                              'notice_version': 'synthetic-inr-v1'}).status_code == 201
    client.post('/chat', headers=a, json={'message': 'Is my credit score good?'})
    prompt = ' '.join(str(v) for v in seen.values())
    facts = prompt.split('=== VERIFIED FACTS')[1].split('=== LATEST ANALYSIS')[0]
    credit = [l for l in facts.splitlines() if l.startswith('Credit score')][0]
    assert '742 (Fair band, 650 to 749' in credit and 'not checked with a credit bureau' in credit and 'OUT OF DATE' in credit
    assert 'Very low 300 to 549; Low 550 to 649; Fair 650 to 749; Good 750 to 900' in prompt
    assert 'Never call 800+ ideal or a target' in prompt
    assert 'Credit score: 742 (Fair band, 650 to 749); 6/10 points' in prompt


def test_chat_with_no_score_says_none_entered_yet(client, monkeypatch):
    import backend.services.chat_service as cs
    seen = {}
    monkeypatch.setattr(cs, 'call_llm', lambda **kw: seen.update(kw) or 'Your credit score is unknown.')
    a = auth(client, 'agree-none@example.com')
    assert client.post('/profile', headers=a, json=PROFILE).status_code == 200
    assert client.get('/credit/manual', headers=a).json()['shown']['score'] is None
    assert client.post('/privacy/consents', headers=a, json={'purpose': 'model_inference', 'granted': True,
                                                              'notice_version': 'synthetic-inr-v1'}).status_code == 201
    client.post('/chat', headers=a, json={'message': 'What is my credit score?'})
    prompt = ' '.join(str(v) for v in seen.values())
    assert 'UNKNOWN - never guess (no score entered yet)' in prompt


def test_chat_line_for_a_score_only_on_the_credit_page_matches_the_page():
    s = shown_score(None, {'score': 781, 'as_of': '2026-12-01', 'entered_on': '2026-12-02', 'bureau_label': None,
                           'status': 'current', 'scale_min': 300, 'scale_max': 900})
    assert chat_credit_line(s) == ('781 (Good band, 750 to 900 on the usual 300 to 900 range; typed by the user, '
                                   'not checked with a credit bureau; score date 2026-12-01; NOT on their profile, '
                                   'so the health score leaves the credit part out)')


def test_rules_only_score_breakdown_names_the_credit_page_score(client):
    """Local e2e run, 14 Dec 2026: the rules-only reply said "Credit score: not scored yet (unknown)" while the
    Credit page showed a dated 620 (Low band) that was not on the profile."""
    a = auth(client, 'agree-rules@example.com')
    assert client.post('/profile', headers=a, json=PROFILE).status_code == 200
    day = (date.today() - timedelta(days=2)).isoformat()
    assert client.post('/credit/manual', headers=a, json={'score': 620, 'as_of': day}).status_code == 201
    shown = client.get('/credit/manual', headers=a).json()['shown']
    assert (shown['score'], shown['band']['label'], shown['counts_for_health']) == (620, 'Low', False)
    assert client.post('/analysis', headers=a, json={'analysis_type': 'health'}).status_code == 200
    r = client.post('/chat', headers=a, json={'message': 'Why is my health score what it is?'})
    assert r.status_code == 200, r.text
    reply = str(r.json())
    assert 'not scored yet (unknown)' not in reply
    assert 'Credit score: not scored, because your Credit page score (620, Low band) is not on your profile' in reply
