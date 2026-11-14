from playwright.sync_api import expect
from tests.web.test_ui import live_url  # noqa: F401


def test_feature_links_open_the_matching_example(page, live_url):
    page.emulate_media(reduced_motion='reduce')
    page.goto(f'{live_url}/app/#/')
    expect(page.locator('.l4-feature')).to_have_count(4)
    page.get_by_role('button', name='Inspect the spending', exact=True).click()
    expect(page.get_by_role('tab').nth(1)).to_have_attribute('aria-selected', 'true')
    expect(page.locator('.l3-spend-total')).to_contain_text('₹35,000')
    page.get_by_role('button', name='Follow the calculation', exact=True).click()
    expect(page.get_by_role('tab').nth(2)).to_have_attribute('aria-selected', 'true')
    expect(page.locator('.l3-demo-result')).to_contain_text('₹29,250')
    page.get_by_role('button', name='Explore the sample month', exact=True).click()
    expect(page.get_by_role('tab').nth(0)).to_have_attribute('aria-selected', 'true')
    page.get_by_role('button', name='Try the savings calculator', exact=True).click()
    expect(page.locator('#l3-reserve-title')).to_be_focused()


def test_landing_calculation_can_replay_and_respects_motion_preference(page, live_url):
    page.emulate_media(reduced_motion='no-preference')
    page.goto(f'{live_url}/app/#/')
    visual_label = page.locator('.l3-plate-result dt [aria-hidden=true]')
    expect(visual_label).to_have_text('Left in this example', timeout=6000)
    page.get_by_role('button', name='Replay sample calculation').click()
    expect(visual_label).to_have_text('Monthly income')
    # Screen readers receive the exact final result throughout the illustration.
    expect(page.locator('.l3-plate-result dd .sr-only')).to_have_text('₹29,250')
    expect(visual_label).to_have_text('After everyday spending', timeout=2500)
    page.emulate_media(reduced_motion='reduce')
    expect(visual_label).to_have_text('Left in this example')
    expect(page.get_by_role('button', name='Replay sample calculation')).to_be_disabled()
    page.get_by_role('slider').focus()
    page.get_by_role('slider').press('ArrowRight')
    expect(page.locator('.l3-lab-result .sr-only')).to_have_text('₹29,769.22')
    # Every moving digit settles at the exact formatted paise, with no rounding by animation.
    digits = page.locator('.l3-lab-result .l3-digit-strip')
    expect(digits).to_have_count(7)
    page.wait_for_function('''() => {
      const expected = '2976922';
      return [...document.querySelectorAll('.l3-lab-result .l3-digit-strip')].every((strip, i) =>
        Math.abs(strip.children[Number(expected[i])].getBoundingClientRect().top -
          strip.parentElement.getBoundingClientRect().top) < 1);
    }''')


def test_landing_fictional_month_journey(page, live_url):
    page.emulate_media(reduced_motion='reduce')
    page.goto(f'{live_url}/app/#/')
    expect(page.get_by_role('heading', name='Know what’s left after the essentials')).to_be_visible()
    page.get_by_role('button', name='Open the sample month', exact=True).click()
    expect(page.get_by_role('heading', name='A month of money. One connected picture.')).to_be_focused()
    expect(page.get_by_role('table', name='Seven fictional statement entries').locator('tbody tr')).to_have_count(7)
    expect(page.get_by_role('tabpanel')).to_contain_text('Own-account transfer · excluded')
    page.get_by_role('tab', name='Spending See where the money goes').click()
    expect(page.get_by_role('tabpanel')).to_contain_text('₹35,000')
    expect(page.locator('.l3-spend-row')).to_have_count(4)
    expect(page.get_by_role('tabpanel')).to_contain_text('own-account transfer is excluded')
    page.get_by_role('tab', name='Plan Understand what is left').click()
    expect(page.locator('.l3-demo-result')).to_contain_text('₹29,250')
    expect(page.get_by_role('tabpanel')).to_contain_text('₹40,000')
    page.get_by_role('slider').focus()
    page.get_by_role('slider').press('ArrowRight')
    expect(page.locator('.l3-lab-result')).to_contain_text('₹29,769.22')
    expect(page.locator('.l3-lab-ledger')).to_contain_text('₹6,923.08')
    expect(page.locator('.l3-lab-ledger')).to_contain_text('₹3,307.70')
    page.get_by_role('button', name='Reset example').click()
    expect(page.locator('.l3-lab-result')).to_contain_text('₹29,250')
    page.get_by_text('See the calculation', exact=True).click()
    expect(page.locator('.l3-lab-bottom details[open]')).to_contain_text('rounded up to the next paise')
    page.locator('.l5-hero-actions').get_by_role('link', name='Create pilot account', exact=True).click()
    expect(page.get_by_role('heading', name='Create your account')).to_be_visible()
    # Landing-only theme and header styles do not replace the authentication page.
    expect(page.locator('.ui-pubhead')).to_be_visible()


def test_landing_chrome_layouts(browser_type, live_url):
    browser = browser_type.launch(channel='chrome', headless=True)
    try:
        for width, height in [(1440,900),(1024,768),(768,1024),(390,844),(320,740)]:
            for theme in ('light','dark'):
                for motion in ('no-preference','reduce'):
                    context = browser.new_context(viewport={'width':width,'height':height}, color_scheme=theme, reduced_motion=motion)
                    page = context.new_page()
                    errors=[]
                    page.on('pageerror',lambda e:errors.append(str(e)))
                    page.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
                    page.goto(f'{live_url}/app/#/')
                    expect(page.get_by_role('heading', name='Know what’s left after the essentials')).to_be_visible()
                    for i in range(3):
                        page.get_by_role('tab').nth(i).click()
                        assert page.evaluate('document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1'), (width,theme,i)
                    page.get_by_role('slider').press('End')
                    expect(page.locator('.l3-lab-result')).to_contain_text('₹32,625')
                    assert page.locator('.l3-lab-result strong').evaluate('e => e.getBoundingClientRect().right <= document.documentElement.clientWidth + 1')
                    assert not errors, errors
                    context.close()
    finally:
        browser.close()


def test_landing_keyboard_and_reduced_motion(page, live_url):
    page.emulate_media(reduced_motion='reduce')
    page.goto(f'{live_url}/app/#/')
    page.get_by_role('button',name='Open the sample month',exact=True).focus()
    page.keyboard.press('Enter')
    expect(page.get_by_role('heading',name='A month of money. One connected picture.')).to_be_focused()
    page.keyboard.press('Tab')
    expect(page.get_by_role('tab').nth(0)).to_be_focused()
    page.keyboard.press('ArrowRight')
    expect(page.get_by_role('tab').nth(1)).to_be_focused()
    expect(page.get_by_role('tab').nth(1)).to_have_attribute('aria-selected','true')
    assert page.locator('.l3-hero-plate').evaluate('e => getComputedStyle(e).animationName') == 'none'
    assert page.locator('[aria-hidden="true"] button, [aria-hidden="true"] a, [aria-hidden="true"] summary').count() == 0


def test_sample_is_manual_and_data_notice_is_reachable(page, live_url):
    page.goto(f'{live_url}/app/#/')
    expect(page.locator('.l5-hero-content')).to_contain_text('Enter your figures manually')
    expect(page.locator('.l3-pilot-note')).to_contain_text('fictional figures only')
    expect(page.get_by_role('button', name='Play the walkthrough')).to_have_count(0)
    page.get_by_role('tab').nth(1).click()
    page.wait_for_timeout(1800)  # Exceeds the removed auto-advance interval.
    expect(page.get_by_role('tab').nth(1)).to_have_attribute('aria-selected', 'true')
    page.get_by_role('link', name='Read the pilot data notice').click()
    expect(page.get_by_role('heading', name='Pilot data notice', exact=True)).to_be_focused()
    expect(page.locator('.l3-data-notice')).to_contain_text('Approved privacy and service terms are not published yet')


def test_mobile_menu_closes_and_moves_focus(page, live_url):
    page.set_viewport_size({'width': 390, 'height': 844})
    page.goto(f'{live_url}/app/#/')
    page.get_by_role('button', name='Landing menu', exact=True).click()
    page.get_by_role('button', name='Landing menu', exact=True).press('Escape')
    expect(page.get_by_role('button', name='Landing menu', exact=True)).to_have_attribute('aria-expanded', 'false')
    expect(page.get_by_role('button', name='Landing menu', exact=True)).to_be_focused()
    page.get_by_role('button', name='Landing menu', exact=True).click()
    page.get_by_role('navigation', name='Mobile landing sections').get_by_role('button', name='Sample month', exact=True).click()
    expect(page.get_by_role('button', name='Landing menu', exact=True)).to_have_attribute('aria-expanded', 'false')
    expect(page.get_by_role('heading', name='A month of money. One connected picture.')).to_be_focused()
