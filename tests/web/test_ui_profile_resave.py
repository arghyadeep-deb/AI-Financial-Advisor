from playwright.sync_api import expect
from tests.web.test_ui import live_url, signup, save_profile  # noqa: F401


def test_second_save_after_progress_warning_uses_latest_revision(page, live_url):
    """A save whose progress update failed keeps the user on the page. A second save from that page must
    send the revision the server just returned, not the revision loaded before the first save."""
    signup(page, live_url)
    save_profile(page)
    page.get_by_role('link', name='Profile').click()
    expect(page.get_by_role('form', name='Your profile')).to_be_visible()
    sent_revisions = []

    def fail_progress(route):
        if route.request.method == 'PUT':
            route.fulfill(status=500, json={'detail': 'Synthetic progress failure'})
        else:
            route.continue_()

    def record_profile(route):
        if route.request.method == 'POST':
            sent_revisions.append(route.request.post_data_json.get('expected_revision'))
        route.continue_()

    page.route('**/profile/onboarding', fail_progress)
    page.route('**/profile', record_profile)

    page.fill('#monthly_income', '110000')
    page.get_by_role('button', name='Save changes').click()
    expect(page.get_by_text('Profile saved.', exact=False)).to_be_visible()

    page.fill('#monthly_expenses', '42000')
    page.get_by_role('button', name='Save changes').click()
    expect(page.get_by_text('Changed elsewhere.')).to_have_count(0)
    expect(page.get_by_text('Profile saved.', exact=False)).to_be_visible()
    assert len(sent_revisions) == 2
    assert sent_revisions[1] > sent_revisions[0]
