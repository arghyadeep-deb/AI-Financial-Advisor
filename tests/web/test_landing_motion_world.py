import re
import pytest
from playwright.sync_api import expect
from tests.web.test_ui import live_url  # noqa: F401


@pytest.mark.parametrize('look', ['halo', 'drift', 'koi'])
def test_theme_switch_updates_features_and_hero_without_resetting_plan(page, live_url, look):
    page.emulate_media(color_scheme='light', reduced_motion='reduce')
    page.goto(f'{live_url}/app/?look={look}#/')
    landing = page.locator('.l5-landing')
    expect(landing).to_have_attribute('data-scheme', 'light')
    light_grade = page.locator('.l5-hero-video').evaluate('e => getComputedStyle(e).filter')
    # The feature chapter must use the active page surface, not a permanent dark override.
    assert page.evaluate("getComputedStyle(document.querySelector('.l4-features')).backgroundColor === getComputedStyle(document.querySelector('.l5-landing')).backgroundColor")
    page.get_by_role('slider').focus()
    page.get_by_role('slider').press('ArrowRight')
    page.get_by_role('button', name='Switch to dark mode').click()
    expect(landing).to_have_attribute('data-scheme', 'dark')
    assert page.locator('.l5-hero-video').evaluate('e => getComputedStyle(e).filter') != light_grade
    assert page.evaluate("getComputedStyle(document.querySelector('.l4-features')).backgroundColor === getComputedStyle(document.querySelector('.l5-landing')).backgroundColor")
    expect(page.locator('.l3-lab-result .sr-only')).to_have_text('₹29,769.22')
    page.get_by_role('button', name='Switch to light mode').click()
    expect(landing).to_have_attribute('data-scheme', 'light')
    assert page.locator('.l5-hero-video').evaluate('e => getComputedStyle(e).filter') == light_grade
    expect(page.locator('.l3-lab-result .sr-only')).to_have_text('₹29,769.22')


@pytest.mark.parametrize('look', ['halo', 'drift', 'koi'])
@pytest.mark.parametrize('theme', ['light', 'dark'])
def test_motion_concept_static_path_and_financial_journey(page, live_url, look, theme):
    page.emulate_media(color_scheme=theme, reduced_motion='reduce')
    page.set_viewport_size({'width': 320, 'height': 740})
    page.goto(f'{live_url}/app/?look={look}#/')
    # Retired preview URLs must show the approved Halo design as well.
    expect(page.locator('.l5-landing')).to_have_attribute('data-look', 'halo')
    expect(page.locator('.l5-hero')).to_have_class('l5-hero l5-hero-halo')
    expect(page.get_by_role('button', name=re.compile('motion', re.I))).to_have_count(0)
    assert page.locator('.l5-hero-video').get_attribute('src') is None
    assert page.locator('.l5-primary').evaluate('e => e.getBoundingClientRect().bottom <= innerHeight')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
    carousel = page.get_by_role('region', name='Fictional monthly summary figures')
    carousel.focus()
    carousel.press('ArrowRight')
    expect(page.locator('.l5-orbit-controls')).to_contain_text('Left in this example')
    expect(page.locator('.l5-budget-card.is-front')).to_contain_text('₹29,250')
    page.get_by_role('button', name='Inspect the source entries', exact=True).click()
    expect(page.get_by_role('heading', name='A month of money. One connected picture.')).to_be_focused()
    expect(page.get_by_role('table', name='Seven fictional statement entries').locator('tbody tr')).to_have_count(7)
    page.get_by_role('slider').focus()
    page.get_by_role('slider').press('ArrowRight')
    expect(page.locator('.l3-lab-result .sr-only')).to_have_text('₹29,769.22')


def test_motion_plays_once_settles_and_pointer_carousel(page, live_url):
    page.emulate_media(reduced_motion='no-preference')
    page.goto(f'{live_url}/app/?look=halo#/')
    # No global Play/Pause control. Only the hero coins loop (owner's ask, Dec 15); card videos do not.
    expect(page.get_by_role('button', name=re.compile('motion', re.I))).to_have_count(0)
    assert page.locator('.l5-hero-video').evaluate('v => v.loop')
    assert page.locator('video:not(.l5-hero-video)').evaluate_all('v => v.every(x => !x.loop)')
    # The hero coins keep moving past the old five-second settle point.
    page.wait_for_function("() => document.querySelector('.l5-hero-video').currentTime > 0.2", timeout=8000)
    page.wait_for_timeout(7000)
    assert not page.locator('.l5-hero-video').evaluate('v => v.paused')
    # A theme change does not stop them.
    page.get_by_role('button', name='Switch to dark mode').click()
    page.wait_for_timeout(1200)
    assert not page.locator('.l5-hero-video').evaluate('v => v.paused')
    carousel = page.get_by_role('region', name='Fictional monthly summary figures')
    carousel.scroll_into_view_if_needed()
    box = carousel.bounding_box()
    page.mouse.move(box['x'] + box['width']*.6, box['y'] + box['height']*.5)
    page.mouse.down()
    page.mouse.move(box['x'] + box['width']*.6 - 100, box['y'] + box['height']*.5, steps=8)
    page.mouse.up()
    expect(page.locator('.l5-orbit-controls')).to_contain_text('Left in this example')
    # Scrolling away and back leaves the coins moving.
    page.evaluate('window.scrollTo(0, 0)')
    page.wait_for_timeout(800)
    assert not page.locator('.l5-hero-video').evaluate('v => v.paused')
    page.emulate_media(reduced_motion='reduce')
    # The page re-renders on the media change and then pauses; wait for that instead of racing it.
    page.wait_for_function("() => document.querySelector('.l5-hero-video').paused", timeout=3000)
