# Landing design handoff

## Scope and result

Implemented the seven tasks in `docs/codex-design-brief.md`. No commit, push or deployment. Backend, shared UI, theme, shell and other views were not edited. Existing unrelated worktree changes were left alone.

The cream/rust light theme and deliberate dark theme still use the application's existing tokens and local fonts. No dependencies, external scripts or fonts were added. The desk photograph is no longer used; live, rendered product evidence replaces it, so no replacement image or image credit is needed. The original image file remains untouched.

### Files changed

- `frontend/app/src/views/Landing.tsx`: shorter outcome headline, shared ledger hero, sample calculation, one trust/limits block, one closing action and footer.
- `frontend/app/src/views/landing.css`: tighter phone hero, category/source layout, compact pinned screens, static paired layout for phones, short desktop viewports and reduced motion; removed obsolete photo, bar, tab and reel styles.
- `frontend/app/src/views/landing/LandingStory.tsx`: explicitly sample-labelled statement/report steps; retains four steps and their paired screens in DOM order.
- `frontend/app/src/views/landing/StoryScreens.tsx`: seven entries, reconciliation, report deductions, reserve plan and source labels; source evidence is always readable rather than hidden in a disclosure.
- `frontend/app/src/views/landing/storyScenario.ts`: one integer-paise fixture, derived totals, shared source references, formatting through `formatPaise` from `format.ts`.
- Four acceptance test files: **only expected landing strings** were changed under the brief's explicit exception; details below. No test logic or other-view expectations changed.
- `docs/codex-design-handoff.md`: this requested handoff.

## Fixture and reconciliation

All screens consume `LANDING_SCENARIO`. This is fictional/synthetic evidence, not verified financial data. The spending category split and transfer are fictional illustrative entries, not claimed savings or returns.

| Figure | Rupees | Source |
| --- | ---: | --- |
| Opening balance | 20,000 | Statement opening |
| Salary | 80,000 | SAL-1, row 3 |
| Rent | 15,000 | EXP-1, row 4 |
| Groceries | 9,000 | EXP-2, row 5 |
| Utilities | 5,000 | EXP-3, row 6 |
| Transport | 6,000 | EXP-4, row 7 |
| Total expenses | 35,000 | EXP-1–4, rows 4–7 |
| Debt payment | 5,000 | DEBT-1, row 8; separate from expenses |
| Own-account transfer out | 10,000 | TRF-1, row 9; excluded from income/expenses |
| Closing balance | 50,000 | 20,000 + 80,000 − 35,000 − 5,000 − 10,000 |
| Before reserves | 40,000 | 80,000 − 35,000 − 5,000 |
| Declared savings | 1,20,000 | P-1, profile estimate; not verified |
| Declared debt balance | 1,00,000 | P-2, profile estimate; not verified |
| Reserve target | 2,10,000 | 6 × expenses |
| Reserve gap | 90,000 | Target − declared savings |
| Reserve top-up | 7,500 | Gap ÷ 12 |
| Buffer | 3,250 | 10% of 40,000 − 7,500 |
| Safe to invest, estimate | 29,250 | 40,000 − 7,500 − 3,250 |

The last figures agree with `tests/finance/test_chat_fallback_question.py` and the existing `cashflow.v1` engine. Budget limit, goal date and funding account remain “Not supplied”; no invented investment performance or savings outcome is shown.

## Copy changed: old → new

### Hero, page sections and actions

| Old | New |
| --- | --- |
| “Free controlled pilot · synthetic preview” | “Your month · synthetic preview” |
| “See where your month goes, and what you can plan.” | “Know what your month leaves you.” |
| “A fictional month, checked by fixed rules. The AI explains the result; it never changes the numbers.” | “See income, spending and debt together. Follow a fictional month from source entries to a plan.” |
| “Open the sample month” | Unchanged; also used for the closing action. |
| “Create a pilot account” (hero and close) | Removed; shared shell account action is untouched. |
| “Statement upload is not live yet. The sample shows the monthly position from declared figures.” | Moved/consolidated: “Statement upload is not live yet. Every upload and report shown here is a sample preview.” |
| “January 2026 · one fictional account” (hero) / “Synthetic preview” | “January 2026 · fictional account” / “Synthetic preview · not verified” |
| Two bars labelled “Income”, “Spending”; “Monthly shortfall”; deficit explanation | Seven source-labelled entries, “Spending · 4 categories”, “Left before reserves”, and “Income − expenses − debt”. |
| “Routine”; “One desk, one month, one place to check it.”; “Upload when you are ready, check each entry, then read the month. Nothing is decided for you.”; “Sample image generated with Google Gemini” | Photo bridge removed and replaced by rendered product evidence. No live-upload wording remains there. |
| “Where a total comes from”; “The shortfall is a subtraction you can check.” | “The sample calculation”; “From monthly spending to a reserve.” |
| “Each figure names its source rows. Nothing is rounded to make the month look balanced.” | “The sample report leaves ₹40,000 before reserves. A top-up and buffer bring the estimated amount safe to invest to ₹29,250.” |
| Trace caption “January 2026 · one fictional account”; column “Source” | “January 2026 · sample report sources”; “Source / rule”. |
| Trace rows “Income”, “Spending”, “Monthly shortfall” | “Declared savings”, “Reserve target”, “Reserve gap”, “Before reserves”, “Reserve top-up”, “Buffer”, “Safe to invest · estimate”; amounts/sources above. |
| “Limits”; “What this does not do.” | “Trust and limits”; “A preview you can check.” |
| Pilot mechanism explanation repeated above/below preview | One block: “The free controlled pilot uses fixed rules for calculations. The AI explains the result; it never changes the numbers. Declared figures are estimates, not verified.” |
| “No trades or transfers of money.”; “No live bank connections in the pilot.” | Combined: “No trades, money transfers or live bank connections.” |
| “No tax filing or certified tax advice.”; footer “Educational estimates from the information you enter. Not licensed investment, tax or credit advice.” | Combined: “Educational estimates, not licensed investment, tax or credit advice. No tax filing.” |
| “No investment recommendation when eligible capacity is zero.” | Unchanged. |
| “Start the plan with the monthly gap.” | “Check the sample month for yourself.” |
| “Choose a spending limit and a goal date when you have them. The reserve example uses declared savings, so it stays an estimate.” | “Start with the entries. Follow the figures through the sample report and reserve plan.” |
| “Read the sample month” | “Open the sample month” |
| Footer educational disclaimer | Moved into the trust/limits block; footer note now “Advisor · Free controlled pilot”. Wordmark unchanged. |

### Four story steps

1. **“Upload the statement” → “Preview a sample statement”.** Body: “Start from a supported statement. Every row keeps its source reference, so you can see where each figure came from.” → “Follow seven fictional entries through January. Each entry keeps its source row in this sample upload preview.”
2. **“Check each entry” and its body unchanged.** Source evidence now shows all seven sample entries and the transfer distinction.
3. **“Read the monthly report” → “Read the sample report”.** Body: “Income, spending and the signed surplus come from the confirmed entries. In this sample, spending is ₹10,000 above income.” → “Separate spending from debt and transfers. Follow the amount left before reserves through to the estimate after the top-up and buffer.”
4. **“Plan from the gap” → “Plan from the reserve gap”.** Body: “The reserve example uses declared savings. Affordable funding appears only when the month can support it.” → “See how declared savings shape the reserve top-up. This sample plan leaves the budget limit, goal date and funding account open.”

### Product screens

- Titles: “Statements” → “Sample statement preview”; “Checked transactions” → “Checked sample entries”; “Monthly report” → “Sample monthly report”; “Plan” → “Sample plan”.
- Every screen's “Fictional example · Synthetic preview” → “Fictional example · Synthetic preview · not verified”. Existing fictional/synthetic labels, synthetic account/format names and household-coverage labels remain.
- Two synthetic salary/expenses entries → salary, rent, groceries, utilities, transport, debt payment and own-account transfer, with row references and classification labels. Debt says “separate from expenses”; transfer says “excluded from income and expenses”.
- “Before review · Awaiting review” → “Before review · Awaiting sample review”. “After review — fictional example” → shared explicit sample label. “2 confirmed sample entries · Balance check matched” → “7 confirmed sample entries · Balance check matched”.
- “Show source” disclosure and its two-entry equation → always-visible source rows, equation label “Opening + salary − purchases − debt − transfer = closing”, and the complete seven-entry balance equation.
- Report “Spending”, “Signed surplus”, “Monthly shortfall”, “New eligible investment contribution: ₹0” and deficit explanation → “Categorised spending”, “Debt payment”, “Before reserves”, “Reserve top-up”, “Buffer”, “Safe to invest · estimate”, with sources and the transfer exclusion. Account coverage text retained.
- “Draft example — nothing saved” → “Draft example · nothing saved”. “Emergency reserve · Profile estimate” retained. “Budget draft” and “Other · actual” removed; monthly limit, comparison and missing date/account labels retained.
- Old declared savings ₹30,000, target ₹3,30,000, gap ₹3,00,000 and affordable funding ₹0 → fixture values ₹1,20,000, ₹2,10,000, ₹90,000 and ₹29,250. Added “Monthly reserve top-up” ₹7,500 and “Declared debt balance” ₹1,00,000 with sources. Removed obsolete “Reserve coverage: 0.5 months (6/11 months) · example target: 6 months”. Added “After the reserve top-up and buffer · Before reserves − top-up − buffer. Estimate, not verified.”
- Opening balance remains ₹20,000; closing balance ₹10,000 → ₹50,000. Income ₹45,000 → ₹80,000; spending ₹55,000 → ₹35,000. Monetary grouping uses the app helper.

## Acceptance and commands

### Build

From `frontend/app`: `npx tsc --noEmit` followed, only on success, by `npm run build` (PowerShell equivalent of the brief's `&&`). **Passed**, including after the final CSS adjustment. Vite transformed 126 modules. Existing warning: `/app/theme-init.js` cannot be bundled without `type="module"`; build exited 0. No shell/theme file was changed to address that warning.

An initial accidental `npx tsc --noEmit` from the repository root waited without output and was cancelled; it was then run from the correct directory. No package/dependency file was edited.

### Browser acceptance tests

Requested command run verbatim from the repository root:

```powershell
pytest tests/web/test_landing_journey.py tests/web/test_ui_phone_landing.py tests/web/test_ui_widths.py tests/web/test_ui_issue20_devices.py tests/web/test_ui_accessibility.py -q
```

Default system Python: **43 setup errors**, all blocked by missing `langchain_groq`, before assertions ran. No dependency was installed.

Existing `../../.venv/Scripts/python.exe` has the backend/test dependencies. A normal rerun was cancelled while taking a long time; a rerun with plugin autoload disabled and only Playwright explicitly loaded produced **1 failed / 42 setup errors** because the `base_url` plugin was missing from that invocation. The one test that ran hit obsolete landing copy.

Final invocation explicitly loads both installed browser plugins:

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'
& ../../.venv/Scripts/python.exe -m pytest -p pytest_playwright.pytest_playwright -p pytest_base_url.plugin tests/web/test_landing_journey.py tests/web/test_ui_phone_landing.py tests/web/test_ui_widths.py tests/web/test_ui_issue20_devices.py tests/web/test_ui_accessibility.py -q --tb=short
Remove-Item Env:PYTEST_DISABLE_PLUGIN_AUTOLOAD
```

Full-suite result: **41 passed, 2 failed, 178 warnings in 206.32 seconds**. One failure was the first journey assertion expecting the pinned screen at the browser's default 720px desktop height: restored the original 641px desktop cutoff, and added compact spacing for 641–799px desktop heights. The other test had collected the old ₹0 expected string before its correction was saved.

Reran those two cases with the same interpreter/plugins and the final expected strings:

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'
& ../../.venv/Scripts/python.exe -m pytest -p pytest_playwright.pytest_playwright -p pytest_base_url.plugin tests/web/test_landing_journey.py::test_landing_fictional_month_journey tests/web/test_ui_issue20_devices.py::test_issue20_reduced_motion_final_numbers -q --tb=short
Remove-Item Env:PYTEST_DISABLE_PLUGIN_AUTOLOAD
```

**2 passed, 14 warnings in 18.91 seconds.** All 43 acceptance cases therefore pass across the full run and targeted correction rerun; there was no second all-43 run. Warnings concern existing Alembic configuration, a Pydantic field name and deprecated WebSocket imports. No backend or shared test fixture was edited. After the last short-desktop spacing adjustment, rebuilt and checked that viewport directly in Chrome.

Expected landing strings updated (line numbers refer to final files):

- `tests/web/test_landing_journey.py`: lines 7 (headline), 11 (sample statement heading), 16 (₹0 → ₹29,250), 39 (closing heading), 41 (report/closing headings), 65 (reserve-gap heading).
- `tests/web/test_ui_phone_landing.py`: line 16 (headline).
- `tests/web/test_ui_widths.py`: line 17 (headline).
- `tests/web/test_ui_issue20_devices.py`: lines 31, 73, 107 (headline), 74 (₹0 → ₹29,250).
- `tests/web/test_ui_accessibility.py`: untouched.

### Chrome and arithmetic checks

Used installed Chrome, headless, through inline Playwright scripts against the existing **served production build at `http://127.0.0.1:8800/app/#/`**. Did not launch, replace or reconfigure the existing backend process.

- Before: 1440×900 and 390×844, light/dark, normal/reduced motion: eight screenshots.
- After: same eight combinations, hero plus each of the four steps; waited 650–1200 ms after scrolling/transitions before captures.
- Inspected all hero and step screenshots via review contact sheets. Also captured and inspected the calculation, trust/limits and closing sections at both widths in both themes.
- Phone: whole hero product panel fits, bottom at approximately **822 px**, inside 844 px. Primary action is visible.
- Desktop: first iteration exposed a tall statement panel; tightened only pinned-panel spacing, rebuilt, and rechecked all four panels fit beneath the header.
- Additional 1280×720 desktop check in both themes: compact pinned statement panel fits the viewport; screenshot names `after-1280-720-{light|dark}-step1.png`.
- Four story steps and four paired inline screens; phones/reduced motion show inline screens in order. Desktop normal motion retains one pinned decorative mirror and visually hidden paired accessible copies.
- Asserted no `a`, `button`, `summary`, `input` or `[tabindex]` inside the decorative stage. Primary sample action focuses the first step heading. No page errors in the eight final combinations.
- Extra horizontal-overflow checks at 320, 768 and 1024: passed.
- Inline Python checked the seven fixture rows against `engines.cashflow.build_snapshot`: category sum, closing balance, reserve funding and contribution all passed; no test file was added.

### Design skill checks

Applied the repository's `design-taste-frontend` skill subject to the user's stricter scope/theme/sample-label instructions. Retained the existing system, split hero and four-step story instead of adding kit files, palettes or effects.

- `node .agents/skills/design-taste-frontend/scripts/gate.mjs`: **GATE: OFF (no build active)**. Did not arm a gate or create out-of-scope `.taste-skill` artifacts.
- Copy lint on rendered HTML initially saw only three words because of the app wrapper, so that result was not treated as meaningful validation.
- Extracted marketing text outside product screens to a temporary file, then ran `node .agents/skills/design-taste-frontend/scripts/copy-lint.mjs <temp>/advisor-landing-review/marketing.txt --kind software`: **284 words, 0 FAIL, 1 WARN** (`copy-rhythm`: sentence-length spread 3.1). Kept the plain brief-specific wording; no copy-lint waivers created. Required “not verified” and advice-limit language retained.
- An initial text-extraction script had a JavaScript newline escaping error; corrected the extraction and reran successfully.
- Skill-wide kit/layout/performance generators/checkers were not run because their artifacts and global shell requirements exceed this landing-only scope. Browser verification above is the brief's acceptance evidence.

## Screenshots and logs

Manual review artifacts are outside the repository to respect the file whitelist:

`C:/Users/ARGHYA~1/AppData/Local/Temp/advisor-landing-review/`

- `before-{1440|390}-{light|dark}-{no-preference|reduce}.png`
- `after-{1440|390}-{light|dark}-{no-preference|reduce}.png`
- `after-{1440|390}-{light|dark}-{no-preference|reduce}-step{1|2|3|4}.png`
- `after-{1440|390}-{light|dark}-{calculation|limits|close}.png`
- `review-before-*`, `review-after-*`, `review-steps-*`, `review-end-*`: inspection contact sheets.

Acceptance logs: `%TEMP%/advisor-landing-acceptance.txt` (environment/plugin investigation), `%TEMP%/advisor-landing-acceptance-final.txt` (full-suite run), `%TEMP%/advisor-landing-recheck.txt` (two corrected cases). Existing acceptance tests also write their normal generated screenshots under `design/v2/shots-issues`; those are command outputs, not manually edited source files. Production build outputs under `frontend/dist` are likewise generated by the required build command.

## Blocked / review notes

- The brief references `claude-frontend-brief.md` and `followup/review.md`; neither exists at those paths in this worktree. Followed the complete supplied `docs/codex-design-brief.md` and checked the named cash-flow fixture/engine directly.
- No backend, shared-shell or other-view change is required by this implementation.
- The exact default-interpreter test command remains blocked by its missing dependency; the existing virtual environment provides the successful acceptance evidence above. No unresolved acceptance assertion remains across the completed runs.
- No deployment, commit, push, added dependency, new stock photo or external font/script.
