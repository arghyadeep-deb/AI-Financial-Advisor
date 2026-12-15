# MONEY handoff — 2026-11-09

## Issue status

| Issue | Status | Evidence |
| --- | --- | --- |
| RN-01 | partial | `lib.ts` now exposes `contributionState`: available / none / unknown, validating nonnegative safe integer paise without coercion. Credit, Stocks and the shared investment renderer use it. Null, omitted, empty and malformed amounts stay unknown. **The exported legacy `nothingToInvest` still returns true for unknown** to preserve suppression in outside-owned Dashboard, Portfolio and Reports. Its original false-return expectation is not fixed or claimed passing. Absent/empty snapshots now also withhold advice. |
| RN-02 | verified | Null and omitted capacity in saved Credit, returned/scenario Credit and Stocks show unknown capacity and the canonical reason, with no zero claim or recommendation. Stocks separately retains the pilot explanation. All six review wording probes pass. |
| RN-03 | verified | `safeAmount` accepts only the canonical safe integer paise field. Null, omitted, absent, empty or invalid canonical data returns null regardless of numeric stored contribution. Dashboard renders an em dash and “Not worked out yet” even with a conflicting numeric investment fallback. This is synthetic disagreement coverage, not a claim that a real stored disagreement was found. |

## Files changed by this worker

- `frontend/app/src/lib.ts`
- `frontend/app/src/views/Credit.tsx`
- `frontend/app/src/views/Stocks.tsx`
- `frontend/app/src/views/analysisShared.tsx` — only capacity gating, the shared unknown banner and `safeAmount`.
- `tests/frontend/nothing_to_invest.test.mjs`
- `tests/finance/test_unknown_contribution_boundary.py`
- `tests/frontend/MONEY-report.md`

No other worker's files were edited, reverted or reformatted. No existing test was weakened or deleted.

## Request for Sol / next owner

The shared ownership rule prevents edits to `Dashboard.tsx`, `Portfolio.tsx` and `Reports.tsx`. Their inverse uses of `nothingToInvest` require a coordinated migration:

1. `frontend/app/src/views/Dashboard.tsx`: withhold advice unless `contributionState(snap) === "available"`.
2. `frontend/app/src/views/Portfolio.tsx`: apply the same positive-capacity gate to the amount hero and related advice.
3. `frontend/app/src/views/Reports.tsx`: migrate the projection and Summary gates. Retain an unavailable contribution row with its canonical reason instead of omitting it or using `recommended_sip`, as requested by the review.
4. Only after those callers migrate, narrow or retire `lib.ts::nothingToInvest`. A strict “none” predicate is `contributionState(snap) === "none"`; it is never affirmative investment permission when inverted. Update the transitional legacy-predicate regression explicitly as part of that contract migration.

Do not ship a helper-only strict-zero change. RN-01 remains partial until this coordinated step is done. No policy decision, replacement allocation, authorization change or production migration is requested. D04/D05/D06 and pilot gates were not changed.

## Commands and observed results

All commands ran in the worktree root unless a different directory is shown. Source/spec/history reads used Get-Content and rg. No repository/subdirectory AGENTS/CLAUDE file was found in the applicable checked paths; the ancestor `C:/Users/Arghyadeep/CLAUDE.md` was read and empty.

```powershell
node --test tests/frontend/nothing_to_invest.test.mjs
# Initial harness: 14 passed, 37 failed, exit 1; included an invalid common-component mock.
# Corrected pre-fix harness: 17 passed, 34 failed (51 tests), exit 1.
# Canonical amount/state/Credit/Stocks fixes: 51 passed, exit 0.
# Added absent/invalid shared-banner regression: 53 passed, 1 failed, exit 1.
# Shared-banner fix: 54 passed, exit 0.
# Added absent/empty snapshot advice regression: 54 passed, 1 failed, exit 1.
# Legacy suppression fix: 55 passed, 0 failed, exit 0.

node --test --test-reporter=tap tests/frontend/nothing_to_invest.test.mjs | Select-String -Pattern '^# tests','^# pass','^# fail','^not ok'
# Final, after shared InvestmentResults migrated to the explicit state:
# tests 55; pass 55; fail 0; exit 0.

$env:PYTHONUTF8='1'; $env:PYTHONDONTWRITEBYTECODE='1'
& 'C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe' -B -m pytest tests/finance/test_unknown_contribution_boundary.py tests/finance/test_cashflow_and_money.py tests/finance/test_analysis_api.py tests/finance/test_fin_advice_contract.py -q -p no:cacheprovider -W ignore
# 133 passed in 38.01s, exit 0. Includes all 9 new Python cases.

& 'C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe' -B -m pytest tests/finance/test_unknown_contribution_boundary.py --collect-only -q -p no:cacheprovider -W ignore
# 9 tests collected, exit 0.

# Working directory: frontend/app
npm run typecheck
# tsc --noEmit, exit 0; final run after the shared renderer migration also exited 0.
```

`git diff --check -- <the changed source/test paths>` exited 0. These frontend paths were already untracked, so this command alone does not validate their contents. Git status exited 0 with user-level git-ignore permission warnings. Some read-only rg discovery commands referencing nonexistent paths or Windows globs exited 1/2; they were not test runs.

A separate read-only Python `-B -` check passed for all seven changed files: UTF-8 readable, final newline, no trailing whitespace; the report's exact-name lists contain 55 Node and 9 Python cases. Exit 0. A final scoped `git diff --check` also exited 0.

The Python suite used the repository's isolated SQLite fixtures and disabled providers. The new ledger case imports a fictional synthetic CSV with income 100000, spending 55000, opening 20000 and closing 65000, confirms it through the existing importer and report APIs, then checks canonical no-shortfall capacity remains null.

Not run: `npm run build`, full `pytest tests/web`, any served-bundle/browser walkthrough, full backend suite, deployment, live providers or production migrations. The Node probes transpile current TS/TSX in memory and render actual view branches with mocked hooks/UI. They establish branch/text/amount behavior, not layout, effects, interactions or the currently served bundle. The historical browser review was read; its findings were checked against current source runtime probes rather than assumed still open.

## New Node tests — exact names, all PASS in final run

```text
test_contribution_state_missing_contribution_is_unknown
test_contribution_state_null_contribution_is_unknown
test_contribution_state_explicit_zero
test_contribution_state_known_positive
test_contribution_state_known_shortfall
test_contribution_state_empty_snapshot
test_contribution_state_rejects_blank
test_safe_amount_rejects_blank
test_contribution_state_rejects_numeric_string
test_safe_amount_rejects_numeric_string
test_contribution_state_rejects_false
test_safe_amount_rejects_false
test_contribution_state_rejects_fractional
test_safe_amount_rejects_fractional
test_contribution_state_rejects_negative
test_safe_amount_rejects_negative
test_contribution_state_rejects_nan
test_safe_amount_rejects_nan
test_contribution_state_rejects_infinite
test_safe_amount_rejects_infinite
test_contribution_state_rejects_unsafe_integer
test_safe_amount_rejects_unsafe_integer
test_legacy_predicate_keeps_unknown_advice_suppressed_pending_caller_migration
test_unknown_banner_preserves_unknown_wording
test_unknown_banner_does_not_claim_zero
test_unknown_investment_hides_sip_and_instructions
test_safe_amount_unknown_without_fallback
test_safe_amount_authoritative_unknown_beats_stored_contribution
test_safe_amount_missing_canonical_field_beats_stored_contribution
test_safe_amount_absent_or_empty_snapshot_cannot_authorize_legacy_amount
test_safe_amount_known_canonical_beats_fallback
test_absent_and_invalid_snapshot_banner_never_claims_zero
test_empty_snapshot_hides_credit_and_stock_recommendations
test_absent_or_empty_snapshot_withholds_advice_across_analysis_views
test_indian_grouping_survives_canonical_capacity_display
test_credit_null_saved_does_not_claim_nothing_spare
test_credit_null_result_does_not_claim_nothing_spare
test_stocks_null_does_not_claim_nothing_to_invest
test_dashboard_null_shows_not_worked_out_and_hides_summary_and_steps
test_portfolio_null_shows_unknown_banner
test_reports_summary_null_omits_safe_row_pending_owner_copy_fix
test_reports_investment_null_shows_unknown_banner
test_reports_projection_null_shows_unknown_banner
test_credit_missing_saved_does_not_claim_nothing_spare
test_credit_missing_result_does_not_claim_nothing_spare
test_stocks_missing_does_not_claim_nothing_to_invest
test_dashboard_missing_shows_not_worked_out_and_hides_summary_and_steps
test_portfolio_missing_shows_unknown_banner
test_reports_summary_missing_omits_safe_row_pending_owner_copy_fix
test_reports_investment_missing_shows_unknown_banner
test_reports_projection_missing_shows_unknown_banner
test_zero_keeps_all_investment_instructions_suppressed
test_shortfall_keeps_all_investment_instructions_suppressed
test_known_positive_does_not_receive_unknown_banner_and_keeps_pilot_gate
test_unknown_without_reason_explains_missing_inputs
```

The two Summary tests deliberately record existing omission behavior and do not claim the review's unavailable-row recommendation is implemented. The original review's RN-01 assertions that `nothingToInvest(null/omitted contribution)` returns false remain unresolved; the new explicit-state tests validate their financial meaning without falsely claiming the legacy boolean has been narrowed.

## New Python tests — exact names, all PASS in the 133-test run

```text
test_run_response_serializes_unknown_contribution_as_null
test_last_response_serializes_unknown_contribution_as_null
test_chat_unknown_fallback_reports_missing_input_not_zero
test_chat_unknown_receipt_keeps_unknown
test_chat_ledger_unknown_fallback_preserves_uncertainty
test_chat_missing_snapshot_requests_profile
test_unknown_contribution_is_present_and_null_in_run_and_saved_http[None]
test_unknown_contribution_is_present_and_null_in_run_and_saved_http[omitted]
test_no_shortfall_observed_ledger_capacity_stays_null
```

These backend probes passed against the existing backend; no backend fix was required or made.

## Consumer contracts

- `frontend/app/src/lib.ts::contributionState(snapshot)`: available only for known positive safe integer paise; none for known zero or known positive integer shortfall; otherwise unknown. Never use `state !== "none"` as investment permission. `contributionReason` preserves the canonical reason, otherwise names missing inputs or explains that inputs are missing.
- `frontend/app/src/lib.ts::nothingToInvest(snapshot)`: transitional advice-withholding predicate; unknown returns true, including absent/empty snapshots. Its name must not be used to choose zero wording.
- `frontend/app/src/views/analysisShared.tsx::safeAmount(snap, _inv?)`: canonical amount only, in display rupees; null for unknown/invalid/absent data. The optional second argument remains accepted for source compatibility but cannot supply an amount. No legacy amount fallback is authorized.
- `frontend/app/src/views/analysisShared.tsx::NothingToInvest` and `InvestmentResults`: explicit unknown wording and known-positive-only investment rendering, including absent/invalid snapshots. Canonical reasons remain visible.
- `frontend/app/src/views/Credit.tsx` and `Stocks.tsx`: capacity unknown withholds all recommendations and explains why. Saved and returned Credit snapshots are assessed separately; Stocks preserves the separate pilot explanation.
- Unchanged backend boundaries: `engines/cashflow.py`, `backend/services/finance_snapshot_service.py`, `backend/schemas/schemas.py` preserve integer-paise-or-null capacity with status/reason in run and saved JSON; `backend/services/chat_service.py` preserves unknown in explanations and figure receipts. New tests assert these boundaries without changing them.
