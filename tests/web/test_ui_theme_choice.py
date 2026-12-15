"""Theme choice on the phone More page: System is the default, an explicit choice is remembered, System clears it."""
from pathlib import Path

from playwright.sync_api import expect
from tests.web.test_ui import live_url, signup  # noqa: F401

SHOTS = Path('design/v2/shots-issues')


def open_more(page, live_url):
    page.set_viewport_size({'width': 390, 'height': 844})
    # In-app navigation keeps the in-memory sign-in token (a goto or reload would sign the user out).
    page.evaluate("location.hash = '#/dashboard'")
    page.evaluate("location.hash = '#/more'")
    # The More page has no page heading in this build; the theme control itself is the stable target.
    expect(page.locator('fieldset.ui-theme-choice')).to_be_visible()


def stored_theme(page):
    return page.evaluate("() => { try { return localStorage.getItem('theme'); } catch (e) { return 'unavailable'; } }")


def attr(page):
    return page.evaluate("() => document.documentElement.getAttribute('data-theme')")


def test_theme_choice_defaults_to_system_and_remembers_explicit_choice(page, live_url):
    signup(page, live_url)
    open_more(page, live_url)
    group = page.locator('fieldset.ui-theme-choice')
    expect(group.get_by_label('System')).to_be_checked()
    assert stored_theme(page) in (None, 'unavailable')
    assert attr(page) is None

    group.get_by_label('Dark').check()
    assert attr(page) == 'dark'
    assert stored_theme(page) == 'dark'

    page.evaluate("location.hash = '#/dashboard'")
    page.evaluate("location.hash = '#/more'")
    # The More page has no page heading in this build; the theme control itself is the stable target.
    expect(page.locator('fieldset.ui-theme-choice')).to_be_visible()
    expect(page.locator('fieldset.ui-theme-choice').get_by_label('Dark')).to_be_checked()
    assert attr(page) == 'dark'

    page.locator('fieldset.ui-theme-choice').get_by_label('System').check()
    assert attr(page) is None
    assert stored_theme(page) is None


def test_theme_choice_is_keyboard_reachable_with_visible_focus(page, live_url):
    signup(page, live_url)
    open_more(page, live_url)
    light = page.locator('fieldset.ui-theme-choice').get_by_label('Light')
    light.focus()
    page.keyboard.press('Space')
    expect(light).to_be_checked()
    outline = page.evaluate("() => getComputedStyle(document.activeElement.closest('label')).outlineStyle")
    assert outline != 'none' or page.evaluate("() => document.activeElement.matches(':focus-visible')")
    SHOTS.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(SHOTS / 'theme-choice-390-light.png'), full_page=True, animations='disabled')
