import pytest
from playwright.sync_api import expect
from tests.web.test_ui import live_url  # noqa: F401

@pytest.mark.parametrize('theme',['light','dark'])
def test_phone_landing_readable_preview(page,live_url,theme):
    page.emulate_media(color_scheme=theme)
    page.set_viewport_size({'width':390,'height':844})
    page.goto(f'{live_url}/app/#/')
    expect(page.get_by_role('heading',name='Know what’s left after the essentials')).to_be_visible()
    expect(page.locator('.l3-hero-plate')).to_contain_text('₹29,250')
    # The cinematic concept leads with its scene and action; the full calculation follows below.
    assert page.locator('.l5-primary').evaluate('el => el.getBoundingClientRect().bottom <= innerHeight'), 'The primary action should fit on the first phone screen'
    assert page.locator('.l3-pilot-note').evaluate('el => parseFloat(getComputedStyle(el).fontSize) >= 12')
    page.get_by_role('tab',name='Spending',exact=True).click()
    expect(page.locator('.l3-spend-row')).to_have_count(4)
    assert page.evaluate('document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1')


def test_reduced_motion_landing_keeps_all_data_and_controls(page,live_url):
    page.emulate_media(reduced_motion='reduce')
    page.goto(f'{live_url}/app/#/')
    expect(page.locator('.l3-hero-plate')).to_be_visible()
    page.get_by_role('tab',name='Plan Understand what is left').click()
    expect(page.locator('.l3-demo-result')).to_contain_text('₹29,250')
    assert page.locator('.l3-hero-plate').evaluate('e => getComputedStyle(e).animationName') == 'none'
