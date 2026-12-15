# Advisor V2 handoff report (overnight loop)

Scope: claude-frontend-brief.md, sections 1–16. Not ready for production; this is a pilot-scope frontend handoff for visual review.

## Verified
- Full browser suite: 147 passed (tests/web), final regression after all changes (includes width, phone, reduced-motion, settings order, plan persistence and theme tests).
- Backend suite: last full run 1229 passed, 10 skipped; no backend code changed in this session.
- Profile save/progress: missing progress endpoint shows a plain message; saved profile is not reported as failed; deficit and surplus scenarios agree across profile, analysis, chat, dashboard, Portfolio, Reports (Chrome + API).
- Statement review: row decisions send the required category (real bug fixed); conflict keeps decisions and asks for a reload.
- Landing: split hero, paired story on phones and reduced motion, traceable total table, compact photo band; dark and light checked.
- Dashboard (populated): monthly position card with source and as-of date.
- Auth: password show/hide with accessible button.

## Changed pages (summary)
- Landing: hero, story pairing, traceable total, photo band, dark bottom bands fixed.
- Profile: progress messages, risk-comfort copy.
- Dashboard: monthly position card.
- Auth: password toggle.
- Statements review: category on decisions; retry text per conflict.
- Docs: design direction, reference map, requirement checklist.

## Outstanding
- Section 5: privacy facts (owner). Recovery confirmation screen not built; email delivery not configured.
- Section 8: real bank layouts (owner). PDF and scanned imports unsupported.
- Section 11: card-value calculation not in the backend; card matches withheld.
- Section 16: width sweep done for landing, login and dashboard at 320/390/768/1024 (tests/web/test_ui_widths.py, 8 passed). Screenshots captured in design/v2/shots-issues/ (v2-*.jpg): Dashboard and Health populated in dark and light; Portfolio populated in light; Household and Reminders show their empty states only (no household or notice data exists for the synthetic account). Dark Portfolio (populated), Household and Reminders (empty) also captured; the dark theme for these was set via the data-theme attribute because the sidebar theme button did not respond in Chrome during this session.
- Populated Health, Portfolio, Household and Reminders states not yet inspected in Chrome.

## Checklist and evidence
docs/v2-requirement-checklist.md (requirement, owner, status, evidence, dependency).

## Models and routing
Claude (orchestrator) only. No Codex workers were started overnight. Requested model: Claude (this session). No Opus or Sonnet workers were launched.

## Notes
- Sidebar theme button: verified working by clicking it (dark to light, stored in localStorage). An earlier stale label came from forcing the theme attribute during screenshot capture, not from the product.

## Stop reason
The loop stopped because the remaining items need things this environment cannot provide: owner facts (sections 5 and 8), a backend card calculation (section 11), and a backend signal for household availability (section 14). Everything else in the brief that could be done here has been done and checked.

## Ready for visual review?
Yes for the landing hero and the populated dashboard. Not yet for the whole app.

## Follow-up status (base revision 0b361cb, uncommitted working tree)

Verified in this pass:
- Full pytest suite: 1458 passed, 10 skipped (run before the headline and story-layout edits).
- After those edits: landing journey, phone landing, widths, device contrast (22 passed); landing and accessibility browser suite (43 passed); household browser suite (6 passed); finance advice, credit publication, health restriction, and chat fallback tests (all passing).
- Desktop story in Chrome on the rebuilt bundle: pinned preview visible, paired screens visually hidden in the accessibility tree, stage inert.

Changed in this pass:
- Card publication withheld server-side (CARD_CALCULATION_VALIDATED is false; guard clears any returned cards).
- Health output has no fund, SIP or tax-saving instructions.
- Monthly position and ledger labels distinguish income minus expenses from the amount left after debt payments and top-up.
- Chat fallback answers "money left before reserves" from the deterministic ledger.
- Household capability endpoint: disabled, empty, data.
- Landing headline shortened to "See where your month goes, and what you can plan."

Not verified or not done:
- Chrome acceptance for signup, profile reload, surplus and deficit journeys, grade display, card publication, Light/Dark/System, and short-desktop and narrow mobile layouts on this exact build.
- Dashboard density and next-action changes (P3) not started.
- Landing scenario and mechanism-copy reduction (P3) not started.
- Chat fallback does not yet distinguish consent-off from provider failure.
- Household error and protection capability states not covered by tests.
- Model routing requested (Opus, Sonnet, Terra, Luna, Sol) was not applied; all work was done in one session.

## Second follow-up pass (same uncommitted tree)

- Chat privacy gap closed: the model is called only when the model_inference choice is granted. Never-chosen and denied both use the rules-only reply, which says AI explanations are off in privacy settings. Provider failure keeps its own message. Tests: tests/api/test_chat_consent_gate.py; existing chat tests now grant the choice first.
- Dashboard: when no investable amount exists, Next steps shows spending, debt and input actions only. Investment, tax, fund and asset wording is removed from those actions. Node suite: 58 pass. Browser: tests/web/test_ui_portfolio.py, test_ui_scenario_sample.py, test_ui.py (39 pass).
- Landing headline shortened (see the earlier entry).
- Still open: Chrome acceptance of this exact build for the signup, profile reload and fresh sign-in journeys; household error and protection capability states; the landing scenario and mechanism-copy reduction; dashboard density work beyond Next steps.

- Full-suite run after the consent gate: 4 failures, all fixed by granting the model_inference choice in those tests (tests/contracts/test_contracts.py, tests/portfolio/test_stage_i_advice_gate.py). tests/web/test_ui_widths.py::test_landing_and_login_have_no_sideways_scroll[chromium-768] failed once under full-suite load and passed on three isolated runs; treat as a timing flake until it recurs.

## Chrome acceptance pass (served build on 127.0.0.1:8800, clean database)

Journeys checked in Chrome on a fictional account (Mira Pilot, example.com):
- Signup and six-step onboarding; the step-6 validation message appears when horizon is missing.
- Profile save, full reload and fresh sign-in after a server restart: profile and analysis persisted.
- Surplus profile (income 80,000; expenses 35,000; debt 5,000): Dashboard safe-to-invest 29,250, Portfolio 29,250, Health 81 (A), ledger matches.
- Deficit profile (income 45,000; expenses 55,000): Dashboard -10,000 position, safe 0, Next steps limited to closing the gap; Health 58 (C); Portfolio "Nothing to invest".
- Credit: no named card matches; the withheld reason is shown. Health: no named funds, SIP or tax-saving instructions.
- Chat: never-chosen consent -> "AI explanations are off in your privacy settings" with the 40,000 before-reserves breakdown; after Allow -> provider failure -> "The AI is unavailable right now". The two notes differ.
- Household: "not available in this build", no creation action (flag off).
- Light and Dark dashboard screenshots inspected.

Defects found in this pass and fixed:
1. Health: named funds, SIP and tax-saving text came from the deterministic engine (engines/financial_health_engine.py), which earlier fixes missed. Engine text rewritten; guard now scrubs every action_steps list.
2. Chat note said "AI unavailable" even when AI was turned off. Consent now stores reply_source rules_consent_off; the frontend shows the matching note, also after reload.
3. Chat consent gate: model not called without the model_inference choice.
4. Dashboard showed old monthly figures beside a changed profile. Stale analyses now hide figures and offer a run action.
5. Profile money inputs showed 1,20000.00; now Indian grouping (1,20,000.00).

Not covered in this pass: narrow mobile and short-desktop layouts, Reports, Reminders, plan persistence, household error state in Chrome (covered by Playwright only), theme persistence across full reload in Chrome (theme value set, not reload-tested).

## Design completion pass (Claude, outside landing)

Scope kept to Dashboard, Plan, Chat, Reports, analysisShared (not used), their tests and docs. Landing files and landing-specific tests were not touched.

### Changes
- **Plan** (`frontend/app/src/views/Planning.tsx`): a `PlanOverview` above the editors. Shows active counts, the next dated bill, total declared debt and monthly minimums, goals set aside, and a line that the plan does not change the profile, safe-to-invest or any payment. Empty state says nothing is declared yet. Error and off states were already present and are unchanged.
- **Reports** (`frontend/app/src/views/Reports.tsx`): a "About this report" card above the tabs. It shows the report row (full analysis, run date, status, out-of-date marker), the input version (profile revision and saved date), the rules version, sources and assumptions (declared figures not verified; 6-month emergency target and 10% buffer as fixed rules), the missing inputs by name, and the export state ("not available for analysis reports yet"). This initial claim was corrected during Codex review: the backend retains runs and merges the latest section results; the UI has no browsable run history.
- **Chat** (`Chat.tsx`, `chat/stream.ts`, `legacy/api.js`):
  - Figures used by each reply are shown in a collapsed "Figures used" block with their source and as-of date. Works live and after reopening a thread.
  - A non-retryable failure now removes the pending bubble and puts the text back in the box, with a message saying so. Retryable failures keep the message with Retry, as before.
  - Stalled replies time out after 90 s (configurable only through a test global, `window.__CHAT_TIMEOUT_MS`). The message is kept and Retry reuses the same client message id.
- **Dashboard** (`Dashboard.tsx`): the stale-analysis card no longer repeats the "Run analysis again" button (it duplicated the notice button and broke role-based tests). Compact hierarchy was already in place from the earlier pass; no further layout churn.

### Checks run (parent `.venv`, `npm run build`)
- `npx tsc --noEmit` and `npm run build`: passed.
- `tests/web` full browser directory: **158 passed** (after fixing 3 failures caused by the duplicate button; re-run clean).
- `tests/web/test_ui_chat_states.py`, `test_ui_plan_overview.py`, `test_ui_reports_detail.py`, `test_ui_chat_timeout.py`: new, all passing.
- `tests/api/test_chat.py`, `tests/api/test_chat_consent_gate.py`: passing with the chat changes (previous run, backend unchanged in this pass).
- `tests/frontend/nothing_to_invest.test.mjs`: 58 pass.
- Not run in this pass: the full `tests` directory (finance, API, backend). Last full run before this pass: 1465 passed, 10 skipped; backend files were not changed here.

### Not verified in Chrome in this pass
- Plan overview, Reports detail and the Chat figures block were checked by Playwright only. Codex's browser checks are still needed for visual review.

### Unresolved external dependencies
- Analysis report history and export: needs a backend list endpoint and an authorised export path. Not built.
- Credit card matches and savings: need validated card rules and the reward calculation connected.
- Statements and monthly report: need real bank fixtures and the enabled statement path.
- Privacy facts and documents, recovery email delivery: owner inputs.
- Chat timeout length is a product decision (90 s chosen).

## Codex landing and follow-up review — 10 November 2026
This section supersedes earlier landing descriptions and the outstanding items it explicitly verifies. Earlier test counts describe earlier revisions, not a current full-suite guarantee.

Landing was rebuilt from scratch in the served ui2 checkout (Landing.tsx and landing.css). Existing reconciled fictional entries and financial calculations were preserved. It now uses a centred editorial headline, substantial monthly overview, interactive spending/debt/transfer source table, reserve calculation disclosure and clear pilot boundaries. No images, assets or code were copied from reference sites. Light/dark, responsive layouts, keyboard sample entry and reduced motion were checked. See docs/landing-redesign-2026-11-10.md.

Claude Code was used through its existing VS Code conversation after landing completion. Its Dashboard, Planning, Reports and Chat work was read and tested. Codex corrected:
- Chat source receipts now show INR, individual sources, as-of dates, status and unknown values. Observed entries are not described as profile declarations.
- Reports distinguish saved snapshot date/revision from the current profile. The backend retains analyses and combines latest results per section. The earlier claim that previous analyses are not retained was incorrect and is superseded. Dates/revisions by section are inspectable. Buffer wording includes the reserve top-up.
- Report metadata is expandable so it does not bury the results. A real phone overflow was reproduced and fixed; long metadata wraps.

Checks personally run:
- TypeScript and production build passed.
- Landing/phone/width browser modules: 14 passed. The layout test exercises 20 theme/motion/viewport combinations.
- Chat states, timeout, Plan overview, device/keyboard/contrast, chat API and consent checks: 37 passed. Two old report-copy expectations initially failed and were corrected to match the truthful contract.
- Final report metadata/width checks: 6 passed (fresh/stale x 320/390/1440).
- Node regression suite: 58 passed.
- Full repository suite was not rerun by Codex. Claude's earlier full-browser count is its report, not an independent Codex result.
- Default Playwright setup lacked isolated Chromium; retry succeeded with --browser-channel chrome. No production configuration changed.
- Taste gate: ERROR because its separate Chrome could not start. No waivers or checker edits; not a design-gate pass.

Chrome extension: fresh fictional account Leela Design Review (example.com), all six onboarding steps, surplus analysis with 29,250 estimate, budget create/navigation/fresh-sign-in persistence, Reports, rules-only chat with AI consent off, and source receipt live and after sign-in. Desktop light/dark and mobile Reports/Chat inspected. Expanded report width fell from 472px to 375px at a 390px viewport. Real mobile keyboard, real bank PDFs and actual provider success were not tested.

Screenshots: C:/Users/Arghyadeep/Documents/Codex/advisor-landing-redesign/. Final landing: landing-final-light.jpg and landing-final-dark.jpg. Follow-up: reports-phone-fixed-light.jpg, chat-phone-light.jpg, plan-after-signin-light.jpg. A full-page capture timed out; viewport evidence succeeded. Fictional account signed out; viewport restored; new landing left open.

Remaining dependencies: owner privacy facts/documents and real mail delivery; real bank fixtures and import enablement; validated card-value engine; authorised report exports and a browsable history UI. Existing tax/allocation/household restrictions remain. This is not a whole-product production certification.

No commit, push or deployment was performed. Original landing files are backed up outside the repository.

## Brief sweep, sections 1 to 16 (Claude, outside landing)

Worker models: requested none (no Terra/Luna/Sol workers were available in this session); all edits made directly by the session model (Haiku 5.5 as reported by the harness). No Astra.

### Changes
- Profile (sec 1, 6): a second save from the same page was refused as "Changed elsewhere" because the loaded revision was never refreshed after a successful save. The page now reloads profile, credit entry and goals after a save. Reproduced first with `tests/web/test_ui_profile_resave.py` (failed before, passes after).
- Profile: fixed mojibake in the saving label (`Saving…`). The progress banner no longer offers a retry button when the server does not support progress tracking (404); other failures say "Try again".
- Shell (sec 7): phone tabs now follow the desktop core order: Home, Plan, Credit, Ask, More. Health and Portfolio are under More. Test: `tests/web/test_ui_phone_tabs.py`.
- Credit (sec 11): score line says "self-reported, not checked with a bureau"; Card matches hint says estimates, not an offer, not a bureau check.

### Checked and found already in place
Auth busy guard, password visibility, autocomplete, honest reset message (5); early theme init (16); reminders dismissal wording (15); portfolio/health declared and what-if separation (12); chat states (13); household and protection capability states (14); plan overview (10); report detail (9).

### Not done
- Section 4 (landing): Codex-owned, untouched.
- Section 8 import review table, section 9 monthly comparisons, section 11 spend-based card calculation and keep-current outcome: blocked on backend (validated card rules, real statement fixtures). Cards stay withheld.
- Before/after screenshots in both themes and a Chrome pass of this sweep: not done.
