# SOL-W17 independent final review

Reviewed 9 November 2026 in `ui2`, branch `frontend-v2`, HEAD `0b361cb` plus existing uncommitted changes. The owner's supplied twenty definitions are authoritative; this replaces the old report's missing-definition dispositions.

**Verdict: No — this is not ready for owner acceptance as the completed pilot implementation.** Three reproduced P1 defects remain. Owner review can use this report to direct repairs; passing suites do not close these findings. Real-bank layouts and signup privacy facts remain owner-blocked.

**Counts: 11 verified, 4 partial, 3 failed, 2 blocked, 0 not reproducible.** Issue 3 is blocked overall and also has defects within the synthetic implementation.

## Method and evidence limits

Read the previous report, `docs/scenario-contract.md`, `docs/profile-contract.md`, `docs/statements-reports-contract.md`, `docs/landing-design.md`, `docs/ledger-backend-contracts.md`, `tests/frontend/MONEY-report.md`, relevant feature/financial/decision specifications, implementation and test assertions. Used the frontend design review skill for interface evidence, within the owner's report-only restriction; no design gate artifacts were generated.

The orchestrator reports **126 browser tests passed; 1229 backend tests passed, 10 skipped**. These are supplied results, not a W17 full-suite rerun. Verified means inspected implementation plus meaningful named regression evidence supports the bounded requirement. Partial means substantial delivery with acceptance gaps. Failed means a current reproduction contradicts the requirement. Blocked means an owner prerequisite prevents completion. Independently executed checks are listed separately.

Focused Python checks used the requested venv, `PYTHONUTF8=1`, `PYTHONDONTWRITEBYTECODE=1`, isolated databases/storage, and disabled/mocked providers. Extra probes changed inputs/functions only inside the running test process; no persistent test was edited. Node probes transpiled current TSX with the existing mock-hook/UI harness: they prove branches/content, not layout or a normal API exploit. Selected browser checks served existing `frontend/dist`; W17 did not rebuild it.

Only `docs/final-review.md` was intentionally written as a repository artifact. No product, test, spec, dependency or build file was edited. No full suite, build, commit, push, stash, reset, repository deletion, deployment, real credentials or live provider was used. Tests used temporary fixture data, not existing user data.

## Issues 1–20

| Issue number | Status | Evidence: file path and test name | What is still missing |
| --- | --- | --- | --- |
| 1 | failed | `engines/advice.py:79`, `backend/services/chat_service.py:294`; W17's normal-HTTP phrase variant of `tests/api/test_backend_publication.py::test_new_chat_withholds_ineligible_instruction_before_any_event` fails: zero capacity accepts “Continue your monthly SIP.” with status `ok`. `tests/web/test_ui_scenario_sample.py::test_saved_narratives_withheld_without_positive_capacity` covers repaired Dashboard/Portfolio/Reports suppression. | W17-01: close the instruction-matcher gap across fresh, streamed, saved/history/replay and nested text. Testing “Start SIP immediately” does not establish every incompatible instruction is removed. |
| 2 | failed | Backend `tests/api/test_projection_gate_wave11.py::test_cached_legacy_simulation_uses_fresh_gate_with_positive_capacity` independently passes. `frontend/app/src/views/Reports.tsx:113`, `analysisShared.tsx:351` still render a cached chart/insight despite unavailable projection metadata; W17 source-runtime probe reproduces it. | W17-03: gate local/cached rendering independently of capacity. Show returned missing inputs/reason; fresh unavailable results currently leave an empty Projection card/generic insight. |
| 3 | blocked | `backend/services/statement_service.py`, `backend/finance/ledger.py`, `views/statements/Imports.tsx`; `tests/api/test_statements_reports_contract.py::test_upload_review_correction_report_export_end_to_end`, `test_stale_review_and_changed_idempotency_payload_cannot_overwrite_api`, `test_parse_failures_have_actionable_errors_and_never_publish`; browser `tests/web/test_ui.py::test_statement_upload_review_and_confirm`. | Real-bank layouts remain owner-BLOCKED, not done. Synthetic UI lacks classification correction and fetches only 100 rows while confirmation publishes 101 in W17's reproduction (W17-02/05). “Upload a CSV from any bank” overstates the approved layout scope. |
| 4 | partial | `backend/services/monthly_report_service.py`, `controllers/statement_controller.py`; `tests/api/test_statements_reports_contract.py::test_month_and_account_filters_and_foreign_resources_are_scoped`, `test_split_correction_updates_totals_categories_and_export_preserves_history`; all 11 cases in `tests/api/test_monthly_report_pdf.py` independently pass on installed ReportLab **4.4.10**. `views/Monthly.tsx` offers totals, source details and both exports. | W17-06/12: display the report's frozen account scope, household/day coverage and category totals. PDF discovery still says unavailable; docs still request 5.1.0. |
| 5 | verified | `frontend/app/src/views/Dashboard.tsx::run`, its `running` ref and both controls; `analysisShared.tsx::RunBanners/useSaved`; `tests/web/test_ui_fe3_trace.py::test_stale_refresh_controls_hold_old_result_and_send_once` tests both controls; `test_ui_issues_5_11_17.py::test_refresh_controls_share_action_and_block_duplicate_requests`, `test_stale_result_survives_failed_reload`. | None identified in the requested Dashboard behavior. Both controls share one action, block duplicate requests and retain stale output through an unsuccessful reload. |
| 6 | verified | `frontend/app/src/views/Demo.tsx` publishes no invented allocation; `engines/advice.py::unsupported_allocation_assets`; `tests/web/test_ui_scenario_sample.py::test_sample_reserve_and_allocation_follow_scenario_contract`; `tests/finance/test_fin_advice_contract.py::test_approved_allocation_fixture_has_only_d05_categories`, `test_unsupported_legacy_crypto_split_is_withheld_without_redistribution`. | None in demo scope. Unsupported legacy allocation is withheld, without replacement percentages. |
| 7 | verified | `frontend/app/src/views/Auth.tsx` labels an example estimate and leftover cash, states the fixed-buffer assumption and missing savings/debt/reserves, and separates verified capacity. `tests/web/test_ui_issue7_estimate.py::test_signup_example_is_a_qualified_estimate` independently passes. Landing's calculator is replaced by a fixed fictional specimen. | None identified. Old Auth “Safe to invest” finding no longer reproduces. |
| 8 | verified | `views/Demo.tsx`, `views/landing/storyScenario.ts`, `StoryScreens.tsx`; `tests/finance/test_fin_advice_contract.py::test_reproduction_reserve_and_contribution`; independently passing `tests/finance/test_money_correctness_wave11.py::test_reproduction_money_strings_and_reserve_rule`. Sample browser test checks 0.5 months/₹3,00,000. | None in this example: ₹3,30,000 target, ₹3,00,000 gap and 0.5 months agree. Proposed funding is distinguished from a posted transfer. |
| 9 | failed | Profile/draft handling and explicit-null scenarios are repaired in `profile_service.py`, `schemas.py`, `views/Profile.tsx`; `tests/api/test_profile_contract.py::test_optional_blank_inputs_round_trip_as_unknown`; independently passing `test_projection_gate_wave11.py::test_scenario_explicit_null_payment_stays_unknown_without_mutating_profile`. But `analysisShared.tsx:382` totals a null SIP as ₹0; `settings/ConsentCard.tsx:44` treats never-chosen consent as denied. | W17-04/07: preserve unknown frontend totals and explicit choice state. Keep split amounts in exact paise. Old explicit-null backend scenario fallback is repaired. |
| 10 | partial | `views/Onboarding.tsx` implements saved essentials, optional credit/goals with skips, later preferences; `profile_onboarding_service.py` enforces owner/revision checks. `tests/web/test_ui_onboarding_draft.py::test_draft_partial_reopens_with_exact_values_and_blank`, `test_skip_optional_credit`; `test_ui_onboarding_credit_goals.py::test_credit_and_goals_survive_reopen`; `tests/test_profile_progress_storage.py::test_onboarding_cas_rejects_a_session_that_read_an_old_revision`. | W17-09: reserve target/funding controls persist only in draft and silently disappear from profile creation/calculation. Explain their scope or remove unsupported controls. Old long-single-form finding is repaired. |
| 11 | verified | `frontend/app/src/Shell.tsx`, `routes.tsx`, `views/More.tsx`: Budget plan / Investment portfolio, Analysis reports / Monthly report, collapsed More areas and retained hashes. `tests/web/test_ui_issues_5_11_17.py::test_navigation_labels_and_unavailable_secondary`; `test_ui_wave_ux.py::test_navigation_prioritises_core_and_reveals_other_areas`; existing route/accessibility tests remain. | None identified in labeling/route compatibility. Old `details open` finding is repaired. |
| 12 | verified | `views/planning/RecordForm.tsx` uses friendly category labels and hides archive/reason controls for new budgets. `tests/web/test_ui_wave_ux.py::test_budget_creation_uses_friendly_categories` checks Groceries and absence of both controls; `test_ui_planning.py::test_budget_goal_debt_create_and_edit` retains creation/edit assertions. | None identified for budget creation. API identifiers remain implementation values, not normal visible category labels. |
| 13 | partial | `views/statements/Imports.tsx` names processing/review/completed/quarantined states; `analysisShared.tsx::partlyLine/RunBanners`, `Shell.tsx::AiLine` clarify fallback status. `tests/web/test_ui_wave_ux.py::test_shell_describes_rules_without_claiming_ai_is_available` checks optional-AI wording. | W17-07/08: Chat drops responder/publication provenance on reopen, calls declared figures checked, and labels degraded replies as temporary AI unavailability without preserving actual reason/source. Consent status is also misleading. |
| 14 | verified | `Shell.tsx::PublicHeader`, `styles/shell.css`; `tests/web/test_ui_wave_ux.py::test_mobile_header_keeps_login_visible` checks 390 px. `tests/web/test_ui_profile_contract.py::test_phone_signup_logout_login_journey` independently passes at 390×844 with actual signup/logout/login. | None identified at the requested width. |
| 15 | blocked | `views/Auth.tsx` has no signup data-use notice, privacy-document links or pre-ticked agreement. Owner says privacy facts are not supplied. `specs/008-privacy-account-lifecycle/spec.md` requires a factual inventory/notice; it does not supply the missing owner facts. | Owner must provide approved plain-language data use and actual notice documents/URLs. Missing information is BLOCKED; no invented-policy defect found on signup. Do not manufacture policy or dead links. |
| 16 | partial | `views/analysisShared.tsx:317` adds How calculated, unknown handling and limitations/rule-benchmark qualification. `tests/web/test_ui_fe3_trace.py::test_health_calculation_explanation` checks that paragraph. `engines/financial_health_engine.py` exposes component points and `score_basis`. | W17-10: explain weights, available-point normalization and grade thresholds. A 15% investment rate versus a 20% benchmark reads On track because its points exceed an unexplained 70% threshold. |
| 17 | verified | `views/settings/settings.css`, `views/money/money.css`, `ui/Table.tsx`, shared spacing/type/number styles. `tests/web/test_ui_issue17_populated.py::test_populated_transactions_no_mobile_overflow_or_console_errors`, `test_populated_budgets_no_mobile_overflow_or_console_errors`, `test_populated_reports_no_mobile_overflow_or_console_errors`; `test_ui_issues_5_11_17.py::test_issue_screens`. | No additional density defect identified. Bounded interface evidence, not complete visual/accessibility certification. Incorrect state content is separately recorded. |
| 18 | verified | `views/Landing.tsx`, `landing/StoryScreens.tsx`, `storyScenario.ts`: fictional statement → checked rows → report → budget/reserve draft; explicit preview/unknowns, no writes. `tests/web/test_landing_journey.py::test_landing_fictional_month_journey` independently passes. Existing tablet image shows the complete story. | None identified. No released real-bank/PDF-import or saved-sample-plan claim. |
| 19 | verified | `landing/LandingStory.tsx`, `views/landing.css`: reversible scroll phase, fit/media checks, inert aria-hidden decorative stage, semantic content and reduced-motion/static phone layout. `tests/web/test_landing_journey.py::test_landing_story_progressive_stage` independently passes; `test_landing_chrome_layouts` covers desktop/phone themes/motion. | No forced scrolling identified; only the activated read action scrolls/focuses. Observer-failure, zoom and screen-reader certification are not claimed. |
| 20 | verified | `tests/web/test_ui_issue20_devices.py::test_issue20_device_screenshots_and_console`, `test_issue20_keyboard_focus_and_primary_navigation`, `test_issue20_keyboard_primary_actions`, `test_issue20_reduced_motion_final_numbers`; `test_ui_accessibility.py::test_signed_in_screens` spans 360/768/1440 and route labels/overflow. Tests inspect focus and console/page errors; populated tests add table coverage. Orchestrator reports complete browser run green. | None identified against the bounded device/interaction requirement. W17 did not repeat the full matrix or equate screenshots with interaction tests. |

## Defects found, ranked by severity

### P1 — W17-01: Zero-capacity Chat approves continuing a SIP

**Files:** `engines/advice.py:79`, `engines/advice.py:94`, `backend/services/chat_service.py:294`.

**Reproduction:** Use the zero-capacity fictional profile in `tests/api/test_backend_publication.py` (income ₹65,000, expenses ₹55,000, savings ₹30,000, explicit zero debts/payment/investments). In the existing normal-HTTP Chat test, substitute only the mocked provider phrase with `Continue your monthly SIP.`. POST `/chat` returns status `ok`; the existing unsafe-reply rejection assertion fails. W17 executed this in memory: **1 failed, 31 deselected**, actual `ok`, expected `degraded`.

The action matcher omits “continue”. Fresh validation and historical publication share it. Prompting the model not to give an instruction does not enforce the rule. Repair publication and add wording-diverse fresh/stream/replay regressions without changing financial policy.

### P1 — W17-02: Confirmation publishes rows the user cannot review

**Files:** `frontend/app/src/views/statements/Imports.tsx:21`, `:50`; `backend/controllers/statement_controller.py:78`; `backend/finance/ledger.py:103`.

**Reproduction:** Upload a synthetic January statement with 101 distinct referenced transactions: one ₹45,000 salary and 100 expenses of ₹550, opening ₹20,000 and closing ₹10,000. The row endpoint returns 100. The UI fetches no further offset, displays Entries: 100, and has no pagination. Confirm decisions for the fetched rows. The backend publishes **all 101**, retaining classifications for omitted rows. W17 exercised actual upload, isolated parser, confirmation and report APIs: **supplied 101; fetched 100; published 101**, then failed a deliberate completeness assertion.

The configured row limit is 10,000, so this file is within the supported synthetic bounds. Load/review the full import or gate confirmation until its complete review scope is available; show a summary of the whole source.

### P1 — W17-03: Cached Projection bypasses its independent gate

**Files:** `frontend/app/src/views/Reports.tsx:113`; `frontend/app/src/views/analysisShared.tsx:351`.

**Reproduction:** With positive canonical capacity, provide a cached simulation with `optimized_trajectory.corpus_10yr`, an old `key_insight`, and `projection: {status: 'unavailable', missing_inputs: ['retirement_age'], assumptions_version: null}`. Reports → Projection renders the chart and old insight, and omits the missing input. Independently reproduced with the current-source Node renderer. ProjectionBlock checks numeric points; ProjectionTab checks capacity, not projection eligibility.

The repaired `/analysis/last` withholds this legacy trajectory, as its independent test confirms. This is a **frontend cached/local-response defense failure**, not proof today's normal API emits it. Fresh unavailable projections also need a missing-input/gate explanation instead of an empty card.

### P2 — W17-04: Null SIP becomes zero; split amounts use fractional paise

**File:** `frontend/app/src/views/analysisShared.tsx:340`, `:382`.

**Reproduction:** Call SipTable with one historical/partial row whose `monthly_amount` is null and `safe` is null. The total prop is **₹0** because `Number(null) || 0` enters the sum. Independently reproduced; the current fresh backend filters such rows, so no newly generated null-row claim is made.

Separately, `splitItems({equity:70, debt:20, gold:10}, 1.01)` returns rupees **0.707 / 0.202 / 0.101**. These synthetic probe shares illustrate arithmetic, not a recommended allocation. Floating multiplication creates fractional-paise money. Preserve unknown totals and consume/apportion exact paise using the documented rounding contract. Do not invent percentages or dismiss discrepancies with a generic rounding note.

### P2 — W17-05: Classification correction is missing from review

**File:** `frontend/app/src/views/statements/Imports.tsx:34`, `:59`.

**Reproduction:** Import a mapped CSV with unknown categories or a synthetic row with a wrong permitted classification. Category is plain text; the only select chooses add/match/distinct. Confirmation always sends `category: r.category`. The user cannot make the correction in `test_upload_review_correction_report_export_end_to_end`, which changes the category directly through the API.

Add permitted classification correction while retaining source amounts/dates and revision/conflict safeguards. This is missing synthetic UI delivery, separate from real-bank adapters.

### P2 — W17-06: Monthly report hides frozen scope and category totals

**File:** `frontend/app/src/views/Monthly.tsx:20`, `:109`.

**Reproduction:** Open an existing report, then change its account checkboxes without generating another report. The checkboxes describe a new-request draft; the old report has no saved-account-scope label. If `selected_scope_complete` is true, Coverage renders no coverage information even when household coverage is undeclared. `budget.actual_paise` is never rendered. The financial-classification filter is not a spending-by-budget-category summary.

The backend, CSV and PDF contain the evidence. Show frozen accounts, selected-account/day versus household coverage, and category totals. Source-confirmed presentation gap; no W17 browser reproduction is claimed.

### P2 — W17-07: Never-chosen consent is shown as denied

**Files:** `frontend/app/src/views/settings/ConsentCard.tsx:23`, `:44`; `backend/controllers/platform_controller.py`; `backend/services/consent_service.py`.

**Reproduction:** Create an account and open Settings without choosing either privacy option. The real API returns permission booleans false plus `choices.<purpose> = {state: 'never_chosen', granted: null}`. The component ignores choices, selects Do not allow and says **Current choice: Not allowed** twice. W17 independently reproduced this in Chromium: the adapted assertion expecting two Not recorded messages fails with count zero.

`test_settings_unknown_consent_is_not_reported_as_denied` mocks `{}`, unlike the real response, masking the mismatch. Use explicit choice state for presentation while keeping fail-closed permissions. No unauthorized processing was demonstrated.

### P2 — W17-08: Chat drops provenance and overstates declared figures

**Files:** `frontend/app/src/views/Chat.tsx:11`, `:34`, `:75`, `:118`; `views/chat/stream.ts:3`.

**Reproduction:** Receive a rules-only reply, then reopen the thread. Mapping retains role/content only; responder/status/publication labels disappear. A live successful AI reply says numbers are from a checked profile even though receipts distinguish unverified declarations from checked ledger scope. A replay may retain original `reply_source: ai` while current publication is withheld; status alone cannot describe both.

Backend receipt/replay tests remain meaningful; the frontend does not consume their fields. Preserve/display responder, original figures receipt and current publication separately. Historical origin stays unknown. Source-confirmed; no dedicated W17 provenance/reopen browser test was run.

### P2 — W17-09: Reserve inputs silently stop at onboarding draft

**File:** `frontend/app/src/views/Onboarding.tsx:49`, `:58`.

**Reproduction:** Enter reserve target months and monthly reserve funding, save through later steps, then create the profile. Both values persist in the draft but are absent from the `/profile` request. Calculation continues using the existing six-month/default funding rule, without explaining that these visible inputs have no effect.

Remove unsupported controls or explain their draft-only purpose. Do not create a new reserve policy as a repair. Shorter essentials/optional-skip persistence is present; the old long-form defect is withdrawn.

### P2 — W17-10: Score explanation omits actual calculation/status basis

**Files:** `frontend/app/src/views/analysisShared.tsx:156`, `:317`; `engines/financial_health_engine.py`.

The new paragraph does not give component weights, available-point normalization when credit is unknown, or grade thresholds. A current-source probe with investment rate **15%**, component **12/15**, benchmark **20%+** returns `ok` / On track because of a separate 70%-of-points rule. Explain that distinction and the actual score basis. Keep the useful limitations/rule-benchmark qualification; do not imply validated suitability.

### P2 — W17-11: Two Node tests assert superseded behavior

**File:** `tests/frontend/nothing_to_invest.test.mjs:182`.

`node --test tests/frontend/nothing_to_invest.test.mjs` independently gives **53 passed, 2 failed**. Failures: `test_reports_summary_null_omits_safe_row_pending_owner_copy_fix` and `test_reports_summary_missing_omits_safe_row_pending_owner_copy_fix`. They expect the capacity row absent and unsafe summary/quick-win sentinels present. Current Reports correctly shows Not available and suppresses those sentinels.

This is stale test integration, not a product regression. Replace those expectations with unavailable-value/reason/withholding assertions and document the intentional update. CI runs pytest/build, not this Node file; the green totals do not cover it. No assertion was edited by W17.

### P3 — W17-12: PDF discovery/docs contradict working export

**Files:** `backend/controllers/statement_controller.py:18`; `docs/statements-reports-contract.md`, Scope/Discover/PDF sections.

`GET /statement-formats` advertises CSV only / PDF unavailable despite both export routes working. The old inventory says no renderer/dependency and 415; the follow-up requests ReportLab 5.1.0 despite the approved manifest and installed **4.4.10**. Reconcile discovery/docs. Old missing-ReportLab/uncollectable-pypdf findings no longer reproduce.

## Worker claims and test integrity

- **Confirmed:** PDF tests exist, import pypdf directly rather than skip it, and ran: **11 passed** on ReportLab 4.4.10 / pypdf 6.11.0. They cover both routes, headers, frozen CSV totals, rupee text, unknown balance, owner isolation and stale/draft refusal. W17 did not render PDF pages or repeat the worker's 60-transaction multipage visual stress case.
- **Confirmed with limits:** Publication tests retain rejection, immutable-original and receipt assertions, including stream validation before emission. Their phrase list does not cover W17-01. An assertion using the same matcher is not independent proof of unrestricted narrative safety.
- **Not confirmed for the current combined tree:** `tests/frontend/MONEY-report.md` reports 55/55 Node cases passing. Current run is 53/55 after later Reports changes superseded two transitional expectations. Its unknown-capacity/Credit/Stocks/authoritative-amount cases still pass.
- **Not confirmed against the real API:** the unknown-consent test's `{}` mock differs from the actual false permission booleans plus never-chosen metadata. The real browser path fails W17-07.
- **Not confirmed end to end:** an API classification-correction test does not prove a usable frontend correction control. Small-file upload tests do not exercise the 100-row review boundary.
- **Repaired since the old review:** missing ReportLab/pypdf, Auth Safe to invest wording, explicit-null backend scenario fallback, expanded More areas and long single-screen onboarding. Backend fresh/cached projection equality independently passes; frontend cached projection defense remains open.
- **Test changes inspected:** existing finance, ownership, conflict, fallback, unknown and reduced-motion assertions remain. Chart selectors now test stacked bars; count-up replacement checks exact final values immediately. Positive-plan fixtures changed risk to an in-scope allocation without enabling crypto. The authorized PDF 415→200 export change retains unsupported-import and pilot-gate checks. No real-bank support, approved privacy notice, live-provider or public-advice release is proved by those changes.
- **Reachability limit:** the old sample test now navigates directly to `#/demo`, proving route access/isolation, not a landing link. The replacement landing has a separately passing in-page read journey, so no broken promised sample CTA is inferred.

## Independently executed checks

Python: `C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe -B`, with `PYTHONUTF8=1`, `PYTHONDONTWRITEBYTECODE=1`; pytest flags `-q -p no:cacheprovider -W ignore --tb=short`.

| Focused selection / probe | Observed result |
| --- | --- |
| `tests/api/test_monthly_report_pdf.py` | **11 passed**, 12.07 s, exit 0. Runtime versions independently read from installed metadata. |
| `tests/api/test_projection_gate_wave11.py tests/finance/test_money_correctness_wave11.py` | **25 passed**, 5.98 s, exit 0: backend fresh/cached projection gate, explicit-null payment scenarios, stored unknown SIP, fractional-paise rejection, reserve arithmetic. |
| `tests/web/test_ui_profile_contract.py::test_phone_signup_logout_login_journey`, `test_ui_issue7_estimate.py::test_signup_example_is_a_qualified_estimate`, `test_landing_journey.py::test_landing_fictional_month_journey`, `test_landing_story_progressive_stage` | **4 passed**, 10.25 s, exit 0. No screenshots generated. |
| `node --test tests/frontend/nothing_to_invest.test.mjs` | **53 passed, 2 failed**, exit 1; both stale expectations named in W17-11. |
| In-memory phrase variant of `test_new_chat_withholds_ineligible_instruction_before_any_event[False-zero]` | **1 failed, 31 deselected**, 4.42 s; actual `ok`, expected `degraded`. Only the process-local provider phrase changed. |
| In-memory 101-row API/worker probe using statement-contract fixtures | **1 intentional completeness failure**, 4.54 s: 100 fetched / 101 published. This is a new process-local probe, not a failure of the unchanged two-row test. |
| In-memory actual-response variant of `test_settings_unknown_consent_is_not_reported_as_denied[chromium]` | **1 failed**, 11.07 s: two Not allowed labels, zero Not recorded. No `{}` mock. |
| Current TSX source-runtime probes using the existing Node loader | Unavailable cached chart and insight **rendered**, missing input **absent**; null SIP total **₹0**; ₹1.01 split **0.707/0.202/0.101**; 15%-versus-20% benchmark **On track**. No persistent probe files. |

An initial combined PDF/wave-11 invocation's completion was not retained; the bounded selections above were rerun for inspectable final results and are the counted evidence. No full suites, fresh build, clean-install CI, PDF visual rendering, production migration or release checks were run by W17.

Existing images inspected: `design/v2/shots-issues/issue17-settings-1440-light-after.png`, `issue17-reports-390-light-after.png`, `issue20-landing-768-light.png`. Settings and landing support the layout direction. Phone Reports captures a faded empty-state entrance, so it is not treated as completed populated-report visual proof; populated test bodies were inspected separately. Image freshness against every current source change is not certified.

The first oversized report-write command was rejected by Windows before execution (error 206); smaller report-only writes succeeded. No implementation changes were made to work around it.

## Owner blockers and final acceptance

1. **Issue 3 — real-bank layouts:** Owner must select/supply approved synthetic or sanitized representative layouts and acceptance scope. Synthetic-inr-v1 and explicit mapping remain limited previews; no real-bank compatibility or real-data release is counted as done.
2. **Issue 15 — privacy facts:** Owner must supply factual data use, processing/sharing, retention and notice-document content/locations. Current signup lacks these facts/links and does not invent them. Keep the issue blocked until approved content exists.

D04/D05/D06, independent public-advice eligibility, synthetic pilot controls, billing/execution restrictions and live-provider gates remain unchanged in the reviewed changes. No replacement allocation, invented return pack or new financial policy is requested. Exact backend ledger/PDF money and Indian grouping have meaningful passing evidence; W17-04 means the end-to-end money/unknown rule is still incomplete. AI publication and provenance also remain incomplete.

**Overall answer: No. Repair the three P1 defects and the listed acceptance gaps, update stale regression expectations and capability documentation, then obtain synchronized focused verification before presenting this as the completed pilot implementation. Keep the two owner blockers explicitly open.**

Document validation passed: all 20 ordered issue rows, status counts, 47 test-function references (including observed dynamic Node names), final newline, whitespace and merge-marker checks. Report-only git diff checking passed; because this file is untracked, the independent content validation provides the substantive document check.
