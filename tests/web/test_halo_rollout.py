import pytest
from playwright.sync_api import expect
from tests.web.test_ui import live_url, signup  # noqa: F401

PUBLIC = ['', 'demo', 'login', 'signup']
SIGNED_IN = ['dashboard', 'monthly', 'statements', 'planning', 'reports', 'health', 'portfolio', 'stocks',
             'credit', 'chat', 'household', 'protection', 'reminders', 'profile', 'settings', 'more']


def _no_overflow(page):
    return page.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1')


@pytest.mark.parametrize('theme', ['light', 'dark'])
def test_every_route_fits_320px_in_both_themes(page, live_url, theme):
    page.emulate_media(color_scheme=theme, reduced_motion='reduce')
    page.set_viewport_size({'width': 320, 'height': 740})
    for route in PUBLIC:
        page.goto(f'{live_url}/app/#/{route}')
        page.wait_for_timeout(300)
        assert _no_overflow(page), f'public route {route or "landing"} overflows at 320px ({theme})'
    signup(page, live_url)
    for route in SIGNED_IN:
        page.goto(f'{live_url}/app/#/{route}')
        page.wait_for_timeout(500)
        assert _no_overflow(page), f'route {route} overflows at 320px ({theme})'


@pytest.mark.parametrize('theme', ['light', 'dark'])
def test_primary_action_is_lime_with_dark_text_and_visible_edge(page, live_url, theme):
    page.emulate_media(color_scheme=theme)
    page.goto(f'{live_url}/app/#/login')
    button = page.get_by_role('button', name='Log in', exact=True)
    expect(button).to_be_visible()
    style = button.evaluate('e => { const c = getComputedStyle(e); return [c.backgroundColor, c.color, c.borderTopColor]; }')
    assert style[0] == 'rgb(212, 242, 60)'
    assert style[1] == 'rgb(20, 21, 12)'
    # Light mode needs a dark edge because lime is 1.1:1 against the cream page; dark mode does not.
    assert style[2] == ('rgb(94, 107, 0)' if theme == 'light' else 'rgb(212, 242, 60)')


def test_landing_has_no_motion_toggle_and_planning_has_no_competing_lime(page, live_url):
    page.goto(f'{live_url}/app/#/')
    expect(page.get_by_role('button', name='Pause motion')).to_have_count(0)
    expect(page.get_by_role('button', name='Play motion')).to_have_count(0)
    signup(page, live_url)
    page.goto(f'{live_url}/app/#/planning')
    expect(page.get_by_role('heading', name='Plan', exact=True)).to_be_visible()
    assert page.locator('.ui-btn-primary').count() <= 1


def test_main_container_shows_no_focus_ring_after_navigation(page, live_url):
    signup(page, live_url)
    page.goto(f'{live_url}/app/#/reports')
    page.wait_for_timeout(500)
    assert page.evaluate("getComputedStyle(document.querySelector('main')).outlineStyle") in ('none', '')
