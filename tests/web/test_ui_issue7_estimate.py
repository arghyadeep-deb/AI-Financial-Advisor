from playwright.sync_api import expect
from tests.web.test_ui import live_url  # noqa: F401


def test_signup_example_is_a_qualified_estimate(page, live_url):
    page.goto(live_url + '/app/#/signup')
    expect(page.get_by_text('Safe to invest', exact=False)).to_have_count(0)
    expect(page.get_by_text('Fictional January, the same example as the home page')).to_be_visible()
    expect(page.get_by_text('Left in this example')).to_be_visible()
    expect(page.get_by_text('This is an example, not verified investment capacity', exact=False)).to_be_visible()
