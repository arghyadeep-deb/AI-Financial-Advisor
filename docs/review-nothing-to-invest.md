# REVIEW-NOTHING: unknown contribution versus nothing to invest

Reviewed 2026-11-09 in the shared `ui2` worktree, branch `frontend-v2`.
Review only: this document is the only repository file created or edited by this worker.
Line references describe the files read during this review; other workers can move them.

## Decision

**Yes, `nothingToInvest` conflates unknown with zero. There is a real user-facing defect in Credit and Stocks, but Dashboard, Portfolio and the investment/projection report paths already distinguish unknown in their banner text.** They still withhold investment instructions for unknown capacity, which is correct. Unknown capacity does not authorize a recommendation.

The backend already sends `available_contribution_paise`. Its normal unknown representation is an explicit JSON `null`, accompanied by `contribution_status: "unavailable"` and an explanation. This is a reachable state, not merely a hypothetical missing API property. An omitted property in a nonempty snapshot triggers the same frontend behavior, although normal current snapshot serialization does not omit it.

Do not fix this by changing the helper to strict zero while leaving its callers unchanged: some callers use its inverse as permission to render advice. Preserve withholding for both zero and unknown while choosing different explanations.

## Issue dispositions

| ID | Status | Evidence and implication |
|---|---|---|
| RN-01 | **verified** | `frontend/app/src/lib.ts:31-34` returns `true` for both omitted and null contribution with zero shortfall. Two in-memory regression assertions failed against current source. The boolean combines unavailable capacity with known lack of capacity. |
| RN-02 | **verified** | `frontend/app/src/views/Credit.tsx:197-200` and `Stocks.tsx:39-40` turn that boolean into definite claims of no spare money. Six assertions failed for null/omitted values across saved Credit, returned Credit and Stocks. These are real incorrect explanations of an unknown amount. |
| RN-03 | **partial** | `frontend/app/src/views/analysisShared.tsx:114-119` can replace an unknown canonical snapshot amount with a numeric `inv.contribution` fallback. The isolated assertion failed (`null` expected, `1` rupee returned). Dashboard can therefore show an amount beside an unknown banner if responses disagree. A normally generated current backend investment result preserves null, so an inconsistent real stored record was **not** demonstrated. |
| RN-04 | **not reproducible** | For a canonical unknown snapshot with no shortfall, the claimed false “nothing to invest” message was not reproduced in Dashboard, Portfolio, Reports Investment/Projection, or backend chat fallbacks. Their current unknown branches were exercised with synthetic inputs. Reports Summary omits the amount row instead of explaining it locally, but does not itself replace it with zero. |

No implementation fix was applied. “Verified” above means the stated behavior was reproduced, not that a fix has passed.

## Exact source and failure scenario

`frontend/app/src/lib.ts:31-34` currently contains:

```ts
export function nothingToInvest(snapshot: any): boolean {
  if (!snapshot || !Object.keys(snapshot).length) return false;
  return !snapshot.available_contribution_paise || !!snapshot.shortfall_paise;
}
```

The first condition only excludes absent/empty snapshots. On a nonempty object, `!undefined`, `!null` and `!0` are all `true`.

| Snapshot | Actual helper result | Meaning |
|---|---|---|
| `{ contribution_status: "unavailable", shortfall_paise: 0 }` | `true` | Missing amount incorrectly shares the zero branch. |
| `{ available_contribution_paise: null, shortfall_paise: 0 }` | `true` | Current backend unknown state shares the zero branch. |
| `{ available_contribution_paise: 0, shortfall_paise: 0 }` | `true` | Known zero. |
| `{ available_contribution_paise: 100, shortfall_paise: 0 }` | `false` | Known positive integer paise. |
| `{ available_contribution_paise: null, shortfall_paise: 100 }` | `true` | Independently known shortfall justifies withholding, despite unknown capacity. |
| `{}` | `false` | Existing empty-snapshot special case; not evidence of positive eligibility. |

Reachable synthetic profile: monthly income ₹1,00,000, expenses ₹40,000, savings ₹2,40,000, investments explicitly zero, debt balance ₹5,00,000, monthly debt payment unknown. There is no income/expense shortfall, but affordability cannot be calculated without the debt payment. The canonical snapshot contains:

```json
{
  "available_contribution_paise": null,
  "contribution_status": "unavailable",
  "shortfall_paise": 0,
  "contribution_reason": "A debt balance is recorded but the monthly payment is not, so the amount you can safely invest cannot be determined. Add your monthly debt payment.",
  "missing_inputs": ["monthly_debt_payment", "credit_score"]
}
```

Loading an analysis with that snapshot makes the helper return `true`. Credit then claims the numbers leave nothing spare; Stocks claims there is nothing to invest. Neither conclusion follows from the missing payment. Suppressing the recommendations does follow from the missing evidence.

## What each caller's user reads

| Caller and exact lines | Current behavior for null/omitted amount, zero shortfall |
|---|---|
| `Dashboard.tsx:91-105, 138-150, 180-205` | `none` becomes true. With aligned unknown investment data, the main amount is `—` and “Not worked out yet.” `NothingToInvest` supplies “We can't work out a safe amount yet.” plus the missing-input reason and Open profile. Executive summary, suggested split, Next steps and Quick wins are hidden. This hides non-investment actions too; it is broader than investment suppression, but does not claim unknown equals zero. |
| `analysisShared.tsx:92-105` | Despite its component name, `NothingToInvest` tests `available_contribution_paise == null && !shortfall_paise` first. It explicitly displays unknown wording and the snapshot reason, then a caller reason, then “Some numbers we need are missing. We don't guess them.” The fixed zero wording only appears in its other branch. A positive shortfall can legitimately select that branch. |
| `analysisShared.tsx:114-119, 122-142` | `safeAmount` returns null when both sources are unknown; `ledgerRows` adds a contribution row only for a finite numeric field. However, `safeAmount` currently tries investment-result values even when a supplied snapshot is explicitly unknown; see RN-03. |
| `Portfolio.tsx:38-45, 72-90, 108-116` | With an investment result, `none` is true and the amount hero is absent. `InvestmentResults` shows the unknown banner. Without an investment result, the user gets “No saved plan yet,” not a zero assertion. This applies to saved and what-if results after the snapshot selection at line 43. |
| `analysisShared.tsx:406-447` (`InvestmentResults`) | `none` is also true when `safeAmount` is null. The unknown banner replaces allocation, SIP table and one-time suggestions; Key advice is hidden. Emergency fund, Tax saving and disclaimer remain. Emergency-fund action text is outside this gate, so this helper alone does not sanitize every narrative; the backend output guard remains necessary. Projection rendering inside this component is already disabled by `false &&` at line 426. |
| `Reports.tsx:35-58, 78-97` (Summary) | The “Safe to invest each month” row is removed at line 85. Executive summary, Quick wins, Top priorities and personalized message still render. With current canonical backend fallback data, the summary explains missing capacity. Unlike Dashboard, Reports does not suppress these narrative fields, so backend guards matter. |
| `Reports.tsx:56` (Investment) | Uses `InvestmentResults`; same unknown banner and suppression as Portfolio. |
| `Reports.tsx:111-119` (Projection) | Returns the shared unknown banner before checking or rendering the projection; it does not show a chart. |
| `Credit.tsx:188-210` | Both returned-result and saved-snapshot branches display “No card recommendations right now.” followed by “Your numbers leave nothing spare each month, so adding a new card is not advised yet.” The returned-result branch adds “Close the gap first.” Those definite financial claims are wrong for unknown capacity without a known gap. |
| `Stocks.tsx:34-45` | After profile/investment-result prerequisites, the helper selects the literal “Nothing to invest each month right now.” and “Your current numbers leave no money to invest…” It returns before the pilot-gate explanation. Unknown therefore receives both a false zero assertion and the wrong explanation for unavailable stock ideas. |
| `Chat.tsx:1-4, 24-35, 106-118` | Does **not** call `nothingToInvest`. It displays backend reply text and replaces streamed text with the degraded reply. The frontend cannot introduce this helper's false-zero wording into the reply. The suggested “Why this split…” question at lines 149-152 depends only on an investment section existing, so can still be offered for an unavailable plan; that is a separate prompt-copy concern. |

All frontend paths above are relative to `frontend/app/src/views/` unless otherwise stated.

### Chat fallbacks and backend summary

- `backend/services/chat_service.py:75-99`: observed-ledger snapshots use the observed-period/coverage explanation at lines 76-80. Missing snapshot asks for profile completion at lines 81-83. Known positive shortfall says “nothing to invest right now” at lines 84-87, which is supported by that shortfall. Unknown capacity with `contribution_status == "unavailable"` uses `contribution_reason` and asks for the monthly debt payment at lines 92-94. Only the final known-none branch says “nothing left to invest.”
- `chat_service.py:217-244, 275-278`: chat reads `current_snapshot`; the prompt explicitly labels a None amount `UNAVAILABLE` and prohibits SIP/investment amounts for unavailable or zero capacity.
- `chat_service.py:308-322, 338-356`: normal and streaming chat use the deterministic reply for ledger coverage and provider failures. No live provider was used to verify these functions.
- `chat_service.py:47-71`: the figures receipt records an unknown contribution as `value: "unknown", status: "unknown"`, not a numeric zero.
- `backend/services/output_guard.py:309-340`: `deterministic_summary` uses `contribution_reason` for unavailable capacity at lines 319-320. This is why Reports Summary can explain the missing value in the narrative even though its amount row is hidden. The generic next-debt-payment action for unavailable ledger capacity can be imprecise; it is distinct from conflating unknown with zero.

## Backend field contract

1. `engines/cashflow.py:83-86` defines `available_contribution_paise: Optional[int]`, with `None == unavailable`, and separate `available | none | unavailable` status. `to_dict` at lines 98-101 copies the field; it does not drop None.
2. `engines/cashflow.py:130-138, 165-174` sets unknown contribution to None when a recorded debt has an unknown payment. `backend/services/profile_service.py:157-196` preserves the missing payment while rejecting other required unknown inputs. Thus not every incomplete profile produces a snapshot: some are rejected with 422; the debt-payment case does produce this partial snapshot.
3. `backend/services/finance_snapshot_service.py:50-62` sets ledger contribution to None/unavailable when there is no known shortfall, because historical surplus cannot establish future flow/liquidity. With a known ledger shortfall it sets 0/none. It also supplies coverage, reason and missing inputs. This is another normal route to unknown.
4. `backend/services/analysis_service.py:61-79, 125-139` stores and returns `snapshot.to_dict()`; `get_last` at lines 171-182 returns the stored snapshot. An old record lacking a snapshot can yield `{}`; no current serializer is manufacturing zero for an unknown contribution.
5. `backend/schemas/schemas.py:196-209, 287-299` keeps snapshots as dictionaries. `backend/controllers/analysis_controller.py:20-48` returns those response models without excluding None. Actual response-model serialization probes retained the field with JSON `null` for both run and last response shapes. These probes did not make a new HTTP request; the existing focused API test separately passed.
6. `engines/advice.py:138` onward and `tests/finance/test_fin_advice_contract.py:223-232` preserve null investment contribution and suppress investment instructions. A consistent current investment result therefore does not supply a numeric fallback over a null snapshot. RN-03 is defensive handling of disagreement/partial historical data, not evidence that the backend normally sends inconsistent figures.

## Minimal recommended fix — do not apply in this review

Ask the frontend owners to make one coordinated change, with no financial-policy or calculation changes:

1. Make the distinction explicit: known positive capacity, known zero/shortfall, and unknown. A small shared status helper can serve all callers. If retaining `nothingToInvest`, its name should mean **known** zero or a known positive shortfall: use exact comparisons rather than truthiness. A value of `null`, `undefined`, an absent field, or an empty snapshot must remain unknown. Validate integer paise without coercing strings/blanks.
2. Separately require known positive canonical capacity before rendering allocation, SIPs, one-time investment suggestions, projections or affirmative investment instructions. Unknown and known zero both withhold instructions, but select different explanations. Update every inverse-boolean caller together; changing only line 33 could expose Reports Projection and Credit/Stocks paths.
3. Route Credit and Stocks unknown cases to uncertainty wording using the canonical reason (and keep the independent named-product/pilot gate). Reserve “nothing spare,” “no money,” and “close the gap” for evidence supporting those claims. The existing shared unknown banner can supply the pattern; it may be renamed for clarity.
4. In `safeAmount`, an explicitly supplied canonical snapshot with unknown contribution must return null rather than a numeric investment-result fallback. If historical responses without any snapshot need compatibility handling, label and gate that path explicitly; do not promote an unknown canonical value to known.
5. Reports Summary should retain a contribution row reading “Not available” with its canonical reason for unknown, rather than silently omit the row or fall back to `recommended_sip`. Preserve backend narrative guards; this review does not authorize broader narrative policy changes.

No replacement allocation, tax rule, reserve formula, D04/D05/D06 decision, migration or pilot-gate change is needed.

## Tests run and tests to add

No persistent test file was created because only this review document is owned. The following are **in-memory review probes**, not installed repository tests. They transpile the actual current functions/TSX with the already installed TypeScript package, run with Node, and use React server rendering with mocked UI components/hooks. They verify branches/text, not browser layout, effects, navigation or a served bundle.

### Frontend probe A: 14 passed, 3 failed

Command: PowerShell here-string piped to `node --input-type=module`, working directory `frontend/app`. Actual source was read through `fs.readFileSync`, `nothingToInvest` extracted through the TypeScript AST, TS/TSX transpiled in memory, and results rendered with `react-dom/server`. Final output: `TOTAL 14 passed, 3 failed`. The harness deliberately sets exit code 1 when assertions fail.

| Exact probe name | Result |
|---|---|
| `test_nothing_to_invest_missing_contribution_is_unknown` | **FAIL**, expected false, actual true |
| `test_nothing_to_invest_null_contribution_is_unknown` | **FAIL**, expected false, actual true |
| `test_nothing_to_invest_explicit_zero` | PASS |
| `test_nothing_to_invest_known_positive` | PASS |
| `test_nothing_to_invest_known_shortfall` | PASS |
| `test_nothing_to_invest_empty_snapshot` | PASS (documents existing false result, not positive eligibility) |
| `test_unknown_banner_preserves_unknown_wording` | PASS |
| `test_unknown_banner_does_not_claim_zero` | PASS |
| `test_unknown_investment_hides_sip_and_instructions` | PASS |
| `test_safe_amount_unknown_without_fallback` | PASS |
| `test_safe_amount_authoritative_unknown_beats_stored_contribution` | **FAIL**, expected null, actual 1 rupee |
| `test_dashboard_unknown_shows_not_worked_out` | PASS |
| `test_dashboard_unknown_hides_summary_and_steps` | PASS |
| `test_portfolio_unknown_shows_unknown_banner` | PASS |
| `test_reports_summary_unknown_omits_safe_row` | PASS (current behavior, not the proposed improved copy) |
| `test_reports_summary_still_shows_summary_and_steps` | PASS |
| `test_reports_projection_unknown_shows_unknown_banner` | PASS |

The unknown fixture had null capacity, zero shortfall and a missing-payment reason. The instruction-suppression probe deliberately supplied a synthetic “Start SIP immediately” result to establish that its text was not rendered.

### Frontend probe B: 0 passed, 6 failed

Command: another PowerShell here-string piped to `node --input-type=module` from `frontend/app`. It transpiled the exact Credit `cards` JSX branch and full Stocks source, supplied synthetic data, and rendered text with mocked hooks/UI. Actual final exit code: **1**; `TOTAL 0 passed, 6 failed`.

- `test_credit_null_saved_does_not_claim_nothing_spare`: **FAIL**.
- `test_credit_null_result_does_not_claim_nothing_spare`: **FAIL**.
- `test_stocks_null_does_not_claim_nothing_to_invest`: **FAIL**.
- `test_credit_missing_saved_does_not_claim_nothing_spare`: **FAIL**.
- `test_credit_missing_result_does_not_claim_nothing_spare`: **FAIL**.
- `test_stocks_missing_does_not_claim_nothing_to_invest`: **FAIL**.

An initial version of this second harness exited 1 before assertions with `ReferenceError: exports is not defined`. Adding an in-memory CommonJS `exports` binding corrected the harness; the six failures above are from the corrected run, not that setup error.

### Existing backend regressions: 5 passed

Actual command from the repository root:

```powershell
$env:PYTHONUTF8='1'; $env:PYTHONDONTWRITEBYTECODE='1'
& 'C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe' -B -m pytest tests/finance/test_cashflow_and_money.py::test_debt_balance_without_payment_makes_contribution_unavailable_not_positive tests/finance/test_cashflow_and_money.py::test_zero_balance_profile_is_valid_and_zero_not_unknown tests/finance/test_cashflow_and_money.py::test_FIN01_deficit_45000_vs_55000 tests/finance/test_fin_advice_contract.py::test_unknown_contribution_suppresses_instructions_and_keeps_null_capacity tests/finance/test_analysis_api.py::test_debt_balance_and_payment_are_distinct_inputs -v -p no:cacheprovider -W ignore
```

Exit **0**, **5 passed in 4.52s**. All five exact node IDs above passed. `tests/conftest.py` pins test configuration, clears provider keys and creates isolated temporary SQLite databases. Bytecode and pytest cache writes were disabled. No live data/providers were used.

### Backend serialization/fallback probes: 6 passed

Command: PowerShell here-string piped to the same interpreter with `-B -`. Actual exit **0**, `TOTAL 6 passed, 0 failed`. It called actual `build_snapshot`, `AnalysisResponse.model_dump_json`, `LastAnalysisResponse.model_dump_json`, and the actual `deterministic_reply`/`snapshot_figures` function ASTs with only their pure dependencies. No database or provider calls.

- `test_analysis_response_serializes_unknown_contribution_as_null`: PASS.
- `test_last_response_serializes_unknown_contribution_as_null`: PASS.
- `test_chat_unknown_fallback_reports_missing_input_not_zero`: PASS.
- `test_chat_unknown_receipt_keeps_unknown`: PASS.
- `test_chat_ledger_unknown_fallback_preserves_uncertainty`: PASS.
- `test_chat_missing_snapshot_requests_profile`: PASS.

### Persistent regression tests recommended for the owners

Add `test_unknown_contribution_preserves_unknown_across_analysis_views`, parameterized over explicit null and an omitted contribution field in a nonempty snapshot, to an owned `tests/web` file. Intercept synthetic API responses before navigation. Assert Dashboard displays `—` and unknown wording; Portfolio and Reports Investment/Projection show the missing-input reason and withhold SIP/allocation/instructions; Reports Summary shows unavailable rather than zero after its copy fix; Credit and Stocks never claim no spare money. Cover both saved and returned/scenario Credit results. Keep independent checks that explicit zero/positive shortfall still suppress all investment instructions, and a known positive amount does not receive an unknown banner. **Not added/not run** as a persistent browser test.

Add `test_canonical_unknown_contribution_is_not_overridden_by_investment_fallback` for `safeAmount`, using `{available_contribution_paise: null, shortfall_paise: 0}` and `{contribution: {available_monthly_paise: 100}}`; expected null, plus a Dashboard assertion that no numeric investment amount appears. The in-memory equivalent failed above. **Not added/not run** as a persistent test.

Extend the existing API debt/payment test to assert the field is present and null in both run and `/analysis/last` HTTP JSON, and add a no-shortfall observed-ledger case. Current schema-level and cashflow probes establish the contract, but these exact new HTTP assertions were **not added/not run**.

## Scope, commands and handoff to Sol

Read-only discovery used `Get-Location`, `rg --files` (including hidden instruction searches), `rg -n`, `Get-Content` with numbered lines/selected ranges, `Test-Path`, `node --version` (v24.15.0), and `git status --short`. The initial status command exited 0 with user-level git-ignore permission warnings; it did not change git state. Source/spec reads succeeded. Read ancestor `C:/Users/Arghyadeep/CLAUDE.md`, applicable specs (constitution, financial rules, feature 001/007/010, decision register, release gates), implementation progress, and the requested historical browser review. No repository/subdirectory AGENTS/CLAUDE files were found in the checked paths.

Report checks: `git diff --check -- docs/review-nothing-to-invest.md` exited 0, but the report is untracked, so that command alone does not validate its contents. A separate read-only Python `-B -` check of the report passed: UTF-8 readable, all four issue dispositions present, required sections present, balanced code fences and no trailing whitespace (exit 0).

Historical review finding 1 (zero contribution versus immediate SIP) is not assumed still open: current investment rendering withholds the synthetic conflicting instruction, and current backend unknown-capacity guard test passed. That historical browser observation was not rerun against a served bundle here. The present findings are current-source/runtime-probe findings, not a new real-browser audit.

- **Files changed:** `docs/review-nothing-to-invest.md` only. **New persistent tests:** none. Existing tests were neither changed nor weakened.
- **Not run:** `npm run build`, full `pytest tests/web`, a browser session, full backend suite, live providers, deployment or migrations outside isolated test fixtures. This worker is review-only and is not the wave builder/orchestrator.
- **Escalation to Sol:** coordinate frontend owners for `lib.ts`, `analysisShared.tsx`, Dashboard, Portfolio, Reports, Credit and Stocks, plus the test owner. Do not ship a helper-only semantic change; update display eligibility and unknown wording together. RN-03 requires a deliberate canonical-source rule at the frontend boundary; current backend nulls must remain authoritative. No financial-policy change, new authorization, or data migration is requested.
- **Contracts other workers depend on:** `engines/cashflow.py` supplies integer-paise-or-null capacity and separate contribution status/reason; `backend/services/finance_snapshot_service.py` keeps no-shortfall historical-ledger capacity unavailable; `backend/services/analysis_service.py` and `backend/schemas/schemas.py` preserve the snapshot field/null through run and saved-result responses; `engines/advice.py` keeps unknown contribution null and investment instructions withheld; `backend/services/chat_service.py` explains unavailable capacity without inventing zero; `frontend/app/src/views/analysisShared.tsx:92-119` is the existing unknown-banner/amount boundary to reuse and correct. This review changes none of these contracts.
