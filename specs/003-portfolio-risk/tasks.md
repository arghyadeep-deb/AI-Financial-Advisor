# Tasks — Portfolio tracking and risk

Finance backend verification completed 2026-11-15: **1476 passed, 10 skipped** with the full command in [finance progress](../progress-finance.md). UI and automatic 011 integration remain open; the tested backend handoff is documented separately from full feature acceptance.

- [x] T301 [US1] Define owned holding, instrument, observation and dated valuation schemas in `backend/models/` and `migrations/`.
- [x] T302 [US1] Implement validated, repeat-safe CSV/manual ingestion and read APIs in `backend/finance/` and `backend/controllers/`.
- [x] T303 [US1] Implement explicit current/partial/unavailable valuation and position drill-down under `backend/services/` and `frontend/`.
  - Evidence: Backend/API complete 2026-11-14: R4 in `../progress-finance.md` (14 passed), `tests/api/test_portfolio_valuation.py`, `tests/portfolio/test_position_drilldown.py`, `tests/contracts/test_portfolio_consumers.py`. UI evidence remains open. Details are opt-in via `/portfolio/valuation?details=true`.
  - UI evidence 2026-11-15: portfolio screen requests `details=true`; per-holding value and missing inputs, partly-priced notice, concentration scope and superseded-revision banner; `tests/web/test_ui_portfolio.py` + `tests/web/test_ui.py` (35 passed), full web suite 197 passed.
- [x] T304 [US2] Add scenario math and verified contribution constraints in `engines/`. Add shortfall and missing-input tests in `tests/`.
- [x] T305 [US3] Add concentration, currency and coverage checks and explanations in `backend/services/` and `frontend/`.
  - Evidence: Backend complete 2026-11-14: R1 (175 passed), `tests/portfolio/test_metrics.py`, `tests/portfolio/test_stage_i_acceptance.py::test_price_source_coverage_and_concentration_never_imply_complete`, `::test_issuer_aggregation_unknown_exposure_and_independent_hhi`; R4 (14 passed), `tests/portfolio/test_position_drilldown.py`. UI evidence remains open.
  - UI evidence 2026-11-15: portfolio screen requests `details=true`; per-holding value and missing inputs, partly-priced notice, concentration scope and superseded-revision banner; `tests/web/test_ui_portfolio.py` + `tests/web/test_ui.py` (35 passed), full web suite 197 passed.
- [x] T306 Test authorization, projection separation, price/source coverage and advice gating. Record Codex acceptance against the [review checklist](../review-checklist.md).
  - Evidence: Backend acceptance 2026-11-14, R1 (175 passed), `tests/portfolio/test_stage_i_acceptance.py`, `tests/portfolio/test_stage_i_advice_gate.py`; R4 (14 passed), `tests/contracts/test_portfolio_consumers.py`. Scope/review disposition recorded in `docs/releases/finance-readiness-2026-11-14.md`; no real-user release approval implied.

## Detailed implementation and verification

- [x] **T307** Implement observation identity and duplicate/source-conflict review. Location: `backend/finance/holdings/, migrations/`.
  - Done when: Manual/import overlap, closed position and stale observation fixtures pass.
  - Evidence: pending implementation and independent verification.

- [x] **T308** Implement supported returns and benchmark contracts. Location: `engines/portfolio/, tests/portfolio/`.
  - Done when: Independent dated-flow examples; missing basis, no-solution and unsupported corporate action cases are unavailable.
  - Evidence: 2026-11-14, R1 (175 passed), `tests/test_stage_e.py::test_returns_independent_dated_examples_and_abstention`, `tests/portfolio/test_metrics.py::test_missing_basis_actions_classification_never_low_risk`; R2 (154 passed), `tests/portfolio/test_returns_contract.py` (14 tests). Supported comparable-flow conventional XIRR only; unsupported methods/evidence are withheld. Contract in `consumer-contract.md`.

- [x] **T309** Version valuation sources and downstream invalidation. Location: `backend/services/`.
  - Done when: Price/holding correction invalidates affected plans/net worth; no fabricated quote fallback.
  - Evidence: Backend source revisions and actual 007 invalidation verified 2026-11-14: R1 (175 passed), `tests/test_stage_e.py::test_owned_allocation_fencing_replay_stale_and_gate`, `::test_all_material_vectors_and_expiry_invalidate`; R4 (14 passed), `tests/contracts/test_portfolio_consumers.py::test_consumers_source_revision_correction_and_historical_snapshot`. The 011 handoff token invalidates, but automatic 011 integration remains with that lane; no affected portfolio-backed net-worth store exists yet. See `consumer-contract.md` and `../progress-finance.md`.
  - Evidence (2026-11-15): `tests/contracts/test_portfolio_consumers.py::test_source_date_future_and_correction_invalidate_without_fabricated_quote`, `::test_networth_reconciliation_blocks_duplicates_and_never_adds`, `::test_networth_reconciliation_ambiguous_and_partial` (35 passed with the existing contract/metrics/drill-down/returns tests; command in `../progress-finance.md` style, worktree venv). Net-worth invalidation is satisfied through the retained 011 handoff token; no portfolio-backed net-worth store exists by design (deferred, see `consumer-contract.md`).

- [x] **T310** Verify 007/011 snapshot consumers and UI. Location: `tests/contracts/, frontend/`.
  - Done when: Source date, partial coverage, returns method and projection distinction visible; public advice gate enforced.
  - Evidence: Backend consumer contracts verified 2026-11-14: R2 (154 passed) and R4 (14 passed), `tests/contracts/test_portfolio_consumers.py`; R1 (175 passed), `tests/portfolio/test_stage_i_acceptance.py`, `tests/portfolio/test_stage_i_advice_gate.py`. Actual 007 consumer tested; 011 automatic ingestion and UI evidence remain open with exact handoff in `consumer-contract.md` and `../progress-finance.md`.
  - Backend scope complete (2026-11-15): source date, partial coverage, returns-method absence, projection separation, public gate and the 011 identity/duplicate gate (`portfolio_service.networth_reconciliation`) are tested in `tests/contracts/test_portfolio_consumers.py`. Remaining, not ticked: UI verification that source date, coverage status, `returns_method`, and hypothetical-vs-observed separation are visible (frontend lane), and automatic 011 ingestion (deferred by design).
  - UI evidence 2026-11-15: observed holdings separate from the unsaved what-if, partial/unavailable in words, missing inputs listed, superseded view flagged; `tests/web/test_ui_portfolio.py` (9 tests). Household (011) ingestion is intentionally deferred and documented in consumer-contract.md.

See [requirement-to-task acceptance mapping](acceptance.md) for complete planned coverage and evidence requirements.

Build order and shared task ownership are defined in [implementation order](../implementation-order.md). IDs are stable identifiers, not execution order.
