# Finance readiness evidence preparation — 2026-11-14

Disposition: **prepared, not approved**. T215 and T220 remain open. No real-data pilot, live provider, licensed quote source, browser acceptance, legal review or human sign-off was performed. Only synthetic local inputs were used. No frontend files were changed.

Final backend regression completed 2026-11-15: **1476 passed, 10 skipped in 847.44s (0:14:07)**. The skips are eight explicitly public route cases and two opt-in PostgreSQL checks. Exact command, earlier findings/failures, fixes and commit-permission blocker are preserved in `specs/progress-finance.md`. This result is backend evidence, not release approval.

## Reproducible backend evidence

Worktree branch: `codex/finance`. Implementation commits and final full-suite result are recorded in `specs/progress-finance.md`. Each test uses the repository's isolated SQLite databases and fake storage/providers; this is not PostgreSQL operational evidence.

Command prefix for every pytest invocation:

`..\..\.venv\Scripts\python.exe -m pytest`

Command suffix:

`-q -p no:warnings -p no:cacheprovider`

| Walkthrough / review requirement | Executed test evidence |
|---|---|
| Duplicate upload, overlap, exact mismatch, reviewed revision | `tests/api/test_statements_reports_contract.py::test_duplicate_and_overlapping_imports_never_double_count_api`, `::test_confirmation_refuses_changed_rows_since_review`, `::test_mismatched_source_explicitly_blocks_confirmation_api` |
| Deficit across dashboard, analysis, chat and ledger report | `tests/test_stage_d.py::test_dashboard_chat_ledger_deficit_even_if_profile_positive`; `tests/api/test_finance_metric_evidence.py::test_metric_evidence_exact_deficit_and_tenant_scope` |
| Owned immutable report and CSV/PDF totals | `tests/api/test_monthly_report_pdf.py::test_pdf_header_and_csv_totals_match_frozen_snapshot`; `tests/api/test_statements_reports_contract.py::test_split_correction_updates_totals_categories_and_export_preserves_history` |
| Ownership, denial and private download | `tests/test_stage_c_security.py::test_private_export_expiry_and_wrong_owner`; `tests/api/test_monthly_report_pdf.py::test_pdf_foreign_owner_gets_same_404_as_missing` |
| Provider failure and private model context | `tests/evals/test_monthly_finance.py::test_injection_failure_factuality_and_minimal_context`; `tests/finance/test_monthly_explanation.py::test_owned_narrative_fallback_stale_and_frozen_export` |
| Restart, cancellation and shared evidence | Existing T217 evidence remains authoritative; full backend suite includes it. No second workflow implementation was introduced. |
| Account/budget edits make old facts stale | `tests/test_stage_d.py::test_budget_500_overspend_revisions_frozen_report_split_and_copy`; existing T218 vector tests |
| Synthetic restore and deletion suppression | `tests/test_stage_c_security.py::test_restore_drill_replays_suppression_for_ledger_sources_and_exports`; full suite also exercises 008/009 fakes |
| Portfolio source coverage, advice gate, projection separation | `tests/portfolio/test_stage_i_acceptance.py`, `tests/portfolio/test_stage_i_advice_gate.py`, `tests/contracts/test_portfolio_consumers.py` |

## Configured limits, not production benchmarks

Defaults in `backend/core/config.py`: statement bytes 1,048,576; rows 10,000; parser timeout 5 seconds; source retention 30 days. Runtime support is returned by authenticated `GET /statement-formats`; deployments can configure different validated values. PDF **import** and OCR are unsupported. PDF **report export** is supported for current finalized snapshots. Only synthetic debit accounts are supported; canonical card settlement tests do not establish a card-statement adapter. Synthetic text scanning is not an antivirus approval. The synthetic feature defaults off and is prohibited in production-like environments.

These settings have unit/integration limit tests; their existence does not ratify throughput, latency, cost, retention or scanner suitability. No new performance numbers are claimed.

## Backend review findings and disposition

- **Resolved, correctness:** `backend/services/portfolio_service.py::valuation_data` previously let an explicitly incomplete inventory expose a complete total and absolute gain. It now retains the priced subtotal but withholds the complete total/gain/HHI. `tests/contracts/test_portfolio_consumers.py::test_partial_inputs_never_become_complete_consumer_total` covers incomplete inventory, missing price and expired price, with independent unavailable-value assertions.
- **Resolved, API capability:** `backend/controllers/statement_controller.py::formats` previously advertised PDF reports as unavailable despite a functioning owned renderer. It now lists CSV/PDF and the current-finalized-snapshot limitation. The existing API acceptance test's obsolete unavailable assertion was replaced with the accurate positive capability assertion; its successful-renderer, unsupported-import and disabled-import-gate checks are retained.
- **Resolved during validation, compatibility:** adding richer valuation metadata initially broke four exact-response contract cases. `backend/controllers/portfolio_controller.py::valuation` now exposes those fields only with `details=true`; the existing four golden tests were preserved and passed in R4. A new test verifies the opt-in response and authorization. The interrupted first full run and subsequent final run are recorded in the progress file.
- **Resolved during validation, scenario adapter:** a completed full run found that unconditional snapshot-ID lookup broke the existing revision/data-only scenario adapter. Metadata lookup now occurs only in the explicit detail path. The unchanged scenario test and 14 related API/consumer checks passed in R5; a fresh full run follows the fix. Its earlier failure remains recorded in the progress file.
- **Open integration:** no portfolio-backed 011 household book is automatically created by this lane. Its owner must reconcile identities/shares and retain/recheck the tested handoff token. No duplicate manual/imported balance or future scenario is inserted into observed net worth.

Backend review accepts only the tested synthetic/API scope. Frontend, operational deployment, data licensing and human release acceptance remain outside this disposition. Full requirement/test commands and results: `specs/progress-finance.md`; regression document hashes and case counts: `evals/results/finance-2026-11-14.json`.

## Remaining release inputs

- Owner-selected bank, account type and exact real/sanitized layout (D01); independent format fixtures and support matrix for T201/T203/T205.
- Approved deployment/storage/scanner configuration and real isolated PostgreSQL worker/parser/recovery evidence (D02).
- Approved source/export/backup retention and deletion policy (D03); actual backup restore drill and suppression for the selected deployment.
- Ratified load/cost/queue targets and measured selected-release operational results (D07), named recovery/incident owners.
- Frontend owner evidence for fresh two-account upload/review/report journeys, keyboard/mobile/accessibility, novice pilot and stale/partial/error states. `tests/web` was intentionally not run.
- Held-out layout/merchant families reviewed independently. This change adds regression cases, not a claim of held-out category precision or live-model quality. Categorization stays review-only.
- Relevant privacy/legal scope review and accountable human release decision. This document does not supply sign-off.

Recovery preparation: disable new synthetic imports via their existing feature flag; preserve immutable revisions; use existing explicit reversal/reprocessing services rather than changing historical money. No migration or database rollback is needed for this change. Deployment-specific backup/recovery procedures still require the operational owner.
