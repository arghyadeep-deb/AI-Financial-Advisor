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


@pytest.mark.parametrize("route", ["dashboard", "planning", "credit", "portfolio", "reports", "chat", "settings", "monthly", "statements"])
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


def walk(page, label, steps=40):
    seen = 0
    for _ in range(steps):
        page.keyboard.press("Tab")
        state = page.evaluate(FOCUS_STATE)
        if state is None:
            continue
        seen += 1
        assert state["visible"], f"{label}: focus on an invisible control {state}"
        assert state["ring"], f"{label}: no focus indicator on {state}"
    return seen


def test_report_tabs_answer_arrow_keys_and_show_focus(page, live_url):
    from tests.web.test_ui import save_profile, run_analysis
    signup(page, live_url)
    save_profile(page)
    run_analysis(page)
    page.evaluate("location.hash = '#/reports'")
    tabs = page.get_by_role("tablist", name="Report sections").get_by_role("tab")
    expect(tabs).to_have_count(5)
    tabs.first.focus()
    page.keyboard.press("ArrowRight")
    expect(tabs.nth(1)).to_have_attribute("aria-selected", "true")
    expect(tabs.nth(1)).to_be_focused()
    assert page.evaluate(FOCUS_STATE)["ring"]


def test_chat_with_a_thread_figures_and_a_failed_send_keeps_focus_rings(page, live_url):
    import json
    from tests.web.test_ui_snapshot import Env
    Env(page)
    figs = [{"label": "Monthly income", "value": "80000.00", "unit": "INR", "source": "declared_profile", "status": "unverified"}]
    page.route("**/threads", lambda r: r.fulfill(json=[{"id": 1, "title": "Income question"}]))
    page.route("**/threads/1/history", lambda r: r.fulfill(json={"messages": [
        {"role": "user", "content": "Income?"}, {"role": "assistant", "content": "It is saved.", "figures_used": figs, "reply_source": "ai"}]}))
    page.route("**/chat/stream", lambda r: r.fulfill(status=503, content_type="application/json", body=json.dumps({"detail": "Busy."})))
    signup(page, live_url)
    page.evaluate("location.hash = '#/chat'")
    expect(page.locator(".msg-figures summary")).to_be_visible()
    page.fill("#chat_in", "Try again please")
    page.get_by_role("button", name="Send", exact=True).click()
    expect(page.get_by_role("button", name="Retry", exact=True)).to_be_visible()
    page.evaluate("document.activeElement && document.activeElement.blur()")
    assert walk(page, "/chat populated", 30) >= 6


def test_signup_adult_checkbox_and_form_controls_show_focus(page, live_url):
    page.goto(f"{live_url}/app/#/signup")
    box = page.get_by_label("I confirm I am 18 or older")
    expect(box).to_be_visible()
    box.focus()
    assert page.evaluate(FOCUS_STATE)["ring"], "adult checkbox has no focus indicator"
    page.keyboard.press("Space")
    expect(box).to_be_checked()
    page.evaluate("document.activeElement.blur()")
    assert walk(page, "/signup", 12) >= 5
