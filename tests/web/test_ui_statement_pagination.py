import re
from urllib.parse import parse_qs, urlparse

import pytest
from playwright.sync_api import expect
from tests.web.test_ui import live_url, signup, synthetic  # noqa: F401


@pytest.mark.parametrize("conflict", [False, True])
def test_statement_complete_review_receipt(page, live_url, synthetic, conflict):
    signup(page, live_url)
    digest = "a" * 64
    rows = [{"id": f"row-{i}", "source_row": i, "posting_date": "2026-01-01",
             "description": f"Entry {i}", "amount_paise": 100, "category": "unknown",
             "candidate_entry_ids": [], "review_digest": digest} for i in range(1, 102)]
    job = {"id": "import-1", "state": "needs_review", "revision": 1,
           "difference_paise": 0, "allowed_actions": ["resume"],
           "start_date": "2026-01-01", "end_date": "2026-01-31"}
    offsets, receipts = [], []

    def imports(route):
        route.fulfill(json=[job])

    def page_rows(route):
        query = parse_qs(urlparse(route.request.url).query)
        offset = int(query.get("offset", [0])[0])
        limit = int(query.get("limit", [100])[0])
        offsets.append(offset)
        route.fulfill(json=rows[offset:offset + limit])

    def confirm(route):
        receipts.append(route.request.post_data_json)
        if conflict:
            route.fulfill(status=409, json={"detail": "conflict"})
        else:
            job["state"] = "completed"
            route.fulfill(json=job)

    page.route(re.compile(r".*/statement-imports$"), imports)
    page.route(re.compile(r".*/statement-imports/import-1/rows(?:\?.*)?$"), page_rows)
    page.route(re.compile(r".*/statement-imports/import-1/resume$"), confirm)
    page.goto(live_url + "/app/#/statements")
    expect(page.get_by_text("Entry 101", exact=True)).to_be_visible()
    expect(page.get_by_text("101", exact=True)).to_be_visible()
    page.get_by_role("button", name="Confirm import").click()
    if conflict:
        expect(page.get_by_text("The review changed and must be reloaded.")).to_be_visible()
        expect(page.get_by_text("Imported", exact=True)).to_have_count(0)
    else:
        expect(page.get_by_text("Imported", exact=True)).to_be_visible()
    assert offsets == [0, 100, 101]
    assert len(receipts) == 1
    assert receipts[0]["reviewed_row_ids"] == [r["id"] for r in rows]
    assert receipts[0]["review_digest"] == digest
    assert receipts[0]["decisions"] == []
