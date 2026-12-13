"""Goal tracking (pilot preview): checked status and monthly amount for each saved goal.

Every expected figure below is worked out by hand in the comments. Amounts are integer paise;
the engine keeps them to whole rupees (needs rounded up, available amounts rounded down).

How goals share the monthly safe-to-invest amount: in priority order, priority 1 first, as
engines.planning.goal_requirements does; the result also gives the combined need of all goals
against the total safe-to-invest amount.
"""
import json
import uuid
from datetime import date

import pytest

import backend.services.chat_service as cs
from backend.core.config import config
from backend.services import output_guard
from engines import goal_tracking as gt
from engines.advice import ContributionEligibility, incompatible_instruction, unsupported_projection
from tests.test_stage_c_statements import synthetic_config  # noqa: F401  (fixture)
from tests.test_stage_d import ist_today

RS = 100                      # paise in a rupee
AS_OF = date(2026, 12, 13)


def goal(label, target_rs, saved_rs, target_date, priority=1, **extra):
    return {'id': label.lower(), 'label': label, 'priority': priority, 'target_date': target_date,
            'target_paise': None if target_rs is None else target_rs * RS, 'allocated_paise': saved_rs * RS, **extra}


def only(result):
    assert len(result['goals']) == 1
    return result['goals'][0]


def all_text(result):
    parts = list(result['notes']) + [result['summary'] or '']
    for g in result['goals']:
        parts += [g['status_label'], g['note'], *g['maths']]
    return ' '.join(parts)


# ── engine: one goal ──────────────────────────────────────────────────────

def test_on_track_goal():
    # ₹6,00,000 target, ₹1,20,000 saved: ₹4,80,000 left. 13 Dec 2026 -> 13 Dec 2028 = 24 months.
    # ₹4,80,000 / 24 = ₹20,000 a month, within ₹25,000 safe to invest.
    result = gt.track([goal('Car', 600_000, 120_000, '2028-12-13')], AS_OF, 25_000 * RS)
    g = only(result)
    assert g['status'] == gt.ON_TRACK and g['status_label'] == 'On track'
    assert g['remaining_paise'] == 480_000 * RS and g['months_left'] == 24
    assert g['required_monthly_paise'] == 20_000 * RS
    assert g['more_needed_monthly_paise'] is None
    assert result['monthly_room_left_paise'] == 5_000 * RS
    assert '₹4,80,000 ÷ 24 = ₹20,000 a month' in ' '.join(g['maths'])
    assert result['assumed_annual_return_percent'] == 0 and g['assumed_annual_return_percent'] == 0


def test_short_goal_shows_gap():
    # ₹3,00,000, nothing saved, 12 months: ₹25,000 a month. Safe to invest ₹10,000: gap ₹15,000.
    result = gt.track([goal('Bike', 300_000, 0, '2027-12-13')], AS_OF, 10_000 * RS)
    g = only(result)
    assert g['status'] == gt.NEEDS_MORE and g['status_label'] == 'Needs more each month'
    assert g['required_monthly_paise'] == 25_000 * RS
    assert g['room_for_goal_paise'] == 10_000 * RS
    assert g['more_needed_monthly_paise'] == 15_000 * RS
    assert 'a gap of ₹15,000 a month' in g['note']
    assert result['summary'] == '1 goal: 1 needs ₹15,000 more a month in total.'


@pytest.mark.parametrize('saved_rs', [100_000, 150_000])
def test_saved_amount_already_covers_target(saved_rs):
    # Saved ₹1,00,000 (or more) against a ₹1,00,000 target: ₹0 left, ₹0 a month, no room used.
    result = gt.track([goal('Phone', 100_000, saved_rs, '2027-06-13')], AS_OF, 5_000 * RS)
    g = only(result)
    assert g['status'] == gt.ON_TRACK and g['reason'] == 'target_set_aside'
    assert g['remaining_paise'] == 0 and g['required_monthly_paise'] == 0
    assert result['monthly_room_left_paise'] == 5_000 * RS
    assert 'covers the target amount' in g['note']


def test_target_date_passed():
    # 1 Nov 2026 is before 13 Dec 2026: no months left, ₹40,000 still to set aside, no monthly figure.
    result = gt.track([goal('Trip', 50_000, 10_000, '2026-11-01')], AS_OF, 25_000 * RS)
    g = only(result)
    assert g['status'] == gt.DATE_PASSED and g['status_label'] == 'Target date passed'
    assert g['months_left'] == 0 and g['remaining_paise'] == 40_000 * RS
    assert g['required_monthly_paise'] is None
    assert result['monthly_room_left_paise'] == 25_000 * RS
    assert '₹40,000 still to set aside' in g['note']


def test_target_date_passed_but_target_already_set_aside_is_on_track():
    g = only(gt.track([goal('Trip', 50_000, 50_000, '2026-11-01')], AS_OF, 0))
    assert g['status'] == gt.ON_TRACK and g['reason'] == 'target_set_aside'


@pytest.mark.parametrize('target_rs,target_date,reason', [
    (None, '2028-12-13', 'target_amount_missing'),
    (0, '2028-12-13', 'target_amount_missing'),
    (100_000, None, 'target_date_missing'),
    (100_000, 'not-a-date', 'target_date_missing'),
])
def test_missing_date_or_amount(target_rs, target_date, reason):
    result = gt.track([goal('House', target_rs, 0, target_date)], AS_OF, 25_000 * RS)
    g = only(result)
    assert g['status'] == gt.MISSING_DETAILS and g['status_label'] == 'Missing details'
    assert g['reason'] == reason and g['required_monthly_paise'] is None
    assert result['monthly_room_left_paise'] == 25_000 * RS
    assert result['summary'] == '1 goal: 1 with missing details.'


def test_safe_to_invest_not_checked_yet_is_missing_details_with_the_monthly_need():
    # ₹1,20,000 over 12 months = ₹10,000 a month, but there is no checked amount to compare with.
    result = gt.track([goal('Car', 120_000, 0, '2027-12-13')], AS_OF, None, room_reason='complete your profile first')
    g = only(result)
    assert g['status'] == gt.MISSING_DETAILS and g['reason'] == 'monthly_room_unknown'
    assert g['required_monthly_paise'] == 10_000 * RS
    assert result['monthly_room_paise'] is None and result['combined_gap_monthly_paise'] is None
    assert result['notes'][0] == 'Advisor has not checked your safe-to-invest amount yet: complete your profile first.'


def test_zero_safe_to_invest():
    # ₹2,40,000 over 24 months = ₹10,000 a month; ₹0 safe to invest, so the whole ₹10,000 is the gap.
    result = gt.track([goal('Car', 240_000, 0, '2028-12-13')], AS_OF, 0, shortfall_paise=5_000 * RS)
    g = only(result)
    assert g['status'] == gt.NEEDS_MORE
    assert g['room_for_goal_paise'] == 0 and g['more_needed_monthly_paise'] == 10_000 * RS
    assert result['combined_gap_monthly_paise'] == 10_000 * RS
    assert result['notes'][0].startswith('Your expenses are above your income by ₹5,000 a month')


# ── engine: several goals ─────────────────────────────────────────────────

def test_goals_share_the_safe_to_invest_amount_in_priority_order():
    # Safe to invest ₹25,000 a month.
    # Priority 1, Car: ₹4,80,000 left / 24 months = ₹20,000. Fits; ₹5,000 left over.
    # Priority 2, House: ₹3,60,000 / 24 months = ₹15,000. Only ₹5,000 is left: gap ₹10,000.
    # Priority 3, Holiday: ₹12,000 / 12 months = ₹1,000. Nothing left: gap ₹1,000.
    # Combined need ₹20,000 + ₹15,000 + ₹1,000 = ₹36,000 against ₹25,000: combined gap ₹11,000.
    goals = [goal('Holiday', 12_000, 0, '2027-12-13', priority=3),
             goal('House', 360_000, 0, '2028-12-13', priority=2),
             goal('Car', 600_000, 120_000, '2028-12-13', priority=1)]
    result = gt.track(goals, AS_OF, 25_000 * RS)
    car, house, holiday = result['goals']
    assert [car['label'], house['label'], holiday['label']] == ['Car', 'House', 'Holiday']
    assert car['status'] == gt.ON_TRACK and car['room_for_goal_paise'] == 25_000 * RS
    assert house['status'] == gt.NEEDS_MORE and house['room_for_goal_paise'] == 5_000 * RS
    assert house['more_needed_monthly_paise'] == 10_000 * RS
    assert holiday['status'] == gt.NEEDS_MORE and holiday['room_for_goal_paise'] == 0
    assert holiday['more_needed_monthly_paise'] == 1_000 * RS
    assert result['split_rule'] == 'priority_order'
    assert result['combined_required_monthly_paise'] == 36_000 * RS
    assert result['combined_gap_monthly_paise'] == 11_000 * RS
    assert result['monthly_room_left_paise'] == 0
    assert 'Goals share the safe-to-invest amount in priority order, priority 1 first' in ' '.join(result['notes'])
    assert ('All your goals together need ₹36,000 a month, against ₹25,000 a month safe to invest: '
            'a gap of ₹11,000 a month.') in result['notes']
    assert result['summary'] == '3 goals: 1 on track, 2 need ₹11,000 more a month in total.'


def test_goals_that_need_nothing_more_do_not_use_the_amount():
    # A covered goal and a passed goal at priority 1 use nothing, so priority 2 gets all ₹10,000.
    goals = [goal('Phone', 50_000, 50_000, '2027-12-13'), goal('Trip', 50_000, 0, '2026-01-01'),
             goal('Car', 120_000, 0, '2027-12-13', priority=2)]
    result = gt.track(goals, AS_OF, 10_000 * RS)
    car = next(g for g in result['goals'] if g['label'] == 'Car')
    assert car['status'] == gt.ON_TRACK and car['room_for_goal_paise'] == 10_000 * RS
    assert result['combined_required_monthly_paise'] == 10_000 * RS and result['combined_gap_monthly_paise'] == 0


# ── engine: rounding, inflation and wording ──────────────────────────────

def test_rounding_never_flatters_the_check():
    # ₹1,00,000 / 7 months = ₹14,285.71 -> ₹14,286 (rounded up). Saved ₹50.50 -> ₹50 (rounded down),
    # so ₹1,00,050 - ₹50 = ₹1,00,000. Safe to invest ₹14,285.99 -> ₹14,285 (rounded down): a ₹1 gap.
    g = only(gt.track([goal('Car', 100_050, 0, '2027-07-13', allocated_paise=5_050)], AS_OF, 1_428_599))
    assert g['saved_paise'] == 50 * RS and g['remaining_paise'] == 100_000 * RS and g['months_left'] == 7
    assert g['required_monthly_paise'] == 14_286 * RS
    assert g['room_for_goal_paise'] == 14_285 * RS and g['more_needed_monthly_paise'] == 1 * RS
    assert all(v % RS == 0 for v in (g['saved_paise'], g['target_paise'], g['remaining_paise'], g['required_monthly_paise']))


def test_present_value_goal_uses_the_users_own_inflation_assumption():
    # ₹1,00,000 in today's rupees at 6% a year for 12 months = ₹1,06,000; / 12 = ₹8,833.33 -> ₹8,834.
    g = only(gt.track([goal('Car', 100_000, 0, '2027-12-13', value_basis='present', inflation_bps=600)],
                      AS_OF, 10_000 * RS))
    assert g['target_paise'] == 106_000 * RS and g['required_monthly_paise'] == 8_834 * RS
    assert g['inflation_percent'] == 6.0 and g['status'] == gt.ON_TRACK
    assert "in today's rupees" in g['maths'][0] and '6%' in g['maths'][0]


@pytest.mark.parametrize('paise,text', [(0, '₹0'), (27_200_000, '₹2,72,000'), (27_200_050, '₹2,72,001'),
                                         (12_345_678_900, '₹12,34,56,789'), (99_949, '₹999')])
def test_indian_rupee_format_without_paise(paise, text):
    assert gt.inr(paise) == text


def test_wording_is_educational_and_never_promises():
    goals = [goal('Car', 600_000, 120_000, '2028-12-13'), goal('House', 3_600_000, 0, '2028-12-13', priority=2),
             goal('Trip', 50_000, 0, '2026-01-01'), goal('Bike', None, 0, '2027-01-01'),
             goal('Phone', 10_000, 10_000, '2027-01-01')]
    for room in (25_000 * RS, 0, None):
        text = all_text(gt.track(goals, AS_OF, room)).lower()
        for banned in ('you will', "you'll", 'guarantee', 'assured', 'you are on track', "you're on track", 'definitely'):
            assert banned not in text
        assert not output_guard.unchecked_claim(text)
        assert 'not a promise' in text and '0% return' in text


# ── chat: rules-only reply from the checked figures ───────────────────────

def test_chat_reply_passes_the_output_guard_even_with_nothing_safe_to_invest():
    goals = [goal('Car', 240_000, 0, '2028-12-13'), goal('Retirement', 5_000_000, 0, '2050-12-13', priority=2),
             goal('Trip', 50_000, 0, '2026-01-01'), goal('Bike', None, 0, '2027-01-01')]
    for room in (25_000 * RS, 0, None):
        reply = cs.goal_tracking_reply('Asha', gt.track(goals, AS_OF, room), 'how are my goals doing?')
        assert not output_guard.unchecked_claim(reply)
        assert not unsupported_projection(reply)
        assert not incompatible_instruction(reply, ContributionEligibility(0, 'nothing to invest'))
        assert 'not a promise' in reply


def test_chat_reply_names_only_the_goal_asked_about():
    goals = [goal('Car', 240_000, 0, '2028-12-13'), goal('House', 360_000, 0, '2028-12-13', priority=2)]
    reply = cs.goal_tracking_reply('Asha', gt.track(goals, AS_OF, 25_000 * RS), 'Am I on track for my car goal?')
    # ₹2,40,000 / 24 = ₹10,000 a month, within ₹25,000.
    assert '“Car”: on track.' in reply and '₹10,000 a month for 24 months is needed' in reply
    assert 'House' not in reply


@pytest.mark.parametrize('question,asks', [
    ('Am I on track for my car goal?', True), ('How are my goals doing?', True),
    ('How much do I need each month for my house goal?', True), ('What goals should I set?', False),
    ('How do I reduce my spending?', False),
])
def test_goal_status_questions(question, asks):
    assert bool(cs._GOAL_Q.search(question)) is asks


# ── API and service ───────────────────────────────────────────────────────

PROFILE = dict(age=30, employment_type="salaried", monthly_income="100000", monthly_expenses="40000",
               existing_savings="300000", existing_investments="0", existing_debts="0", monthly_debt_payment="0",
               risk_tolerance="moderate", investment_horizon="long")


def _pilot(monkeypatch, on=True):
    monkeypatch.setattr(config, 'PILOT_PREVIEW_FEATURES', on)
    monkeypatch.setattr(config, 'SIGNUP_INVITE_ONLY', on)
    monkeypatch.setattr(config, 'SIGNUP_ALLOWED_EMAILS', frozenset({'owner@example.com'}) if on else frozenset())


def account(client, profile=True):
    body = client.post("/auth/signup", json={"adult_confirmed": True, "email": f"goals-{uuid.uuid4().hex}@example.com",
                                             "full_name": "Synthetic Owner", "password": "Correct-Horse-9"}).json()
    headers = {"Authorization": f"Bearer {body['access_token']}"}
    if profile:
        assert client.post("/profile", headers=headers, json=PROFILE).status_code == 200
    return headers


def add_goal(client, headers, label, target_rs, saved_rs, target_date, priority=1):
    accounts = client.get('/statement-accounts', headers=headers).json()
    if not accounts:
        created = client.post('/statement-accounts', headers=headers, json={'label': 'Synthetic A', 'token': 'SYNTH_A'})
        assert created.status_code == 201
        accounts = [created.json()]
    r = client.post('/goals', headers=headers, json={
        'expected_revision': 0, 'idempotency_key': uuid.uuid4().hex, 'reason': 'Synthetic goal',
        'data': {'label': label, 'target_paise': target_rs * RS, 'allocated_paise': saved_rs * RS,
                 'target_date': target_date.isoformat(), 'priority': priority, 'funding_account_id': accounts[0]['id']}})
    assert r.status_code == 201, r.text


def two_years_out():
    # Day 1 of this month two years on: always exactly 24 saving months from any day this month.
    today = ist_today()
    return date(today.year + 2, today.month, 1)


def test_goal_tracking_closed_by_default(client):
    headers = account(client)
    cap = client.get('/capabilities/goal-tracking', headers=headers)
    assert cap.json() == {'feature': 'goal_tracking', 'state': 'disabled',
                          'notice': 'Goal tracking is not available in this build.'}
    assert cap.headers['cache-control'] == 'no-store'
    assert client.get('/goal-tracking', headers=headers).status_code == 404
    assert client.get('/goal-tracking').status_code == 401
    assert client.get('/capabilities/goal-tracking').status_code == 401


def test_goal_tracking_from_saved_goals_and_checked_safe_to_invest(client, monkeypatch, synthetic_config):
    headers, other = account(client), account(client)   # sign up before the invite list applies
    _pilot(monkeypatch)
    assert client.get('/capabilities/goal-tracking', headers=headers).json()['state'] == 'empty'
    assert client.get('/goal-tracking', headers=headers).json()['state'] == 'empty'
    # Income ₹1,00,000 - expenses ₹40,000 = ₹60,000; emergency fund full; less the 10% buffer = ₹54,000 safe to invest.
    snap = client.get('/finance-snapshot', headers=headers).json()['snapshot']
    assert snap['available_contribution_paise'] == 54_000 * RS
    when = two_years_out()
    add_goal(client, headers, 'Car', 600_000, 120_000, when)                # ₹4,80,000 / 24 = ₹20,000
    add_goal(client, headers, 'House', 1_200_000, 0, when, priority=2)      # ₹12,00,000 / 24 = ₹50,000
    add_goal(client, headers, 'Phone', 50_000, 50_000, when, priority=3)    # already set aside
    assert client.get('/capabilities/goal-tracking', headers=headers).json()['state'] == 'data'
    body = client.get('/goal-tracking', headers=headers).json()
    assert body['state'] == 'data' and body['monthly_room_paise'] == 54_000 * RS
    car, house, phone = body['goals']
    assert (car['label'], car['status'], car['required_monthly_paise']) == ('Car', 'on_track', 20_000 * RS)
    # ₹54,000 - ₹20,000 = ₹34,000 left for House; ₹50,000 - ₹34,000 = ₹16,000 gap.
    assert (house['status'], house['room_for_goal_paise'], house['more_needed_monthly_paise']) == \
        ('needs_more', 34_000 * RS, 16_000 * RS)
    assert (phone['status'], phone['reason'], phone['required_monthly_paise']) == ('on_track', 'target_set_aside', 0)
    assert body['combined_required_monthly_paise'] == 70_000 * RS and body['combined_gap_monthly_paise'] == 16_000 * RS
    # Another person sees none of it.
    assert client.get('/goal-tracking', headers=other).json()['goals'] == []

    # Chat answers "am I on track for my car goal?" from the same checked figures, with no model call.
    def model(**kw):
        pytest.fail('Goal status must come from fixed rules, not the model')
    monkeypatch.setattr(cs, 'call_llm', model)
    monkeypatch.setattr(cs, 'stream_llm', model)
    out = client.post('/chat', headers=headers, json={'message': 'Am I on track for my car goal?',
                                                      'client_message_id': uuid.uuid4().hex}).json()
    assert out['reply_source'] == 'rules_goal_tracking' and out['status'] == 'ok'
    assert '“Car”: on track.' in out['reply'] and '₹20,000 a month for 24 months is needed' in out['reply']
    assert 'House' not in out['reply']
    stream = client.post('/chat/stream', headers=headers, json={'message': 'How are my goals doing?',
                                                                'client_message_id': uuid.uuid4().hex})
    assert stream.status_code == 200
    events = [json.loads(line[len('data: '):]) for line in stream.text.splitlines() if line.startswith('data: ')]
    done = next(e for e in events if e.get('done'))
    assert done['reply_source'] == 'rules_goal_tracking' and 'a gap of ₹16,000 a month' in done['full_reply']

    # Switched off again: the page section and the chat answer both go away.
    _pilot(monkeypatch, on=False)
    assert client.get('/capabilities/goal-tracking', headers=headers).json()['state'] == 'disabled'
    assert client.get('/goal-tracking', headers=headers).status_code == 404
    from backend.services.goal_tracking_service import checked_summary
    assert checked_summary(None, 1) is None


def test_without_a_profile_goals_show_missing_details(client, monkeypatch, synthetic_config):
    headers = account(client, profile=False)
    _pilot(monkeypatch)
    add_goal(client, headers, 'Car', 120_000, 0, two_years_out())   # ₹1,20,000 / 24 = ₹5,000
    g = only(client.get('/goal-tracking', headers=headers).json())
    assert g['status'] == 'missing_details' and g['reason'] == 'monthly_room_unknown'
    assert g['required_monthly_paise'] == 5_000 * RS


def test_goal_question_with_no_saved_goals_says_so(client, monkeypatch, synthetic_config):
    """Local e2e run, 14 Dec 2026: "Am I on track for my goals?" with no saved goal got an unrelated reply."""
    headers = account(client)
    _pilot(monkeypatch)
    assert client.get('/capabilities/goal-tracking', headers=headers).json()['state'] == 'empty'

    def model(**kw):
        pytest.fail('Goal status must come from fixed rules, not the model')
    monkeypatch.setattr(cs, 'call_llm', model)
    monkeypatch.setattr(cs, 'stream_llm', model)
    out = client.post('/chat', headers=headers, json={'message': 'Am I on track for my goals?',
                                                      'client_message_id': uuid.uuid4().hex}).json()
    assert out['reply_source'] == 'rules_goal_tracking' and out['status'] == 'ok'
    assert 'no saved goals in Plan yet' in out['reply'] and 'Plan, Goals' in out['reply']
    # Switched off: no goal answer at all.
    _pilot(monkeypatch, on=False)
    out = client.post('/chat', headers=headers, json={'message': 'Am I on track for my goals?',
                                                      'client_message_id': uuid.uuid4().hex}).json()
    assert 'no saved goals in Plan yet' not in out['reply']


def test_goal_next_step_does_not_send_a_complete_profile_back_to_profile(monkeypatch):
    """Local e2e run, 14 Dec 2026: after a verified imported month the goal note said "Complete your income,
    expenses, savings and debt payment in Profile." although the profile was complete."""
    from dataclasses import replace
    from backend.services import finance_snapshot_service, goal_tracking_service as service
    from engines.cashflow import build_snapshot
    profile_snap = build_snapshot({'income_paise': 60_000 * RS, 'expenses_paise': 35_000 * RS,
                                   'savings_paise': 200_000 * RS, 'investments_paise': 0, 'debt_balance_paise': 0,
                                   'monthly_debt_payment_paise': 0, 'credit_score': 900}, owner_id=1, profile_revision=1)
    ledger_snap = replace(profile_snap, coverage='observed_ledger;household_inventory_unconfirmed;historical_month',
                          available_contribution_paise=None, flow_capacity_paise=None, contribution_status='unavailable',
                          contribution_reason='Income and spending come from your imported bank entries.')
    monkeypatch.setattr(service, '_goals', lambda db, owner: [goal('Bike', 120_000, 0, '2027-12-01')])
    monkeypatch.setattr(finance_snapshot_service, 'current_snapshot', lambda db, owner: ledger_snap)
    result = service.compute(None, 1, as_of=AS_OF)
    bike = only(result)
    assert (bike['status'], bike['reason']) == ('missing_details', 'monthly_room_unknown')
    reply = cs.goal_tracking_reply('Dev', result, 'Am I on track for my bike goal?')
    for text in (bike['note'], reply):
        assert 'in Profile' not in text and 'imported bank month' in text
    # A profile that really is incomplete still gets the Profile step.
    monkeypatch.setattr(finance_snapshot_service, 'current_snapshot', lambda db, owner: replace(
        profile_snap, available_contribution_paise=None, contribution_status='unavailable'))
    bike = only(service.compute(None, 1, as_of=AS_OF))
    assert 'Complete your income, expenses, savings and debt payment in Profile.' in bike['note']
