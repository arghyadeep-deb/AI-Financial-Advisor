# Fictional financial scenario contract

Version: `fin-scenario.v1`, 9 November 2026. Rules: `cashflow.v1`,
`guard.v2`, `projection-publication.v1`, owner decisions D04/D05/D06. Synthetic data only.
This document does not approve public recommendations, parameters, providers,
execution, filing or billing. It does not change allocation percentages.

## SOL-BACKEND publication/read contract (FR-01/02/03/05/06/07/13/14)

New analysis results already traverse the shared eligibility guard, including
Summary quick wins/priorities, Optimizer opportunities and emergency prose.
Chat now checks that same rule even with no snapshot/profile. Known zero and
unknown capacity both withhold investment instructions; unknown never enables
advice. Partial snapshots retain independent known flow facts and null balances.

SSE provider chunks are buffered until the complete response passes validation.
Accepted replies retain their original chunk sequence after validation; rejected
replies emit only deterministic safe text. Interrupted streams emit no unchecked
partial text and store no assistant message; the same logical turn is retryable.
The final event/receipt shape and `replace` compatibility flag are retained.

`GET /analysis/last` guards a presentation copy of each selected section using
that section's own stored capacity. Missing/null/malformed historical capacity
is unavailable. A different newest section's positive snapshot cannot authorize
an older section. Current zero/unknown capacity also withholds historical
investment instructions. Snapshot numbers, revisions, stale flags, analysis IDs
and original records remain unchanged; engines are not rerun to invent past facts.
Section `_meta[name].publication` states `checked` or `withheld`, reason,
`guard_version` and `stored_record_unchanged: true`. Unsupported projections and
out-of-scope legacy allocation remain withheld under the existing D05 gate.

All three conversation reads (`/threads/{id}/history`, `/threads/{id}`,
`/chat/history/{id}`) and both idempotent Chat replay transports recheck assistant
prose against current eligibility. Unsafe text becomes an explicit earlier-advice
withheld notice. User messages are unchanged. The additive `publication` object
states `checked` or `withheld`, reason on withdrawal, guard version and unchanged
source-record status. Replay stays `replayed: true` and is `degraded` if withdrawn;
no new turn or provider call is made. `figures_used` and `reply_source` remain the
original historical receipt, not facts/provenance for the new notice. Original
message content/metadata remain stored unchanged; no migration is required.
The same assistant-history guard applies when building subsequent Chat prompts,
so withdrawn earlier instructions do not reenter the model context as advice.

Frontend owners must retain this publication/receipt distinction when reopening
history, use `/profile/status` for first-run routing, and independently gate local
or cached Summary, Optimizer and emergency prose before rendering. No frontend
files or browser/build checks belong to this backend worker.

### SOL-BACKEND executed evidence (9 November 2026)

All commands ran in `ui2`, with `PYTHONUTF8=1`, using
`C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe`.
Pytest flags were `-q -p no:cacheprovider -W ignore --tb=short`. Tests used
fictional accounts, isolated SQLite databases and mocked/disabled providers.

| Selection after `python -m pytest` | Observed result |
|---|---|
| `tests/api/test_backend_publication.py` before implementation | **14 failed, 4 passed**, 19.13s, exit 1 |
| `tests/api/test_backend_publication.py tests/api/test_chat.py` first implementation | **3 failed, 36 passed**, 45.06s, exit 1 |
| `tests/api/test_backend_publication.py tests/api/test_chat.py tests/finance/test_fin_advice_contract.py tests/finance/test_unknown_contribution_boundary.py tests/api/test_profile_contract.py tests/test_ledger_chat_figures.py` | **142 passed**, 90.95s, exit 0 |
| `tests/api/test_backend_publication.py::test_chat_context_withholds_legacy_assistant_instruction_without_rewriting_it` before context guard | **1 failed**, 4.96s, exit 1 |
| `tests/api/test_backend_publication.py tests/api/test_chat.py tests/finance/test_fin_advice_contract.py tests/finance/test_unknown_contribution_boundary.py tests/api/test_profile_contract.py tests/test_ledger_chat_figures.py tests/finance/test_analysis_api.py tests/api/test_tenancy.py::test_users_only_see_their_own_threads_history_and_analysis` | **185 passed**, 153.86s, exit 0; collected before the final context regression/patch |
| `tests/api/test_backend_publication.py tests/api/test_chat.py` after final context patch | **53 passed**, 84.60s, exit 0; all 32 new cases and all 21 existing Chat cases |

The three intermediate failures were a new test incorrectly expecting a no-op
save to increment revision (corrected to change income), and two cases where the
verb matcher classified the noun in the safe notice "Investment capacity is
unavailable" as an investment action. The verb matcher now distinguishes those
nouns; the original hostile-instruction tests remain passing. No existing test
was changed, weakened or deleted.

Exact new functions in `tests/api/test_backend_publication.py`, all passing in
the final run (parameter counts in parentheses):

- `test_profile_status_absent_present_revision_and_owner_isolation` (1)
- `test_new_chat_withholds_ineligible_instruction_before_any_event` (6)
- `test_incomplete_profile_retains_known_flow_and_unknown_balances` (1)
- `test_interrupted_stream_emits_no_unvalidated_partial_text` (1)
- `test_stream_checks_late_overcapacity_amount_before_emitting_positive_profile_chunks` (1)
- `test_chat_context_withholds_legacy_assistant_instruction_without_rewriting_it` (1)
- `test_legacy_chat_all_reads_and_replays_guard_without_mutating_receipt` (3)
- `test_legacy_analysis_guards_every_narrative_using_its_own_snapshot` (12)
- `test_current_ineligibility_withholds_historical_positive_capacity` (3)
- `test_new_analysis_guards_summary_optimizer_and_emergency_narrative` (3)

A / profile status is implemented and API-verified. B / issue 1 / FR-01/02/03
new backend output was already resolved (the three new-analysis cases passed
before changes); historical-read repair is implemented and verified. B /
FR-13/14, C / FR-05 and D / FR-06/07 are implemented and API-verified. Issue 1's
whole frontend acceptance remains partial: no frontend or cached/local-render
fix is claimed. The frontend owners must verify Reports Summary, Optimizer,
emergency prose and reopen/receipt presentation on their current build.

Only these 13 files were edited by this worker (pre-existing shared changes were
preserved): `backend/controllers/profile_controller.py`,
`backend/controllers/chat_controller.py`, `backend/controllers/thread_controller.py`,
`backend/schemas/schemas.py`, `backend/services/chat_service.py`,
`backend/services/analysis_service.py`, `backend/services/finance_snapshot_service.py`,
`backend/services/output_guard.py`, `engines/advice.py`, `engines/cashflow.py`,
`docs/profile-contract.md`, `docs/scenario-contract.md`,
`tests/api/test_backend_publication.py`.

Restricted `git diff --check -- <these 13 paths>` passed, exit 0. A separate
in-memory check of all 13 files (including untracked files) passed Python AST,
trailing-whitespace and merge-marker checks, exit 0. Read-only `rg`,
`Get-Content`, instruction-path probes and `git status --short` were also run;
no applicable AGENTS/CLAUDE file was found in the checked repository/ancestors.

No full suite, `tests/web`, frontend build/browser, live provider, real-data
operation, migration change, public deployment or git mutation was run. No
financial-policy or authorization escalation is needed. Shared architecture
handoff: snapshot balance/reserve fields can be null in incomplete-profile
read views, streaming chunks arrive only after validation, historical receipts
remain original, and publication metadata describes the guarded presentation.
The orchestrator still owns synchronized build/integration acceptance.

## Canonical reproduction for issues 1, 2, 7, 8 and 9

Fictional adult, age 30, salaried, moderate stated risk, long horizon. Monthly
expenses ₹55,000; monthly debt payment explicitly ₹0; savings ₹30,000;
investments explicitly ₹0; outstanding debt explicitly ₹0; credit score unknown.
Card spending is unspecified, hence unknown, independently of debt payment.
Declared balances are estimates, not verified bank or holdings evidence.

| Fact | Income ₹45,000 | Income ₹65,000 |
|---|---:|---:|
| Income, integer paise | 4500000 | 6500000 |
| Expenses, integer paise | 5500000 | 5500000 |
| Signed surplus: income − expenses | −₹10,000 | ₹10,000 |
| Monthly shortfall | ₹10,000 | ₹0 |
| Declared monthly debt payment | ₹0 | ₹0 |
| Savings before any proposed top-up | ₹30,000 | ₹30,000 |
| Six-month emergency target: ₹55,000 × 6 | ₹3,30,000 | ₹3,30,000 |
| Unfunded reserve: target − savings | ₹3,00,000 | ₹3,00,000 |
| Requested reserve funding: ceil(gap / 12) | ₹25,000 | ₹25,000 |
| Affordable reserve funding this month | ₹0 | ₹10,000 |
| Flow capacity after debt and reserve funding | −₹10,000 | ₹0 |
| Remaining 10% cash-flow cushion | ₹0 | ₹0 |
| New eligible investment contribution | ₹0 | ₹0 |
| New SIP rows, stock picks, lump-sum instructions | empty | empty |
| Credit score | unknown (`null`) | unknown (`null`) |
| Retirement target / wealth projections | unavailable (`null`) | unavailable (`null`) |

The snapshot uses integer paise: reserve funding is the minimum of
`ceil(emergency_gap_paise / 12)` and nonnegative cash left after debt payments.
Contribution is `max(0, flow_capacity_paise) * 9 // 10`. This is the existing
profile aggregate estimate. Ledger-based verified investment capacity also
requires the recurring-flow/liquid-cash minimum, unfunded commitments, earmarks,
coverage and freshness required by `specs/financial-rules.md`; this example does
not assert those gates are satisfied. FIN-14's separate ₹4,000 obligation and
₹3,000 reserve example is not substituted for this scenario.

Emergency coverage is exactly `30000 / 55000 = 6 / 11` months, about 0.54545;
the current one-decimal display is **0.5 months**, below the six-month target.
It is never 6.0 months. ₹10,000 is the affordable *proposed* top-up at the higher
income, not evidence of a posted transfer; current savings/gap stay unchanged.
The ₹25,000 requested top-up is unaffordable in both cases. Do not instruct it.
Do not promise the remaining gap will be filled in 12 months at ₹10,000/month.

At ₹45,000 the primary action is to close the ₹10,000 monthly gap. At ₹65,000
the explanation is that the ₹10,000 surplus is fully absorbed by reserve funding.
Neither case may say “start SIP now”, “step up 10% every year”, buy gold/stocks,
or allocate a positive contribution. Dashboard, Portfolio, Reports and Chat use
the same analysis snapshot and current profile revision; changed inputs make
old output stale until a successful refresh. The AI explains these numbers.

## Current output contract

`engines/advice.py::contribution_eligibility` is the shared decision. An explicit
canonical capacity of `null` means unavailable; zero means none. Neither falls
back to surplus. `backend/services/output_guard.py::enforce` applies the decision
recursively to every returned analysis section, including nested tips, and clears
structured investment instructions. Chat calls the same decision through
`narrative_violation`; normal and streamed replies are checked.

Investment output keeps these fields for compatibility:

```json
{
  "monthly_sip_plan": [],
  "total_monthly_investment": 0,
  "stock_recommendations": [],
  "lumpsum_suggestions": [],
  "projected_corpus_5yr": null,
  "projected_corpus_10yr": null,
  "projected_corpus_20yr": null,
  "contribution": {
    "status": "none",
    "available_monthly_paise": 0,
    "available_monthly": 0,
    "basis": "estimate_from_declared_profile"
  }
}
```

The actual contribution also includes a `reason`. If capacity is unavailable,
its status is `unavailable` and both availability values are `null`. Empty
plan/zero total describes no new plan, not a measured capacity of zero.
Paise integers are authoritative. Fractional compatibility amounts from the
guard are exact decimal strings, not binary floats. Format Indian grouping,
e.g. ₹1,18,24,657. Optional missing values display “Not provided”/“Unknown”.

Investment `retirement` and `projection`, and simulation `projection`, expose:

```json
{
  "status": "unavailable",
  "missing_inputs": [
    "retirement_age",
    "retirement_monthly_expenses",
    "inflation_rate",
    "withdrawal_rate",
    "projection_annual_return",
    "projection_assumption_version"
  ],
  "assumptions_version": null,
  "rule_version": "projection-publication.v1",
  "assumption_status": "not_validated"
}
```

The actual object includes an explanation in `reason`. Simulation trajectories
and differences are `null`; goal feasibility is empty. Even complete inputs
yield `gated` until an independently validated current assumption pack and the
separate D05 public-advice eligibility decision exist. A client-supplied version
or model claim cannot validate assumptions. No current pack passes this gate.
Do not render null projections as ₹0 or an empty wealth chart. Numerical
projection methods remain calculation primitives; no defaults from them are
fed to the public investment/simulation agent. Future supported projections
need formula, contribution timing, rounding boundary, source metadata/version,
as-of/expiry, uncertainty and sensitivity explained beside their result.

## Issue 6: asset-class sample scope

D05 explicitly approves cash/debt/equity/gold scenarios, no named products.
There is no spec/brief conflict and no authority to replace crypto with a guessed
percentage in another class. Both reproduction scenarios have **no investable
contribution**, so show the reserve explanation and no positive allocation chart.
Existing `tests/fixtures/allocation/synthetic-v2.json` and the test-only
`backend/finance/allocation_sources.py::synthetic_fixture` have exactly the four
approved categories. That fixture's invented returns/limits are test-only, not a
public demo recommendation pack. Risk guidance no longer permits small crypto
allocations. Public sample percentage selection remains with the allocation
owner and D05 gate, not the frontend or model.

The legacy knowledge-base allocator still contains a very-high-risk
74% equity / 16% debt / 8% gold / 2% crypto configuration (verified directly).
Its configuration is not changed or redistributed. The legacy SIP builder
now refuses a nonzero excluded asset or a cash weight it cannot represent;
publication clears the unsupported allocation, plan and investment instructions
and exposes `allocation_status: {status: "gated", reason,
unsupported_asset_classes: ["crypto"]}`. A zero-capacity result also clears its
allocation map, preventing a chart from implying a funded plan. The allocation
owner must replace the legacy path with the D05 scenario interface if that path
is retained; removing 2% crypto and reallocating it is not authorized here.

## Issues 7 and 8: public calculator and fully funded reserve

Use the dominant label **“Illustrative cash left after bills”**. Show signed
leftover cash separately from **“Verified investment capacity: unavailable”**.
Never call a three-input estimate “Safe to invest”. Beside the result show the
inputs, rule version and formula: income − expenses − separately declared debt
payments. Require an explicit debt-payment value or “none”; blank is unknown.
State whether those payments are already in expenses so they are counted once.
Show the missing evidence beside the result: savings/reserve coverage, recurring
income reliability, current eligible liquid cash, upcoming commitments/earmarks,
missing accounts/days and current suitability/assumptions. Missing evidence is
not an invitation to infer a positive investment capacity.

If retaining the simplified 10% illustration, label it **“Illustrative cash-flow
cushion (10%)”**, show the exact calculation and keep its remainder separate
from verified capacity. The cushion is not an emergency-fund top-up. For the
canonical ₹65,000 case, the three-input leftover is ₹10,000 and a simplified
cushion would be ₹1,000, leaving ₹9,000; those are not the profile rule's result:
the actual reserve funding is ₹10,000 and contribution is ₹0. At ₹45,000 show
the ₹10,000 shortfall, no positive cushion or contribution.

If the later frontend wave retains its separate ₹1,00,000/₹40,000/₹12,000 demo,
it must explicitly supply savings ₹2,40,000 to support a 6.0-month reserve. Then
target ₹2,40,000, gap ₹0, reserve funding ₹0, leftover after debt ₹48,000,
cash-flow cushion ₹4,800 and **profile estimated** contribution ₹43,200 agree.
₹4,800 must not be described as funding an already full emergency reserve.
Verified investment capacity remains unavailable without the evidence above.
No health score, credit score, future return or allocation percentage is implied
by that arithmetic. The FIN canonical reproduction stays the two-income table.

## Issue 9: required optional-value API shape — owner work remains

This section specifies the required API behavior; it is **not yet implemented**
in the profile schema/service, which are outside FIN ownership.

| Input / saved meaning | Request rupee field | DB/revision paise field | Response |
|---|---|---|---|
| blank / not supplied | `null` or omitted | `null` | `null`, display Unknown |
| explicit “none” | `"0.00"` | `0` | `0`, display ₹0 |
| supplied amount | `"1234.56"` | `123456` | exact `123456` paise |

Apply this to `monthly_credit_spend` and optional balances; preserve
`credit_score: null` and `monthly_debt_payment: null`. Required calculation
inputs that are unknown must list missing fields and make the result unavailable
(or return the established `profile_incomplete` 422), not assume zero. Missing
card spend blocks spend/reward estimates, not independent known cash-flow facts.
Use nullable `monthly_credit_spend_paise` in `/profile` alongside the existing
nullable compatibility field. Do not round-trip compatibility floats through
financial calculations. No migration is authorized by this contract.

### Concrete requests to Sol / owners

1. `backend/schemas/schemas.py`: `FinancialProfileRequest.monthly_credit_spend`
   currently defaults to `Decimal("0")` and rejects null. The optional wealth
   fields have the same issue. Accept null/omitted as unknown and expose exact
   nullable card-spend paise in the response.
2. `backend/services/profile_service.py`: remove `or 0` substitutions for
   `credit_spend_paise`/`investments_paise`; avoid requiring optional card spend
   in `needs_reentry`; preserve unknown in revisions and agent mappings. Move
   authoritative money adapters to Decimal/integer paise. The current service
   and `analysis_service.py` feed legacy floats into agents, outside FIN scope.
3. `engines/cashflow.py` and relevant credit engine/agent owner: audit optional
   investments/card spend and missing debt payment end-to-end. The cash-flow
   source currently defaults missing balances with `or 0`; changing it is shared
   snapshot architecture, outside this worker's advice/projection/allocation
   edits. A zero debt balance does not establish zero undeclared card spending.
4. `backend/services/analysis_service.py::get_last` and report/chat-history
   readers: pre-change immutable results are returned without reapplying the
   new publication constraints. Constrain presentation using their stored
   snapshot/version and retain stale/history provenance; do not rewrite records
   or delete data. New analyses already pass through the guard. Replays/history
   need an owner decision on visibly withdrawn obsolete instructions.
5. `frontend/app/src/views/{Landing,Demo}.tsx`, shared allocation chart order and
   tones: current source still includes crypto, “Safe to invest”, and an
   emergency-buffer explanation beside a full reserve. Implement the contract
   in the later frontend wave; no frontend file/build/browser was touched here.
6. `knowledge_base/systematic_rules.json` and the legacy allocation loader:
   coordinate retirement of the obsolete crypto-bearing configuration with the
   D05 scenario owner. FIN withholds its output and does not choose percentages.

Legacy defaulted zeros cannot be retroactively distinguished from explicit
“none”. Do not bulk rewrite them as null; any historical provenance/migration
decision belongs to the owner. No financial policy change is requested.

## FIN evidence log

Resume inspection found prior changes in `engines/advice.py`, investment agent,
investment engine, output guard and `tests/finance/test_fin_advice_contract.py`.
No prior FIN log or `shared-rules.md` was found in the worktree, checked ancestors
or supplied review-output directory. The shared rules in the task were used.
The browser review is historical; current API/source evidence is recorded here.
No browser or full-suite/build result is claimed.

Initial targeted contract run: **2 failed, 33 passed** (summary could not format
null projections; simulation still invented targets). Expanded regressions:
**14 failed, 36 passed** before their fixes. Risk-scope regressions:
**3 failed, 1 passed, 50 deselected** before the fix. All final results and exact
test names follow in the completion evidence below.

Read-only schema probe executed in the isolated test environment: omitted card
spend produced `Decimal('0')`; explicit null was rejected for card spend and all
three wealth fields. Exit 0 means the probe printed the defects, not that issue
9 passed. No database or user profile was changed by that probe.


### Exact new test names

All names below are in `tests/finance/test_fin_advice_contract.py`; parametrization
produces 61 cases. The final run result is recorded below when available.

- `test_reproduction_reserve_and_contribution`
- `test_zero_contribution_suppresses_every_output_source`
- `test_chat_guard_rejects_unaffordable_instructions_without_amount`
- `test_chat_guard_allows_negative_or_conditional_explanation`
- `test_investment_agent_provider_parser_and_model_share_constraints`
- `test_guard_omits_model_projection_and_retirement_target`
- `test_exact_projection_arithmetic_and_explicit_zero_return`
- `test_approved_allocation_fixture_has_only_d05_categories`
- `test_summary_agent_accepts_unknown_projection_and_does_not_invent_targets`
- `test_simulation_agent_does_not_invent_goal_targets_or_return_rates`
- `test_scenario_analysis_saved_results_and_chat_agree`
- `test_negation_or_timing_word_does_not_bypass_zero_capacity`
- `test_chat_rejects_unsupported_projection_even_when_amount_is_allowed`
- `test_complete_projection_inputs_do_not_override_independent_d05_gate`
- `test_investment_agent_does_not_supply_invented_projections_to_model`
- `test_summary_direct_success_and_parser_fallback_obey_capacity`
- `test_unknown_contribution_suppresses_instructions_and_keeps_null_capacity`
- `test_risk_advice_never_implies_permitted_crypto_allocation`
- `test_direct_engine_uses_shared_capacity_including_debt_payment`
- `test_investment_fallback_accepts_exact_decimal_balances`
- `test_exact_scenario_money_uses_indian_grouping`
- `test_unsupported_legacy_crypto_split_is_withheld_without_redistribution`
- `test_zero_capacity_does_not_publish_an_allocation_chart`
- `test_high_capacity_profile_cannot_publish_unsupported_legacy_crypto`

### Existing tests deliberately updated

- `tests/finance/test_analysis_api.py::test_health_only_run_preserves_other_sections_and_projection_is_not_observed`: numerical forecast/illustrative label replaced with null/unavailable under issue 2; every declared-portfolio and per-section history assertion is retained.
- `tests/finance/test_analysis_api.py::test_total_provider_outage_keeps_verified_facts_and_is_not_plain_success`: simulation explicitly has unavailable provenance, since there is no permitted forecast to send to a provider. Other outage, shortfall and fallback assertions remain.
- `tests/api/test_codex_review_regressions.py::test_simulation_never_invests_more_than_the_canonical_contribution`: zero invented-return trajectories replaced by unavailable trajectories and empty goal feasibility. The canonical zero-contribution assertion remains.
- `tests/finance/test_analysis_api.py::test_named_products_are_generic_unless_explicitly_enabled` and `tests/api/test_codex_review_regressions.py::test_standalone_summary_keeps_computed_health_and_investment_figures`: explicitly use high stated risk for an in-scope legacy split. Their former profiles resolve to very_high and now correctly withhold the crypto-bearing plan. All positive-plan, product filtering, affordability, health and summary-consistency assertions remain. The added `test_high_capacity_profile_cannot_publish_unsupported_legacy_crypto` covers the original forbidden profile in model-success and parser-fallback paths.

No existing test was deleted. The ledger rounding changes/tests predated FIN's
resume and were preserved. FIN's additional direct-engine capacity check uses
cashflow.v1 rather than introducing a new contribution policy.

### Commands and observed intermediate results

All pytest commands used the repository interpreter
`C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe`,
`PYTHONUTF8=1`, `-q -p no:cacheprovider -W ignore` (later diagnostics also used
`--tb=short`). Providers/tracing/mail are disabled by `tests/conftest.py` and API
fixtures use isolated temporary SQLite databases through real migrations.

| Pytest selection | Observed result |
|---|---|
| `tests/finance/test_fin_advice_contract.py` before resumed fixes | 2 failed, 33 passed |
| same, after additional failing tests | 14 failed, 36 passed |
| same, after first fixes | 50 passed |
| same `-k risk_advice` before scope fix | 3 failed, 1 passed, 50 deselected |
| `tests/finance tests/test_ledger_sip_rounding.py tests/api/test_codex_review_regressions.py tests/api/test_chat.py` first integration pass | 6 failed, 152 passed |
| contract plus surplus/amount/standalone-summary regressions | 1 failed, 56 passed; rejection provenance was being overwritten |
| preceding four-path integration selection after context fixes | 1 failed, 161 passed; fallback lost the displayed shortfall |
| contract `-k 'direct_engine or exact_decimal_balances or exact_scenario_money'` before fixes | 2 failed, 1 passed, 54 deselected |
| contract plus outage regression and ledger SIP rounding during Decimal refinement | 2 failed, 68 passed; Decimal months were not JSON serializable |
| four-path integration plus D05 register and advice-gate tests before final scope refinement | 184 passed |
| contract plus ledger SIP rounding after guard.v2 version/prompt cleanup | 69 passed |
| contract `-k 'legacy_crypto or allocation_chart'` before publication fix | 2 failed, 57 deselected |
| final six-path selection before updating in-scope positive-plan fixtures | 3 failed, 183 passed; three fixtures resolved to forbidden crypto |
| contract plus named-product/standalone-summary tests after explicit in-scope fixtures | 63 passed |

`git diff --check` restricted to FIN files was run repeatedly: exit 0.
Read-only source/search/schema/allocation probes were also run. One broad
filesystem search for the absent shared rules was interrupted without changing
files. One patch attempt failed its context check before writing and was then
applied with the actual existing fixture amounts. No other worker's changes
were reverted or reformatted. No full pytest suite, `tests/web` suite, build,
public deployment, provider call, commit, push, merge, stash, reset, file deletion
or user-data change was performed by FIN.


### Final verification and status

Final command, run from the worktree root after all code/test changes:

```powershell
$env:PYTHONUTF8='1'; & 'C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe' -m pytest tests/finance tests/test_ledger_sip_rounding.py tests/api/test_codex_review_regressions.py tests/api/test_chat.py tests/allocation/test_d05_register.py tests/portfolio/test_stage_i_advice_gate.py -q -p no:cacheprovider -W ignore --tb=short
```

**188 passed in 80.05 seconds, exit 0**, including all **61 new FIN cases**
(the 24 exact function names above). No tests were skipped in this selection.
Dedicated D04/D06 suites were not run; no tax/household policy or implementation
file was changed. D05 register and public-advice gate tests passed in this run.

| Issue ID from FIN brief | Status | Evidence / remaining work |
|---|---|---|
| 1 | partial | New analyses and direct investment/summary/simulation paths enforce shared eligibility; API, saved-new-analysis and both Chat transports tested. Pre-change immutable analyses and Chat replay/history need owner read-time handling. |
| 2 | partial | New numerical retirement/projection claims withheld; missing inputs and versioned gate exposed; assumption approval cannot be supplied by model/client. Historical stored results need owner handling. |
| 6 | partial | D05 scope confirmed; risk advice corrected; crypto-bearing legacy plans withheld without redistribution. Configuration retirement and public demo/chart edits belong to their owners. |
| 7 | implemented (contract) | Public estimate label, assumptions/missing evidence and separation of leftover from verified capacity specified above; frontend implementation intentionally later. |
| 8 | implemented (contract), verified (reproduction arithmetic) | Six-month target, reserve gap and affordable top-up independently asserted for both incomes; funded-reserve demo variant reconciled without rule changes. |
| 9 | blocked for persistence/API; partial guard coverage | Unknown credit and capacity guarded/tested. Optional card/balance schema defaults/null rejection and mapping coalescing reproduced; concrete out-of-ownership requests above. |

FIN files changed or completed (repo-relative):
`agents/investment_agent.py`, `agents/simulation_agent.py`,
`agents/summary_agent.py`, `engines/advice.py`, `engines/investment_engine.py`,
`engines/risk_engine.py`, `backend/services/output_guard.py`,
`docs/scenario-contract.md`, `tests/finance/test_fin_advice_contract.py`,
`tests/finance/test_analysis_api.py`, `tests/api/test_codex_review_regressions.py`.

Consumer contracts: `engines/advice.py` owns the eligibility and projection
publication decisions; `backend/services/output_guard.py` is guard.v2 and
publishes exact contribution fields/null forecasts; `agents/simulation_agent.py`
returns null trajectories/empty goals without a provider call. This document is
the fictional scenario/public calculator/optional-value API contract for the
next frontend/backend owners. Scope refusals are explicit, not new allocations.

## SOL-W11 money correctness addendum (9 November 2026)

This addendum describes the current `guard.v3` publication contract. Earlier
evidence above remains historical. No D04 tax, D05 allocation percentage or
asset universe, D06 household, reserve, commitment or cash-flow rule changed.

### Publication and exact-money changes

- FR-02B: fresh and cached projection publication uses the existing
  `projection-publication.v1` gate. Positive capacity does not validate a
  projection assumption pack. Both paths withhold legacy trajectories and
  amounts, including `projected_wealth`, and narratives such as "At retirement,
  you will have Rs 1,18,24,657." Summary also exposes `projection.missing_inputs`.
  Withheld fresh simulations have unavailable provenance and degraded status.
  Cached records are read through a presentation copy; stored evidence is unchanged.
- FR-15: `total_monthly_investment`, `total_sip`, `investable`, and summary
  `recommended_sip` preserve unknown as JSON null. An explicit null SIP total
  stays null even when capacity is known zero. Explicit zero and a known computed
  zero remain zero. The unknown-capacity gate does not convert null to zero when
  an allocation is also withheld. Optimizer and Rebalance withhold advice before
  doing calculations or calling a model when the upstream SIP is unknown.
- FR-16: the defensive publication cap parses amounts into integer paise,
  rejecting fractional paise instead of publishing them or silently truncating.
  Uncapped rows and totals conserve paise exactly. A capped split uses largest
  remainders; equal remainders favor earlier input rows. For whole-rupee plans
  and caps the established whole-rupee boundary remains; otherwise the split
  quantum is one paise. Example: three Rs 1.01 rows capped at Rs 1.01 become
  Rs 0.34, Rs 0.34, Rs 0.33. Fractional rupee output uses exact two-place strings;
  whole rupees retain integer compatibility. `sip_rounding_rule` explains this.
  The direct engine's established whole-rupee plan boundary and all percentages
  are unchanged.

### Canonical display strings

Inputs common to both cases: age 30, salaried, moderate risk, long horizon;
expenses ₹55,000; savings ₹30,000; investments ₹0; debt ₹0; debt payment ₹0;
credit Unknown. The ASCII backend formatter emits `Rs `; rupee-symbol display
substitutes `₹` without changing digits or grouping.

| Display | Income ₹45,000 | Income ₹65,000 |
|---|---|---|
| Signed cash left after expenses | -₹10,000 | ₹10,000 |
| Shortfall | ₹10,000 | ₹0 |
| Emergency reserve target | ₹3,30,000 | ₹3,30,000 |
| Emergency reserve gap | ₹3,00,000 | ₹3,00,000 |
| Reserve funding this month | ₹0 | ₹10,000 |
| Eligible monthly contribution / SIP | ₹0 | ₹0 |
| Credit score | Unknown | Unknown |
| Projection / retirement amount | Unavailable; missing inputs listed | Unavailable; missing inputs listed |

Grouping fixture: `Rs 1,18,24,657` / `₹1,18,24,657`. No "start SIP now"
instruction is authorized in either canonical case.

### FR-08 ownership blocker: explicit scenario null

The required contract remains: omitted scenario keys retain saved values;
present keys with null mean unknown; explicit `"0.00"` means user-declared none.
Unknown required inputs must return missing inputs or established
`profile_incomplete` 422, rather than borrow a saved/default amount. Scenario
results must stay scenario results and must not replace current analysis state.

This boundary is **still blocked in SOL-W11**, not marked fixed. The new test
`tests/api/test_projection_gate_wave11.py::test_scenario_explicit_null_payment_stays_unknown_without_mutating_profile[None]`
fails because `is_scenario` is false. Source inspection confirms two separate
handoffs outside this worker's owned files:

1. `backend/services/analysis_service.py::run` drops all explicit null overrides
   except credit score and derives `is_scenario` from the filtered mapping.
2. `backend/services/profile_service.py::profile_money` chooses overrides by
   non-null value rather than key presence, including its separate debt-payment
   adapter. Both must preserve explicit null. The controller already uses
   `model_dump(exclude_unset=True)`, which distinguishes omission from null.

No policy choice or migration is needed for that correction. The responsible
service owner must implement the existing contract. These files were not edited.
The regression remains failing, without skip/xfail or weakened assertions.
The `[0.00]` companion passes. Unknown saved profile inputs and SIP null through
calculation, analysis storage and both new/saved API output are independently tested.

### W11 regression evidence

All Python commands set `PYTHONUTF8=1` and use
`C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe`.
Pytest flags: `-p no:cacheprovider -W ignore --tb=short`; `-q` except the
final targeted `-v` evidence run. Only the two new files and existing
`test_fin_advice_contract.py` / `test_credit_unknown_spend.py` were run. No existing
test file was edited. No full suite or frontend command was run.

| Selection after `-m pytest` | Actual result |
|---|---|
| Both W11 files, before code changes | **10 failed, 5 passed in 6.55s**, exit 1 |
| API cached-simulation test, after adding fresh/cached gate equality and before fixing it | **1 failed in 4.30s**, exit 1 |
| Both W11 files plus the two existing finance files, first implementation | **9 failed, 79 passed in 12.49s**, exit 1; missing formatter import corrected |
| Finance W11 `-k 'allocation_gate or without_snapshot or direct_investment_agent'` before null fixes | **2 failed, 1 passed, 12 deselected in 2.08s**, exit 1 |
| Both W11 files plus existing finance files after formatter/null fixes | **1 failed, 90 passed in 11.49s**, exit 1 |
| Finance W11 `::test_legacy_fresh_simulation_has_unavailable_provenance` before provenance fix | **1 failed in 1.40s**, exit 1 |
| Both W11 files plus existing finance files after provenance fix | **1 failed, 92 passed in 14.08s**, exit 1 |
| Finance W11 `-k advice_consumers` before consumer fixes | **2 failed, 16 deselected in 1.86s**, exit 1; both consumers crashed formatting null SIP |
| Both W11 files plus existing finance files after consumer fixes | **1 failed, 94 passed in 13.13s**, exit 1 |
| Finance W11 `-k null_sip` before explicit null/zero-capacity fix | **3 failed, 2 passed, 16 deselected in 2.08s**, exit 1 |
| Both W11 files plus existing finance files after explicit-null fixes | **1 failed, 97 passed in 13.41s**, exit 1 |
| Finance W11 plus API cached-simulation and stored-null tests, `-v` | **23 passed in 3.81s**, exit 0 |
| Both W11 files plus existing finance files, final `guard.v3` | **1 failed, 97 passed in 12.53s**, exit 1; only the FR-08 ownership blocker |

Final combined command:

```powershell
$env:PYTHONUTF8='1'; & 'C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe' -m pytest tests/finance/test_money_correctness_wave11.py tests/api/test_projection_gate_wave11.py tests/finance/test_fin_advice_contract.py tests/finance/test_credit_unknown_spend.py -q -p no:cacheprovider -W ignore --tb=short
```

Successful targeted command:

```powershell
$env:PYTHONUTF8='1'; & 'C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe' -m pytest tests/finance/test_money_correctness_wave11.py tests/api/test_projection_gate_wave11.py::test_cached_legacy_simulation_uses_fresh_gate_with_positive_capacity tests/api/test_projection_gate_wave11.py::test_unknown_sip_is_null_in_run_storage_and_saved_response -v -p no:cacheprovider -W ignore --tb=short
```

Exact new functions in `tests/finance/test_money_correctness_wave11.py`:

- `test_projection_claim_before_amount_is_withheld_with_positive_capacity` (fresh/cached: 2 pass)
- `test_null_sip_total_stays_unknown_in_fresh_guard` (None/0/1000000 capacity: 3 pass)
- `test_cached_null_sip_stays_unknown_even_with_zero_capacity` (investment/summary: 2 pass)
- `test_unknown_capacity_stays_null_in_direct_investment_publication` (pass)
- `test_allocation_gate_does_not_change_unknown_capacity_to_zero` (pass)
- `test_direct_summary_without_snapshot_keeps_unknown_sip` (pass)
- `test_direct_investment_agent_keeps_unknown_capacity` (pass)
- `test_advice_consumers_withhold_actions_for_unknown_sip` (optimizer/rebalance: 2 pass)
- `test_unknown_capacity_stays_null_in_direct_plan` (pass)
- `test_fractional_rupee_rows_conserve_exact_paise_in_guard` (uncapped/capped: 2 pass)
- `test_fractional_paise_proposal_is_withheld_not_rounded_to_money` (pass)
- `test_reproduction_money_strings_and_reserve_rule` (45000/65000: 2 pass)
- `test_explicit_none_capacity_is_zero` (pass)
- `test_legacy_fresh_simulation_has_unavailable_provenance` (pass)

Exact new functions in `tests/api/test_projection_gate_wave11.py`:

- `test_cached_legacy_simulation_uses_fresh_gate_with_positive_capacity` (pass; stored JSON unchanged)
- `test_scenario_explicit_null_payment_stays_unknown_without_mutating_profile` (`[None]` fails; `[0.00]` passes)
- `test_unknown_sip_is_null_in_run_storage_and_saved_response` (pass; full analysis has no agent errors)

W11 changed only: `engines/advice.py`, `engines/investment_engine.py`,
`agents/investment_agent.py`, `agents/summary_agent.py`, `agents/optimizer_agent.py`,
`agents/rebalance_agent.py`, `backend/services/output_guard.py`, the two new test
files above, and this document. Other work was preserved. No commit, push,
stash, reset, reformat, deletion, frontend edit, policy decision or user-data
operation was performed. Restricted `git diff --check` passed (exit 0).
