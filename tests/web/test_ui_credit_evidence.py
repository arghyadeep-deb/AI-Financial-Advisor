"""T501/T507: optional evidence behind a manual credit score entry. User-reported, unknown stays unknown, nothing is merged or scored."""
from playwright.sync_api import expect
from tests.web.test_ui import live_url, signup, tracker  # noqa: F401


def test_score_with_range_reference_discrepancy_and_a_card(page, live_url, tracker):
    signup(page, live_url)
    page.evaluate("location.hash = '#/credit'")
    expect(page.get_by_role("heading", name="Your credit score")).to_be_visible()
    page.get_by_text("More about this score (optional)").click()
    page.get_by_label("Lowest possible score").fill("0")
    page.get_by_label("Highest possible score").fill("100")
    page.get_by_label("Your own reference").fill("synthetic_report_1")
    page.get_by_label("Something looks wrong").fill("Synthetic: a closed account still shows")
    page.get_by_role("button", name="Add a card").click()
    page.get_by_label("Card name").fill("Synthetic card")
    page.get_by_label("Balance owed").fill("5000")
    page.get_by_label("Credit limit").fill("20000")
    page.get_by_label("Credit score (0 to 100)").fill("72")
    page.get_by_label("Where it came from").fill("synthetic bureau")
    page.get_by_role("button", name="Save entry").click()
    expect(page.get_by_text("Credit entry saved.").first).to_be_visible()
    expect(page.get_by_text("Score range you gave: 0 to 100.")).to_be_visible()
    expect(page.get_by_text("Your reference: synthetic_report_1")).to_be_visible()
    expect(page.get_by_text("You noted a problem.")).to_be_visible()
    card = page.get_by_role("list", name="Cards you reported")
    expect(card).to_contain_text("Synthetic card")
    expect(card).to_contain_text("Using 25.0% of limit")
    expect(card).to_contain_text("You reported this")
    assert not tracker["errors"], tracker["errors"]


def test_blank_card_amounts_stay_unknown_and_a_nameless_card_is_refused(page, live_url):
    signup(page, live_url)
    page.evaluate("location.hash = '#/credit'")
    page.get_by_text("More about this score (optional)").click()
    page.get_by_role("button", name="Add a card").click()
    page.get_by_label("Balance owed").fill("100")
    page.get_by_label("Credit score (300 to 900)").fill("700")
    page.get_by_role("button", name="Save entry").click()
    expect(page.get_by_text("Give each card a name, or remove the row.")).to_be_visible()
    page.get_by_label("Card name").fill("Synthetic card")
    page.get_by_role("button", name="Save entry").click()
    card = page.get_by_role("list", name="Cards you reported")
    expect(card).to_contain_text("Limit unknown")
    expect(card).to_contain_text("Use of limit unknown")
