"""Issue 20: device, keyboard and motion checks for the current application."""
# Updated: the landing headline was replaced by the brief's outcome-led headline (hero split, section 4).
from pathlib import Path

import pytest
from playwright.sync_api import expect
from tests.web.test_ui import live_url, signup  # noqa: F401

PAGES = {'dashboard': ('dashboard', 'Dashboard'), 'portfolio': ('portfolio', 'Portfolio planner'),
         'reports': ('reports', 'Reports'), 'transactions': ('statements', 'Statements')}
SHOTS = Path('design/v2/shots-issues')


def open_screen(page, live_url, route, heading):
    page.goto(f'{live_url}/app/#/{route}')
    expect(page.get_by_role('heading', name=heading, exact=True).first).to_be_visible()
    page.wait_for_timeout(800)


def test_issue20_device_screenshots_and_console(page, live_url):
    errors = []
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('response', lambda r: errors.append(f'HTTP {r.status} {r.url}') if r.status >= 400 else None)
    SHOTS.mkdir(parents=True, exist_ok=True)
    failures = []
    for width, height in [(1440, 900), (768, 1024), (390, 844)]:
        page.set_viewport_size({'width': width, 'height': height})
        for theme in ('light', 'dark'):
            page.emulate_media(color_scheme=theme)
            open_screen(page, live_url, '', 'Know what’s left after the essentials')
            page.screenshot(path=str(SHOTS / f'issue20-landing-{width}-{theme}.png'), full_page=True, animations='disabled')
            if page.evaluate('document.documentElement.scrollWidth > innerWidth + 1'):
                failures.append(f'landing {width} {theme}: horizontal overflow')
        if width == 1440:
            signup(page, live_url)
        for theme in ('light', 'dark'):
            page.emulate_media(color_scheme=theme)
            for name, (route, heading) in PAGES.items():
                open_screen(page, live_url, route, heading)
                page.screenshot(path=str(SHOTS / f'issue20-{name}-{width}-{theme}.png'), full_page=True, animations='disabled')
                if page.evaluate('document.documentElement.scrollWidth > innerWidth + 1'):
                    failures.append(f'{name} {width} {theme}: horizontal overflow')
    assert not failures, failures
    assert not errors, errors


@pytest.mark.parametrize('width', [1440, 768, 390])
def test_issue20_keyboard_focus_and_primary_navigation(page, live_url, width):
    page.set_viewport_size({'width': width, 'height': 900})
    signup(page, live_url)
    open_screen(page, live_url, 'dashboard', 'Dashboard')
    nav = page.get_by_role('navigation', name='Main' if width == 1440 else 'Primary')
    links = nav.locator('a:visible')
    targets = links.count()
    assert targets > 0
    reached = set()
    for _ in range(80):
        page.keyboard.press('Tab')
        focused = page.locator(':focus')
        if focused.count() and focused.evaluate('(e) => !!e.closest("nav[aria-label=Main], nav[aria-label=Primary]")'):
            href = focused.get_attribute('href')
            style = focused.evaluate('(e) => { const s = getComputedStyle(e); return {outline: s.outlineStyle, width: s.outlineWidth, shadow: s.boxShadow}; }')
            assert (style['outline'] != 'none' and style['width'] != '0px') or style['shadow'] != 'none', (href, style)
            reached.add(href)
        if len(reached) == targets:
            break
    assert len(reached) == targets, f'Keyboard reached {reached}, expected {targets} nav links'


def test_issue20_reduced_motion_final_numbers(page, live_url):
    page.emulate_media(reduced_motion='reduce')
    open_screen(page, live_url, '', 'Know what’s left after the essentials')
    expect(page.locator('.l3-lab-result')).to_contain_text('₹29,250')
    signup(page, live_url)
    for route, heading in PAGES.values():
        open_screen(page, live_url, route, heading)
        assert page.evaluate('document.getAnimations().filter(a => a.playState === "running").length') == 0, route


def test_issue20_keyboard_primary_actions(page, live_url):
    signup(page, live_url)
    for route, heading in PAGES.values():
        open_screen(page, live_url, route, heading)
        actions = page.locator('main a[href]:visible, main button:visible').all()
        expected = [a for a in actions if a.is_enabled()]
        assert expected, route
        # Test each visible action by tabbing from the document, without activating mutations.
        page.evaluate('document.activeElement.blur()')
        reached = set()
        for _ in range(150):
            page.keyboard.press('Tab')
            focused = page.locator(':focus')
            for index, action in enumerate(expected):
                if focused.count() and focused.evaluate('(e, target) => e === target', action.element_handle()):
                    reached.add(index)
            if len(reached) == len(expected):
                break
        assert len(reached) == len(expected), f'{route}: reached {len(reached)} of {len(expected)} visible actions'


@pytest.mark.parametrize('theme', ['light', 'dark'])
def test_issue20_heading_contrast(page, live_url, theme):
    page.emulate_media(color_scheme=theme)
    signup(page, live_url)
    failures = []
    for route, heading in [('', 'Know what’s left after the essentials'), *PAGES.values()]:
        open_screen(page, live_url, route, heading)
        result = page.get_by_role('heading', name=heading, exact=True).first.evaluate('''e => {
          const rgb = s => { const nums = (s.match(/[\\d.]+/g) || []).map(Number); return s.startsWith('color(') ? nums.slice(0,3).map(v => v*255).concat(nums.slice(3)) : nums; };
          const fg = rgb(getComputedStyle(e).color);
          let n = e, bg;
          while (n) { const c = rgb(getComputedStyle(n).backgroundColor); if (c.length >= 3 && (c[3] === undefined || c[3] === 1)) { bg = c; break; } n = n.parentElement; }
          if (!bg || fg.length < 3) return null;
          const lum = c => c.slice(0,3).map(v => v/255).map(v => v <= .04045 ? v/12.92 : ((v+.055)/1.055)**2.4).reduce((s,v,i) => s + v*[.2126,.7152,.0722][i], 0);
          const a = lum(fg), b = lum(bg); return (Math.max(a,b)+.05)/(Math.min(a,b)+.05);
        }''')
        if result is None or result < 3:
            failures.append((route or 'landing', result))
    assert not failures, failures

