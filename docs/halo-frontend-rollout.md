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

- No populated-state screenshots of Chat (messages, sources), Reports tabs with data or Planning with records; those paths are covered by tests only.
- Keyboard order, dialogs and screen-reader behaviour were not re-audited beyond existing tests.
- Long currency values were checked only through the existing accessibility tests, not by visual review.
- Dark-mode screenshots exist for few routes; the rest rely on computed contrast and overflow tests.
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
