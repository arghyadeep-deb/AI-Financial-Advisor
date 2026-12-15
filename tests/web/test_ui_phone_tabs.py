from playwright.sync_api import expect
from tests.web.test_ui import live_url, signup  # noqa: F401


def test_phone_tabs_follow_core_hierarchy_and_health_is_under_more(page, live_url):
    """Phone bottom tabs match the desktop core order (Home, Plan, Credit, Ask, More). Health and Portfolio
    are reached through More, not as bottom tabs."""
    page.set_viewport_size({'width': 390, 'height': 844})
    signup(page, live_url)
    primary = page.get_by_role('navigation', name='Primary')
    expect(primary.get_by_role('link')).to_have_text(['Home', 'Plan', 'Credit', 'Ask', 'More'])

    primary.get_by_role('link', name='Credit').click()
    expect(page.get_by_role('heading', name='Credit', exact=True)).to_be_visible()
    expect(primary.get_by_role('link', name='Credit')).to_have_attribute('aria-current', 'page')

    page.goto(live_url + '/app/#/more')
    expect(page.get_by_role('link', name='Health').first).to_be_visible()
    page.get_by_role('link', name='Health').first.click()
    expect(page.get_by_role('heading', name='Financial health', exact=True)).to_be_visible()
    expect(primary.get_by_role('link', name='More')).to_have_attribute('aria-current', 'page')
    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
