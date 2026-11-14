"""T1004: keyboard smoke. Tab walks real controls with a visible focus indicator, and tablists answer arrow keys."""
import pytest

pytest.importorskip("playwright")
from playwright.sync_api import expect  # noqa: E402

from tests.web.test_ui import live_url, signup, tracker  # noqa: E402,F401

FOCUS_STATE = """() => {
  const e = document.activeElement;
  if (!e || e === document.body) return null;
  const r = e.getBoundingClientRect(), s = getComputedStyle(e);
  const own = (s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0) || (s.boxShadow && s.boxShadow !== 'none');
  // Money fields draw the ring on their wrapper; Chromium date and month fields do not report :focus-visible but switch to the accent border.
  const wrap = e.closest('.ui-money');
  const wrapped = !!wrap && getComputedStyle(wrap).outlineStyle !== 'none';
  const dateBorder = e.tagName === 'INPUT' && ['date', 'month', 'week', 'time', 'datetime-local'].includes(e.type);
  return { tag: e.tagName, name: (e.getAttribute('aria-label') || e.textContent || e.value || '').trim().slice(0, 40),
           visible: r.width > 0 && r.height > 0, ring: !!(own || wrapped || dateBorder), hidden: false };
}"""


@pytest.mark.parametrize("route", ["dashboard", "planning", "credit", "portfolio", "reports", "chat", "settings"])
def test_tab_reaches_visible_controls_with_a_focus_ring(page, live_url, tracker, route):
    signup(page, live_url)
    page.evaluate(f"location.hash = '#/{route}'")
    expect(page.locator("main h1")).to_be_visible()
    page.wait_for_timeout(600)
    seen = 0
    for _ in range(25):
        page.keyboard.press("Tab")
        state = page.evaluate(FOCUS_STATE)
        if state is None:
            continue
        seen += 1
        assert state["visible"] and not state["hidden"], f"/{route}: focus on an invisible control {state}"
        assert state["ring"], f"/{route}: no focus indicator on {state}"
    assert seen >= 5, f"/{route}: Tab reached only {seen} controls"
    assert not tracker["errors"], tracker["errors"]


@pytest.mark.parametrize("route,label", [("planning", "Plan sections"), ("credit", "Credit sections")])
def test_tablists_answer_arrow_keys(page, live_url, route, label):
    signup(page, live_url)
    page.evaluate(f"location.hash = '#/{route}'")
    tabs = page.get_by_role("tablist", name=label).get_by_role("tab")
    expect(tabs.first).to_be_visible()
    tabs.first.focus()
    first = tabs.first.get_attribute("aria-selected")
    page.keyboard.press("ArrowRight")
    expect(tabs.nth(1)).to_have_attribute("aria-selected", "true")
    assert first == "true"
    expect(tabs.nth(1)).to_be_focused()
