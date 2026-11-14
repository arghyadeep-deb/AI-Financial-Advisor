# Research lane progress — 2026-11-15

Branch `codex/research`; base `d16a7b111ce2320d54cbeae07d071d0c0e7034f5`.
Scope: feature 012, T1201–T1206, backend/API/engines/agents/offline fixtures only.
Read the shared implementation order, finance rules, release gates, review
checklist, evaluation/architecture/constitution/agent contracts, feature 012
spec/plan/tasks/acceptance and the three prior lane progress files. Reused the
existing registry, public education service/API and tests; no duplicate store,
auth, finance snapshot or advice engine. No frontend edit, browser suite, network
call, real source/provider, personal data, credential, billing or deployment.

## Task evidence

Counts below overlap; use run totals rather than adding per-task references.
Every checked task is complete only in the requested synthetic/backend scope.
No human editorial/licence approval or public release is implied. New contracts
and precise API examples are in `012-knowledge-research/contracts.md`.

| Task | Status / changed or reused files | Executed tests (2026-11-15) |
|---|---|---|
| T1201 / FR01, FR06 | Backend complete. `backend/knowledge/registry.py`: explicit permitted/unreviewed/prohibited licence status, absent status defaults unreviewed; retain approval/reviewer/hash/dates/version/allowlisted-host and immutable owner. `knowledge_base/education/sample-v1.json` declares synthetic sample permissions only. No real-source ingestion endpoint. | Original `tests/knowledge/test_registry.py` and `test_public_education.py` (43 tests together) pass. New `test_research_contract.py::test_licence_status_denies_both_indexes_and_legacy_metadata` (2 cases); `::test_scoped_claim_requires_entailment_and_rechecks_correction`; `::test_retrieval_requires_authenticated_owner` (5). All included in final focused run B (283). |
| T1202 / FR02 | Backend complete. `rag/grounded.py` reuses the registry; `backend/knowledge/education.py` now withholds unsupported scoped claims. Exact-text entailment, current source resolution, topic and owner checks; dates/hash/version on citations. Reuse public `education_service.py` rather than introducing a second public pipeline. | New scoped claim/correction test above; existing `test_public_education.py::test_correction_withdrawal_and_expiry_revalidate_citation`, `::test_conflict_irrelevant_citation_and_private_versions_fail_closed`, `::test_api_private_source_same_404_as_missing_even_for_owner`; new 48 eval cases plus inventory. Run B passes. |
| T1203 / FR03 | Backend complete; UI handoff below. `agents/research_education.py` exposes fixed glossary topics only, no tools or mutations; all other intents refused. Existing authenticated public API rejects extra action/owner/index/question fields; report gate hard false. Reuse existing chat guards. | `test_research_contract.py::test_education_agent_refuses_non_allowlisted_intents` (8); existing `test_public_education.py::test_api_source_resolution_no_mutations_network_or_payload_telemetry`; new `test_research_api.py::test_scenario_api_exact_read_only_retry_and_publication_gate`; existing `tests/portfolio/test_stage_i_advice_gate.py` (2: profile absent/present; normal/streaming chat). All pass in B; network calls forbidden in API tests, DB counts unchanged. |
| T1204 / FR04 | Fake-only complete. New `backend/integrations/market_data/{__init__,fake}.py`: strict signed integer paise, instrument/exchange/currency/period/basis/units/restatement/data dates, source-version/hash/date labels. Exact canonical observation must be entailed by current authorized source. No live implementation or endpoint. | `test_research_contract.py::test_fake_provider_signed_exact_money_source_dates_and_missing`, `::test_fake_provider_mismatch_never_matches_or_rates_low` (7), `::test_invalid_provider_contract` (9), `::test_fake_provider_source_authorization_and_entailment` (5), `::test_fake_provider_freshness_and_withdrawal` (2). Passed in B. Negative earnings retained; missing, stale, mismatched, unavailable and private evidence never become zero or low risk. |
| T1205 / FR05 | Backend complete for defined annual assumptions. New `engines/research/__init__.py`, `backend/schemas/research.py`, `backend/controllers/research_controller.py`; legacy `backend/knowledge/research.py::discounted_scenario` delegates to bounded Decimal engine. Exact ratio, finite DCF and annual coupon bond; typed read-only stateless scenarios and hard-gated reports. No yield solver, terminal value, target price or durable report advertised. | `test_research_contract.py::test_independent_ratio_dcf_and_bond_goldens`, invalid-rate (6), invalid/oversized-cashflow (5) and incompatible-fact-context (8) cases; original hand-calculated ratio/DCF test; all 24 `test_research_api.py` cases (including exact decimal strings, null/zero distinction, retry, two users, no persistence, extra/mismatched fields, payment aggregate bound). Passed in B. |
| T1206 / FR02, FR06 | Offline evaluation complete; public research release CLOSED. `evals/research/held-out-v1.json`, `runner.py`, `README.md`, `tests/knowledge/test_research_evaluation.py`. 48 frozen synthetic cases, four topics × 12 families; 8 supported claims / 40 abstentions / zero unsupported published claims in these cases. No model or semantic-retrieval quality claim. | New evaluation file: 49 passing tests (48 cases and category inventory), within A and B. Existing 18 synthetic cases also pass. Expiry, irrelevance, injection, conflict, private corpus, licence denial, correction and withdrawal included. Human/blind release acceptance remains blocked below. |

Existing test assertions were not deleted or weakened. The one changed old test
line in `tests/knowledge/test_registry.py` declares its synthetic fixture's
explicit licence permission; all previous negative cases remain intact.

## Test runs

All commands used the specified worktree venv, Windows PowerShell and synthetic
inputs. API tests use per-test isolated SQLite databases via real migrations;
non-API registry/provider/engine/eval tests are pure in-memory functions. Model,
mail, tracing and external settings are disabled/faked by `tests/conftest.py`.
No network or PostgreSQL target was configured. No `tests/web` execution.

Initial existing knowledge verification after registry/scoped fixes:

```
..\..\.venv\Scripts\python.exe -m pytest tests/knowledge -q -p no:warnings -p no:cacheprovider
```

**43 passed in 5.66s**. After adding contract tests: first collection failed
because pytest reserves the parameter name `request` (one collection error,
no tests executed); renamed it `intent`. Rerun: **103 passed in 6.91s**.

Run A:

```
..\..\.venv\Scripts\python.exe -m pytest tests/knowledge tests/portfolio/test_stage_i_advice_gate.py -q -p no:warnings -p no:cacheprovider
```

**177 passed in 44.63s**. Includes new evaluations and API tests before the final
aggregate-payment-bound case. These are the first execution results for the
frozen 48-case fixture; no prompt/model tuning or implementation adjustment was
made from those results. Cases become regression after this use.

First full-backend attempt was interrupted at 4% after allocation tests failed.
The stricter fail-closed licence default correctly withheld allocation's existing
synthetic sources, which lacked explicit status. Diagnostic:

```
..\..\.venv\Scripts\python.exe -m pytest tests --ignore=tests/web -x -q -p no:warnings -p no:cacheprovider
```

**1 failed in 2.37s** at
`tests/allocation/test_allocation.py::test_independent_cash_cost_stress_goldens`:
expected feasible, got insufficient_data. Fixed with one constructor-line
compatibility edit to the test-only fixture in
`backend/finance/allocation_sources.py`, declaring `licence_status="permitted"`.
No production registry or allocation policy was changed. Also reviewed and
validated the bond aggregate payment bound so valid-shaped oversized requests
produce 422, not an engine exception.

Run B (final focused code):

```
..\..\.venv\Scripts\python.exe -m pytest tests/knowledge tests/allocation tests/portfolio/test_stage_i_advice_gate.py -q -p no:warnings -p no:cacheprovider
```

**283 passed in 64.33s**. Components: 43 original knowledge tests, 60 new contract
tests, 24 new scenario API tests, 49 new eval tests, 105 existing allocation tests,
2 existing chat advice-gate tests. Log: `evals/research/targeted-2026-11-15.txt`.

Resume run C (unchanged implementation, 2026-11-15): repeated run B's exact
command after reviewing the preserved code and task criteria. **283 passed in
60.99s (0:01:00)**, process exit code **0**. Log:
`evals/research/resume-targeted-2026-11-15.txt`. This re-executes every task's
focused evidence, including source authorization, undefined values, independent
arithmetic, offline evaluation, API boundaries and allocation compatibility.
Branch/base and all three fixture hashes above were verified unchanged on resume.
No implementation/test changes or deletions were needed during resume review.

Required final full backend run:

```
..\..\.venv\Scripts\python.exe -m pytest tests --ignore=tests/web -q -p no:warnings -p no:cacheprovider
```

**Resume verification running; final result to be recorded before handoff.** The
previous process stopped after progress output at 8%, with no final summary;
that partial log was replaced by this fresh complete-run attempt. Log:
`evals/research/full-backend-2026-11-15.txt`. No full-suite pass claimed yet.

Fixture SHA-256 (raw checked-in bytes):

| File | SHA-256 |
|---|---|
| `evals/research/held-out-v1.json` | `59E833F92C106E55725886600F0768501DF49C98E641C86FF924F965CEBDFF50` |
| `evals/research/synthetic_cases.json` (unchanged) | `4A31397D5EA52B131213EA137311EF3928A71C50E73434E56C6FCCEE591F79F3` |
| `knowledge_base/education/sample-v1.json` | `AD0954ABF8DCB43FEB58780550F1C5648467A15B1DFF3369FAF17827DB6A9E79` |

## Frontend needed

No frontend edited or browser verification claimed. Implementers should use the
exact typed contract/examples in `012-knowledge-research/contracts.md`.

- **T1203 education:** authenticated `GET /education/topics`, `POST
  /education/answers` `{topic:"emi"|"budget"|"risk"|"tax_documents"}`, and source
  `resolve_path` GET. Display text only for complete results; retain explicit
  unavailable/conflicting/expired/not_yet_current labels, as_of, source dates,
  title, licence and sample_only. Sources with expired or conflicting evidence
  cannot support current claims. Re-resolve citations; do not render a saved
  stale excerpt as current. Do not attach a personal recommendation or action.
- **T1204 instrument research:** no public observation endpoint or live provider.
  Do not display real quotes, issuer ratings or imply a feed exists. Fake
  observations have exact context/source/data dates, nullable signed paise and
  null risk_rating; see Python contract. A future approved API needs separate
  source/vendor/licence and release work, not a client-selected provider.
- **T1205 scenarios:** authenticated `POST /research/scenarios` with explicit
  common as_of/currency INR/units paise/basis/period dates plus discriminated
  ratio, dcf or bond inputs. Rates are decimal strings; money integer paise or
  explicit null. Response has status, exact decimal strings or null, full inputs,
  source user_assumptions, as_of, kind assumption_scenario, rule_version,
  limitations, and false advice/publication flags. Show all assumptions before
  calculation and visibly distinguish the answer from observed value. On
  unavailable show the reason, never a zero placeholder; respect 401/422.
  Annual end-of-period timing, no terminal value/target-price/default assumption
  must remain visible. See contract for concrete request examples.
- **T1206 reports:** authenticated `GET /research/reports` is always status gated,
  flags false, with reason. Show unavailable/review-needed state. No buy/sell,
  guarantee, named-security recommendation, execution or publication control.

## Blocked

- **Real sources / T1201 distribution:** need named owner/editor, approved real
  educational documents and authoritative URLs, licence/distribution permission,
  effective/expiry policy, version/correction review and human sign-off. Synthetic
  repository samples are not real publisher approval and production stays empty.
- **Real instruments / T1204:** need a licensed vendor contract covering exact
  instrument identity, exchange, currency/precision, reporting units/period,
  statement basis/restatement, price-date/freshness, redistribution and retention;
  permitted use, incident owner and provider sandbox evidence. No vendor selected,
  no live market data or invented substitute.
- **Public research / T1206 / G4 D11 D12:** human editorial/applicability/legal
  review, independently labelled fresh blind release evaluation and authorized
  licensed evidence are absent. The gate remains closed irrespective of flags.
  No independent human or model-quality sign-off fabricated. New fixtures were
  frozen before first run but authored by the implementation agent; exact-text
  grounding does not measure natural-language entailment beyond curated claims.
- **UI:** frontend implementation/keyboard/mobile/accessibility and observed
  education/scenario comprehension are outside this lane and unverified. Backend
  completion does not certify UI acceptance or a real-user release.
- **Commits:** user round-2 rule forbids attempting `git commit` because metadata
  is outside the sandbox. No add/commit/push attempted. Changes remain unstaged
  for the owner's committing worker. No commit ID for this implementation.

## Ownership and recovery

Migration range 0270–0279 unused: source catalogs and provider observations are
immutable in-memory fixtures, scenarios are stateless and reports gated. No new
customer data store to export/purge and no downgrade that could destroy evidence.
Rollback by disabling the route include and swapping to an empty registry;
withdrawn/expired source references remain denied. Do not cache old registries
across catalog deployment. Real persisted/private research is not advertised.

Two unavoidable one-line shared-file changes: research router include in
`backend/main.py`; explicit licence permission on the test-only synthetic source
constructor in `backend/finance/allocation_sources.py`. No other lane's task,
progress, migration, implementation or frontend file edited. Shared
`specs/implementation-progress.md` untouched. Any incidental legacy
`evals/results/latest.json` revision rewrite will be restored after tests.
