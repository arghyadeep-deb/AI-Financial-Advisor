"""QA: a backdated credit entry updates history only, unless "Also use this as my current score" is ticked. Synthetic bodies."""
import json

from playwright.sync_api import expect
from tests.web.test_ui import live_url, signup, tracker  # noqa: F401

PROFILE = {'age': 30, 'employment_type': 'salaried', 'risk_tolerance': 'moderate', 'investment_horizon': 'long',
           'monthly_income_paise': 6000000, 'monthly_expenses_paise': 3500000, 'existing_savings_paise': 0,
           'existing_investments_paise': 0, 'existing_debts_paise': 0, 'monthly_debt_payment_paise': 0,
           'credit_score': 300, 'financial_goals': [], 'top_spend_categories': [], 'revision': 1, 'needs_reentry': []}
LATEST = {'id': 'e1', 'status': 'current', 'score': 300, 'as_of': '2026-12-01', 'age_days': 1, 'source': 'user_reported',
          'scale_min': 300, 'scale_max': 900, 'cards': [], 'bureau_label': None}


def open_credit(page, live_url):
    signup(page, live_url)
    posts = []
    page.route('**/profile/status', lambda r: r.fulfill(json={'exists': True}))

    def profile(route):
        if route.request.method == 'POST':
            posts.append(json.loads(route.request.post_data or '{}'))
            route.fulfill(json={**PROFILE, 'credit_score': posts[-1].get('credit_score'), 'revision': 2})
        else:
            route.fulfill(json=PROFILE)
    page.route('**/profile', profile)

    def manual(route):
        if route.request.method == 'POST':
            body = json.loads(route.request.post_data or '{}')
            route.fulfill(status=201, json={**LATEST, 'id': 'e2', 'score': body['score'], 'as_of': body['as_of'],
                                            'backdated': True, 'updates_current_score': False,
                                            'latest_dated': {'score': 300, 'as_of': '2026-12-01'}})
        else:
            route.fulfill(json={'latest': LATEST, 'history': [LATEST], 'provider': {'status': 'disabled'}})
    page.route('**/credit/manual', manual)
    page.evaluate("location.hash = '#/credit'")
    expect(page.get_by_role('heading', name='Your credit score')).to_be_visible()
    return posts


def test_backdated_entry_leaves_profile_score_alone_by_default(page, live_url, tracker):
    posts = open_credit(page, live_url)
    expect(page.get_by_label('Also use this as my current score')).to_have_count(0)   # not backdated yet
    page.get_by_label('Credit score (300 to 900)').fill('550')
    page.get_by_label('Date of this score').fill('2026-10-01')
    box = page.get_by_label('Also use this as my current score')
    expect(box).to_be_visible()
    expect(box).not_to_be_checked()
    page.get_by_role('button', name='Save entry').click()
    expect(page.get_by_text('Saved to your history.')).to_be_visible()
    assert posts == []


def test_backdated_entry_updates_profile_only_when_opted_in(page, live_url):
    posts = open_credit(page, live_url)
    page.get_by_label('Credit score (300 to 900)').fill('550')
    page.get_by_label('Date of this score').fill('2026-10-01')
    page.get_by_label('Also use this as my current score').check()
    page.get_by_role('button', name='Save entry').click()
    expect(page.get_by_text('Credit entry saved.').first).to_be_visible()
    page.wait_for_timeout(300)
    assert [p['credit_score'] for p in posts] == [550]
