"""Snapshot contract in the UI: expected_snapshot_id, 409 stale_snapshot, late replies, and source conflicts. Synthetic bodies."""
import json
from playwright.sync_api import expect
from tests.web.test_ui import live_url, signup, save_profile, tracker  # noqa: F401

A, B, C = 'fs1-aaaaaaaa', 'fs1-bbbbbbbb', 'fs1-cccccccc'


def stale_body(expected, current):
    return {'detail': {'code': 'stale_snapshot', 'expected_snapshot_id': expected, 'current_snapshot_id': current,
                       'message': 'The snapshot changed.'}}


def conflict_row(metric, profile, ledger, conflict=True, used='ledger'):
    return {'metric': metric, 'period': '2026-01', 'profile_paise': profile, 'ledger_paise': ledger, 'used_paise': ledger,
            'used_source': used, 'conflict': conflict, 'combined': False,
            'status': 'conflict' if conflict else 'agree'}


def last_body(conflicts=None):
    return {'found': True, 'status': 'complete', 'stale': False, 'completed_at': '2026-01-31T10:00:00',
            'snapshot': {'income_paise': 4500000, 'expenses_paise': 3000000, 'surplus_paise': 1500000,
                         'available_contribution_paise': 500000, 'flow_capacity_paise': 600000, 'emergency_gap_paise': 100000,
                         'as_of': '2026-01', 'source_conflicts': conflicts or []},
            'results': {'health': {'overall_score': 70, 'grade': 'B'}, 'investment': {}, 'simulation': {}, 'summary': {}}}


class Env:
    """Mutable current snapshot id plus the request bodies the page sent."""
    def __init__(self, page, conflicts=None):
        self.id = A
        self.snap_calls = 0
        self.bodies = []
        self.conflicts = conflicts
        page.route('**/finance-snapshot', self.snapshot)
        page.route('**/analysis/last', lambda r: r.fulfill(json=last_body(self.conflicts)))

    def snapshot(self, route):
        self.snap_calls += 1
        route.fulfill(json={'contract_version': 'finance-snapshot.v1', 'found': True, 'snapshot_id': self.id, 'snapshot': last_body()['snapshot']})


def settle(page, env, minimum):
    for _ in range(80):
        if env.snap_calls >= minimum:
            return
        page.wait_for_timeout(100)
    raise AssertionError('snapshot was never loaded')


def wait_held(page, held):
    for _ in range(50):
        if 'route' in held:
            return
        page.wait_for_timeout(100)
    raise AssertionError('request was never sent')


def test_stale_analysis_shows_notice_reloads_and_retry_sends_new_id(page, live_url):
    env = Env(page)

    def analysis(route):
        if route.request.method != 'POST':
            return route.continue_()
        body = json.loads(route.request.post_data)
        env.bodies.append(body.get('expected_snapshot_id'))
        if len(env.bodies) == 1:
            env.id = B
            return route.fulfill(status=409, json=stale_body(A, B))
        route.fulfill(json={'status': 'complete', 'is_scenario': False})

    page.route('**/analysis', analysis)
    signup(page, live_url)
    save_profile(page)
    settle(page, env, 1)
    page.get_by_role('button', name='Run analysis again').click()
    notice = page.get_by_role('status').filter(has_text='Your numbers changed.')
    expect(notice).to_be_visible()
    expect(notice).to_contain_text('we reloaded them')
    notice.get_by_role('button', name='Try again').click()
    expect(page.get_by_text('Your numbers changed.')).to_have_count(0)
    assert env.bodies == [A, B]


def test_late_analysis_reply_for_older_numbers_is_discarded(page, live_url):
    env = Env(page)
    held = {}

    def analysis(route):
        if route.request.method != 'POST':
            return route.continue_()
        held['route'] = route

    page.route('**/analysis', analysis)
    signup(page, live_url)
    save_profile(page)
    settle(page, env, 1)
    page.evaluate("location.hash = '#/health'")
    page.get_by_role('button', name='Try this what-if').click()
    wait_held(page, held)
    before = env.snap_calls
    env.id = C                                    # the numbers move on while the what-if is still running
    page.evaluate("window.dispatchEvent(new Event('focus'))")
    settle(page, env, before + 1)
    page.wait_for_timeout(300)
    held['route'].fulfill(json={'status': 'complete', 'is_scenario': True, 'results': {'health': {'overall_score': 99, 'grade': 'A'}}})
    expect(page.get_by_text('Your numbers changed while you were working', exact=False)).to_be_visible()
    expect(page.get_by_text('What-if score')).to_have_count(0)


def open_chat(page, live_url, env):
    signup(page, live_url)
    page.evaluate("location.hash = '#/chat'")
    expect(page.get_by_role('heading', name='Ask the advisor')).to_be_visible()
    settle(page, env, 1)


def sse(reply):
    return ('data: ' + json.dumps({'thread_id': 1, 'chunk': reply}) + '\n\n'
            'data: ' + json.dumps({'thread_id': 1, 'done': True, 'full_reply': reply, 'status': 'ok'}) + '\n\n')


def test_stale_chat_keeps_the_question_and_ask_again_succeeds(page, live_url):
    env = Env(page)

    def stream(route):
        env.bodies.append(json.loads(route.request.post_data).get('expected_snapshot_id'))
        if len(env.bodies) == 1:
            env.id = B
            return route.fulfill(status=409, json=stale_body(A, B))
        route.fulfill(status=200, content_type='text/event-stream', body=sse('Fresh answer from new numbers.'))

    page.route('**/chat/stream', stream)
    open_chat(page, live_url, env)
    page.fill('#chat_in', 'What is my savings rate?')
    page.get_by_role('button', name='Send').click()
    notice = page.get_by_role('status').filter(has_text='Your numbers changed.')
    expect(notice).to_be_visible()
    expect(page.locator('#chat_in')).to_have_value('What is my savings rate?')
    notice.get_by_role('button', name='Ask again').click()
    expect(page.locator('.msg.assistant')).to_contain_text('Fresh answer from new numbers.')
    assert env.bodies == [A, B]


def test_late_chat_reply_after_numbers_changed_is_discarded(page, live_url):
    env = Env(page)
    held = {}
    page.route('**/chat/stream', lambda route: held.setdefault('route', route))
    open_chat(page, live_url, env)
    page.fill('#chat_in', 'How am I doing?')
    page.get_by_role('button', name='Send').click()
    wait_held(page, held)
    before = env.snap_calls
    env.id = C
    page.evaluate("window.dispatchEvent(new Event('focus'))")
    settle(page, env, before + 1)
    page.wait_for_timeout(300)
    held['route'].fulfill(status=200, content_type='text/event-stream', body=sse('Old numbers answer.'))
    expect(page.get_by_text('Your numbers changed.', exact=False).first).to_be_visible()
    expect(page.get_by_text('Old numbers answer.')).to_have_count(0)
    expect(page.locator('#chat_in')).to_have_value('How am I doing?')


def test_dashboard_and_reports_show_both_values_when_sources_conflict(page, live_url):
    rows = [conflict_row('income_paise', 5000000, 4500000), conflict_row('expenses_paise', None, 3000000),
            conflict_row('expenses_paise', 3000000, 3000000, conflict=False)]
    Env(page, conflicts=rows)
    signup(page, live_url)
    save_profile(page)
    income = page.get_by_role('status').filter(has_text='Income differs between two sources.')
    expect(income).to_contain_text('You declared ₹50,000.00')
    expect(income).to_contain_text('your account entries for January 2026 show ₹45,000.00')
    expect(income).to_contain_text('We use your account entries')
    expect(income).to_contain_text('never added together')
    spend = page.get_by_role('status').filter(has_text='Spending differs between two sources.')
    expect(spend).to_contain_text('You declared unknown')
    expect(spend).to_contain_text('show ₹30,000.00')
    page.evaluate("location.hash = '#/reports'")
    expect(page.get_by_role('heading', name='Reports')).to_be_visible()
    expect(page.get_by_role('status').filter(has_text='Income differs between two sources.')).to_be_visible()
