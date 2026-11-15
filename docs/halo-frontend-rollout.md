# Halo frontend rollout

Status: **screen-by-screen redesign done for every route; verification partly complete.** Halo is the approved direction (`docs/landing-halo-approved.md`). Nothing is committed, pushed or deployed. All data used in checks is fictional.

## Route-by-route checklist

| Route | What changed | Checked |
|---|---|---|
| `#/` Landing | Lime actions; one-shot video that settles; motion button removed; phone hero shows the video as its own band; sample scenario shared with auth and demo | Tests; phone and desktop screenshots, both themes |
| `#/demo` | Rewritten on the shared fictional January scenario (`views/landing/storyScenario.ts`) | Tests |
| `#/login`, `#/signup` | Fictional-data pilot notice repeated on signup; side ledger uses the shared scenario; header "Create account" is secondary | Tests |
| `#/dashboard` | New opening: period, safe-to-invest amount, step chain (income − spending, after debts and reserve, emergency gap), one next step; declared surplus kept apart from money left after debts and reserves; health as a brief; "steps" hidden while the amount is unknown | Tests; 390 px populated screenshot |
| `#/planning` | Four task tabs with counts, short summary, first-item form when empty, readable month selector instead of report IDs, revision numbers moved into "Technical details"; all tabs stay mounted so unsaved drafts survive tab switches | Tests (draft survival, create/edit/conflict, undo) |
| `#/credit` | Split into "Credit score" and "Card comparison" tabs; `CardProduct` component with text-led art; dev-only fixture preview (`?cardFixture=1`, localhost only, labelled) | Tests; fixture seen at 1440 and 390 px |
| `#/portfolio` | Holdings now lead with total, priced-so-far and as-of; allocation by asset class (SVG, no inline style); holdings in disclosures; engine detail (revision, HHI, versions) under "Valuation details and sources" | Tests; 390 px screenshots (light, dark) |
| `#/reports` | Product-language tabs (Financial health, Investment plan, Ways to improve, Growth outlook); "About this report" rows renamed ("Based on", "Calculation rules") | Tests; 390 px screenshots |
| `#/chat` | "Past conversations could not be loaded" state; reply as a quiet card, own message as a lilac pill; compact composer on phones with safe-area padding | Screenshot 390 px (empty, light). Populated, loading and retry states are covered by the existing tests only. |
| `#/settings` | Grouped: Appearance, Sign-in and security, Privacy and notices, Help and your data; delete account set apart at the end; jump links | Screenshot 390 px |
| `#/more`, navigation | Features derived from real capability endpoints (statements, household, protection); unavailable ones listed under "Not available yet"; desktop and phone labels agree | Tests |
| `#/health`, `#/reminders`, `#/profile`, `#/monthly`, `#/statements`, `#/stocks`, `#/household`, `#/protection` | Palette, typography, primary action and focus only; layouts unchanged in this pass | 320 px overflow test, both themes |

## Palette

`styles/tokens.css` carries the landing's silver/lilac palette with a lime primary action. Contrast, computed: ink on page 15.7:1 (dark 17.2:1); muted on page 5.3:1 (dark 7.0:1); accent on card 6.9:1 (dark 9.1:1); near-black text on lime 14.5:1. In light mode lime on the page is 1.1:1, so the primary has an olive edge (5.1:1). Headings use one sans family; `--font-serif` is kept as a token pointing at the sans stack.

## Card artwork: sources and usage status

| Item | Status |
|---|---|
| Official or licensed card artwork | None on file. Catalogue records have no image field or licence record. |
| Scraped or personal card photos, bank logos | Not used. |
| Fallback | Text-led card art with the real bank and product name; no internal wording on screen. |
| Fixture preview | Development only, localhost, labelled "not recommendations", fictional "Example Bank" names. |

Dependency: licensed or issuer-permitted images with a source URL and usage note per card, plus an image field in the catalogue. Card recommendations stay withheld while the card calculation is unvalidated; the frontend computes no benefit or ranking.

## Verification

Run from the `ui2` worktree with the parent `.venv`.

| Check | Result |
|---|---|
| `npm run build` (`tsc --noEmit` + Vite) | Passed after each batch. Existing large-bundle warning remains. |
| `node --test tests/frontend/nothing_to_invest.test.mjs` | 58 passed (after fixing a real gap: unknown-amount dashboards showed saved steps). |
| `tests/web` first full run in this pass | 168 passed, 16 failed. Causes: tests tied to old copy and to the old Plan layout; a real draft-loss bug on Plan tab switch (fixed); an inline style attribute in the allocation bar (replaced by SVG). |
| `tests/web` after updating tests and fixes | 184 passed in 11 min 11 s on the final build. |
| `tests/web` on the merged branch (research, tax, ops2 included) | 197 passed in 11 min 41 s. Then portfolio details and monthly drill-down were added; those test files plus accessibility re-ran green (35 and 24 passed). |
| Backend `tests --ignore=tests/web` on the merged branch | Passed (exit 0, no failures). |
| Chrome extension on the running build | Earlier in this work: landing, and a signed-in sweep of all 16 routes in both themes (desktop). Not repeated for this pass's new screens. |
| Phone widths | Chrome cannot shrink below about 500 px, so phone captures use Playwright at 390 px. 320 px comes from the overflow test only. |

Screenshots (390 px unless noted) in `docs/halo-screenshots/`: `credit_cardFixture1_1440_light.png` (1440), `credit_cardFixture1_390_light.png`, `chat_390_light.png`, `portfolio_390_dark.png`, `reports_390_light.png`, `settings_390_dark.png`.

### Not verified (honest gaps)

Updated after W7 (2026-11-15); see the W7 section below for what was covered.

- Keyboard checks cover Tab order and a visible focus ring only; dialogs and real screen-reader behaviour were not audited.
- Dark-mode screenshots exist for the W7 combinations listed below, not for every route; the rest rely on computed contrast and the overflow tests.
- Household, Protection, Stocks, Health, Reminders, Profile, Settings, More and Onboarding were not re-inspected visually in W7.
- On phones the Portfolio preferences form still sits above the result.

## Remaining dependencies

- Card artwork and licences (above).
- Tax screen: no tax route exists; needs backend sandbox and draft endpoints and wording.
- Statement import review table, monthly comparison and export status: need backend support.
- Notification centre: only Reminders and preferences exist.
- Privacy and service terms are not published; the signup notice says so and the frontend invents no legal terms.

## Process notes

No parallel workers were used; everything ran in one session on Sonnet 5.5. Server: `http://127.0.0.1:8800/app/` serves `frontend/dist`, rebuilt after each batch.

## Final status, 2026-11-15

Built: all Halo routes, credit evidence form, monthly budget and metric drill-down, portfolio per-holding details.

Deliberately not built: allocation-scenario screen (T0705, public recommendation gate closed) and the tax screens (T403/T405/T409, tax API closed by design). Both need an owner decision to open.

Still needs the owner: real bank layout and a redacted sample statement (T201/T205), partner/product approvals (T505/T506), adapter/OCR choice (T1404/T1405), usability and locale sessions (T1006), pilot sign-off (T215/T220), deployment target and budgets, privacy and service terms, tax scope sign-off, licensed research/card data, card artwork.

Codex lanes research, tax and ops2 stopped at a usage limit (resets Nov 16, 12:45 PM); their partial work is merged and tested, remaining items are listed in `specs/progress-{research,tax,ops2}.md`.

## W7 verification, 2026-11-15

Fictional data only. Method: a temporary Playwright script (deleted afterwards) populated each screen through the API or synthetic responses, switched theme and viewport (1440, 390, 320, tall viewports rather than full-page capture), saved PNGs, ran an overflow/clipping/split-amount detector on every capture and a Tab walk with the existing focus detector. Screenshots were then opened and read. Amounts up to Rs 9,99,99,99,999.99 and negatives were used.

### What was looked at (image read, not just loaded)

Populated, with real images read:
- Planning: obligations (3 records incl. long label and Rs 9,99,99,99,999.99), budgets (2, one expanded with an overspent comparison incl. a huge actual), goals, debts: lists and one record open, 1440/390/320, light and dark (all captured; images read for obligations 320 light, budgets 390 dark and 1440 light).
- Reports: Summary, Financial health, Investment plan, Ways to improve, Growth outlook with a real rules-only analysis, plus huge-income and huge-deficit variants; images read for Financial health 390 dark, Investment plan 320 light, Growth outlook 390 light and 320 light, Summary 390 light (huge income), no-analysis 390 dark.
- Chat: thread of five messages with long tokens, figures disclosure with huge and negative amounts, loading, failed send with Retry, "numbers changed" notice, answer with figures: images read for figures 320 light/390 dark, loading 390 light and 1440 light, failed 320 dark, stale 390 dark.
- Dashboard with source-conflict notices (320 dark), huge-income and huge-deficit dashboards (1440 light, 320 dark).
- Portfolio partial (390 light) and unavailable (320 dark).
- Statements import mapping with balance fields, mismatch banner, ambiguous-date notice and verified preview (320 light; the 390/1440 and dark captures passed the detector but were not each read).
- Monthly report with budget table and entries drill-down (huge amounts, negatives): 320 light and dark, 390 dark, 320 light after the repair.
- Credit evidence with a card (320 light) and card comparison without a profile (390 dark).
- Signup with the 18+ checkbox, empty and with the validation message (320 dark).

Captured and passed the automatic detector (no page-level horizontal scroll, no clipped text, no amount broken across lines) but images not individually read: the remaining width/theme combinations of the screens above.

Keyboard: Tab walk (about 30 stops each) on every screen above, populated, with no stop missing a focus ring.

Unavailable states read: Reports with no profile / no saved analysis, Chat with the conversation list failing and no analysis, Portfolio unavailable and 503 (captured, 503 not read), Statements and Monthly with the feature off (captured only), Planning 503 (existing test).

### Found and fixed

| Issue | Fix | Pinned by |
|---|---|---|
| Crossing the 960 px breakpoint (tablet rotation, window resize) remounted the screen and dropped unsaved drafts and an in-flight chat reply | `Shell.tsx` keeps `<main>` in the same tree position at every width | `test_resizing_across_the_desktop_breakpoint_keeps_an_unsaved_draft` |
| Large amounts broke mid-number in the dashboard headline and steps (320 and 1440) | `fitClass` in `format.ts` plus `.fit-*` rules shrink long figures; applied to dashboard figures and `StatBlock` | `test_dashboard_headline_and_steps_keep_big_amounts_on_one_line` |
| Chat "Figures used" split amounts across lines at 320 | Value on its own line, no wrapping | `test_chat_figures_with_very_large_amounts...` |
| Report tabs clipped (third tab half cut) on phones | Tabs wrap below 960 px | `test_report_tabs_are_all_reachable...` |
| Monthly budget and entries tables hid Actual / Amount off screen on phones; mapped-import preview likewise | `Table stack` mode: rows become label-and-value cards below 600 px | `test_monthly_budget_and_entries_show_every_column_on_a_phone` |
| Import preview ledger forced 11 px page scroll at 320 | Wordy ledger values may wrap (`ui-ledger-wrap`) | `test_import_preview_has_no_sideways_scroll_at_320` |
| Raw category keys ("dining_out") in the budget table, record summary and comparison | Shared `categoryLabel` ("Dining Out") | same Monthly test; planning test text updated |
| Internal code "D05" in report text | `tidy` rewrites it to plain words | `test_report_text_does_not_show_internal_decision_codes` |
| Portfolio holding detail showed `closed: false` / `currency:` field wording | "still held" / "position closed" | `test_portfolio_holding_detail_uses_plain_words` |
| Score scale "90" and "100" labels collided at 320 | "100" label hidden below 360 px (aria-label still carries the bands) | `test_score_scale_drops_the_crowded_100_label...` |

Keyboard coverage extended in `test_ui_keyboard_smoke.py`: Monthly and Statements routes, Reports tab arrow keys, populated Chat with a failed send, Signup including the 18+ checkbox.

### Found and not fixed

- Native selects truncate long selected labels at 320 (date format, amount mode on the import form).
- Stacked-table labels are slightly ragged on the left edge on phones.
- The overspent comparison in Plan is plain text lines with no visual emphasis; "Remove category" sits top-right of its row, not aligned with the inputs.
- The "Your numbers changed." banner repeats the phrase ("Your numbers changed. Your numbers changed while you were working"); the shared text is pinned by tests, so not touched.
- "Priced so far: unknown" is lower-case beside "Unknown"; "1 units" is not pluralised.
- On the dashboard at 320 the three step blocks lay out inconsistently (value beside label versus below it) depending on length.
- Plan record rows at 320 push the chevron to its own line.

### Not inspected

Images of every width/theme pair; Household, Protection, Stocks, Health, Reminders, Profile, Settings, More, Onboarding; real screen readers; dialogs; Credit cards with a funded profile; any real device.

Screenshots saved: 16 new files in `docs/halo-screenshots/` (names `<screen>_<state>_<width>_<theme>.png`). Some were captured before later repairs and show the earlier state of unrelated details (for example `planning_obligations_open_320_light`).
