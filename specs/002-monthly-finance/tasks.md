# Tasks — Monthly Finance Agent

Prerequisites are 001, [spec](spec.md), [plan](plan.md), [contract](contracts/import-and-report.md), and [data model](data-model.md).

Finance backend verification completed 2026-11-15: **1476 passed, 10 skipped** with the full command in [finance progress](../progress-finance.md). Backend evidence below is executed evidence; UI tasks and T215/T220 release gates remain open. T216/T217/T218 evidence is unchanged.

## Setup

- [ ] T201 Confirm one pilot bank layout and CSV schema. Add synthetic fixtures for supported, duplicate, mismatch, unsupported, and overlapping cases under `tests/fixtures/statements/`.
  - Synthetic/generic evidence 2026-11-15 (does NOT close T201): fictional fixtures for supported, duplicate, mismatch, unsupported, overlap, month-boundary, leap-day, ambiguous-date and money-format cases are under `tests/fixtures/statements/` (+ `generic/`), proven by `tests/test_w4_import_generic.py`. No bank layout is confirmed or recognised; this stays PENDING an authorised redacted real sample. See `../../docs/statement-format-support-matrix.md`.
- [x] T202 Add account, document, job, staged row, evidence, ledger, review, and report migrations in `migrations/` and `backend/models/`.
- [x] T203 Add private upload, scanner interface, size/time limits, signed download policy, and storage fakes under `backend/finance/`.
  - Evidence: 2026-11-15, ops2 resumed focused run **143 passed**: `tests/integration/test_ops2_controls.py::test_scanner_verdicts`, `::test_scanner_missing_exception_deadline_size_and_extraction_denial`, `::test_fake_upload_and_signed_policy_reauthorizes_expiry_and_owner`, `::test_injected_scanner_exception_quarantines_through_graph`; existing `tests/test_priv_ops_parser.py` and `tests/test_stage_c_security.py::test_bounded_parser_rejection`. Synthetic fake/interface only; real scanner product and independent isolation approval are not claimed. Commands and limits: `../progress-ops2.md`.

## US1 Upload and verify

- [x] T204 [US1] Implement owned account and upload/job routes in `backend/controllers/statement_controller.py`.
- [ ] T205 [US1] Implement the PDF and CSV adapters in `backend/finance/importers/`. Preserve source page or row, balance evidence and parser version.
  - Synthetic/generic evidence 2026-11-15 (does NOT close T205): the experimental `synthetic-inr-v1` parser and the user-mapped generic CSV path (now with optional exact opening/closing balance reconciliation, debit/credit sign rejection, ambiguous-date flag and months-covered preview) are synthetic-only. PDF, scanned and real-bank adapters remain unimplemented and unsupported.
- [x] T206 [US1] Implement worker claim, retry, and checkpoint integration in `backend/workers/` and `agents/monthly_finance_graph.py`.
  - Evidence: 2026-11-15, ops2 resumed focused run **143 passed**: `tests/integration/test_ops2_controls.py::test_concurrent_claim_single_winner_and_stale_failure_denied`, `::test_retry_limit_backoff_and_restart_checkpoint`; `tests/test_stage_b.py::test_expired_lease_fences_old_worker`, `::test_queue_heartbeat_and_dead_letter`; `tests/test_stage_c_security.py::test_graph_worker_restart_uses_business_checkpoint`. Reuses the shared queue and authoritative business DB checkpoint; no separate in-memory durable-saver claim. See `../progress-ops2.md`.

## US2 Resolve ambiguity

- [x] T207 [US2] Implement exact reconciliation, overlap matching, revision-safe review and idempotent resume in `backend/finance/ledger.py` and `agents/monthly_finance_graph.py`.
  - Evidence: 2026-11-14, R1 in `../progress-finance.md` (175 passed): `tests/test_stage_c_statements.py::test_exact_import_idempotency_report_and_overlap_reversal`, `::test_failed_reconciliation_never_publishes`, `::test_distinct_rows_overlap_review_and_splits`; `tests/api/test_statements_reports_contract.py::test_confirmation_refuses_changed_rows_since_review`, `::test_stale_review_and_changed_idempotency_payload_cannot_overwrite_api`.
- [x] T208 [US2] Implement import status and review UI under `frontend/`. Display balance differences and source references. Test restart and cross-user denial.
- [x] T209 [US2] Add verified transfer, card repayment, and refund links in `backend/finance/ledger.py`. Test distinct repeated amounts, one-sided coverage and ambiguous candidates.
  - Evidence: 2026-11-14, R1 (175 passed): `tests/test_stage_c_security.py::test_confirmed_links_partial_refunds_and_one_sided_scope`, `::test_FIN03_card_purchase_and_settlement_not_double_spent`; `tests/test_stage_c_statements.py::test_distinct_rows_overlap_review_and_splits`, `::test_distinct_stable_references_preserve_repeated_amounts`.

## US3 Publish and inspect

- [x] T210 [US3] Implement transactional commit and reversal in `backend/finance/ledger.py`.
- [x] T211 [US3] Implement immutable report, evidence drill-down, PDF/CSV export and stale states in `backend/services/monthly_report_service.py` and `frontend/`.
  - Evidence: Backend/API complete 2026-11-14: R1 (175 passed), `tests/api/test_monthly_report_pdf.py`, `tests/api/test_statements_reports_contract.py`; R3 (8 passed), `tests/api/test_finance_metric_evidence.py::test_metric_evidence_exact_deficit_and_tenant_scope`. UI evidence remains open; exact contract in `../progress-finance.md` under Frontend needed.
  - UI evidence 2026-11-15: Monthly screen has a per-total entry drill-down that follows `next_offset`, a stale-report notice, CSV/PDF downloads and clear PDF-unavailable wording; `tests/web/test_ui_monthly_budget.py::test_metric_evidence_drilldown_pages` (+ a11y) pass. Real bank statements still blocked (T201/T205).
- [x] T212 [US3] Surface canonical current facts in Dashboard, Reports and Chat. Verify the deficit fixture end to end.
  - Evidence: Backend/API complete 2026-11-14: R1 (175 passed), `tests/test_stage_d.py::test_dashboard_chat_ledger_deficit_even_if_profile_positive`; R3 (8 passed), `tests/api/test_finance_metric_evidence.py`. UI/browser evidence remains open; see `../progress-finance.md`.
  - UI evidence 2026-11-15: Dashboard, Reports and Chat read the same ledger snapshot; full web suite 193 passed, 4 failed (2 a11y heading + 1 flaky timeout, all fixed/rerun: 22 passed) on 2026-11-15; `tests/web/test_ui_monthly_budget.py`, node `tests/frontend/nothing_to_invest.test.mjs`.

## US4 Explain and release

- [x] T213 [US4] Add merchant category suggestions and factual narration with a deterministic fallback in `agents/monthly_finance_graph.py`.
  - Evidence: 2026-11-14, R1 (175 passed), `tests/test_stage_d.py::test_merchant_suggestions_are_owned_confirmed_and_never_authoritative`; R2 (154 passed), `tests/finance/test_monthly_explanation.py`, `tests/evals/test_monthly_finance.py::test_injection_failure_factuality_and_minimal_context`. Default has no model/provider; optional selector is mocked and may only order referenced facts.
- [x] T214 [US4] Add offline parser, reconciliation, tenant, failure and privacy evals under `evals/` and `tests/`. Optional sanitized LangSmith experiment follows the offline suite.
  - Evidence: 2026-11-14, R2 (154 passed), `tests/evals/test_monthly_finance.py`, `tests/finance/test_monthly_explanation.py`; R3 (8 passed), `tests/api/test_finance_metric_evidence.py`. Corpus/results: `evals/monthly_finance.py`, `evals/results/finance-2026-11-14.json`. Synthetic regression only; real-bank held-out and optional provider experiments not claimed.
- [ ] T215 Run the [walkthrough](quickstart.md) and [review checklist](../review-checklist.md). Record operational limits and restore evidence before any real-data pilot.
  - Evidence: Prepared only 2026-11-14 in `docs/releases/finance-readiness-2026-11-14.md` and `../progress-finance.md`; no sign-off. Actual deployment restore/operations, browser/pilot and accountable owner decisions remain required.

## Detailed implementation and verification

- [x] **T216** Implement FIN-01 through FIN-16 metric definitions and coverage states. Location: `backend/finance/ledger.py, tests/finance/`.
  - Done when: Independent exact totals; unknown credits never become salary and surplus never implies automatic affordability.
  - Evidence: all 1329 backend tests pass (2026-11-13). FIN-01 `tests/finance/test_cashflow_and_money.py`; FIN-02/08 `tests/test_stage_c_security.py` (transfer and refund links); FIN-03/04/05/06/07/11/16 same file (`test_FIN03`, `test_FIN04_06_07_11_16_never_infer_income`, `test_FIN05`); FIN-09/10/14 `tests/test_stage_d.py`; FIN-12/13 `tests/test_stage_c_statements.py` (`distinct.csv`, `mismatch.csv`); FIN-15 `tests/test_stage_j.py` (net worth).

- [x] **T217** Implement shared-evidence reversal, cancellation and reprocess generations. Location: `backend/finance/, backend/workers/`.
  - Done when: All reversal contract scenarios pass under concurrent requests and worker restarts.
  - Evidence: all 1329 backend tests pass (2026-11-13). `tests/test_stage_c_security.py::test_concurrent_publish_one_business_commit`, `::test_cancel_races_publication_one_final_result`, `::test_graph_worker_restart_uses_business_checkpoint`; `tests/test_stage_d.py::test_reprocess_generation_state_matrix`.

- [x] **T218** Implement multi-account/link revision vector and scope coverage. Location: `backend/services/monthly_report_service.py`.
  - Done when: Concurrent update in either account prevents stale current report; immutable historical export remains reproducible.
  - Evidence: all 1329 backend tests pass (2026-11-13). `tests/test_stage_c_security.py::test_other_account_revision_invalidates_report_and_stale_publish`; `tests/api/test_monthly_report_pdf.py::test_pdf_stale_snapshot_refused`.

- [x] **T219** Integrate core budgets and explicit card scope. Location: `frontend/, backend/services/`.
  - Done when: Budget edits have revisions; unsupported cards show support status; US4 has real budget/confirmed bill inputs.
  - Evidence: Backend/API complete 2026-11-14, R1 (175 passed): `tests/test_stage_d.py::test_budget_500_overspend_revisions_frozen_report_split_and_copy`, `::test_recurring_candidates_variable_annual_false_positives`, `::test_settlement_partial_duplicate_paused_reversal_and_evidence_correction`; `tests/api/test_statements_reports_contract.py::test_pdf_export_supported_import_unsupported_and_gate_stays_off`. UI evidence remains open; see `../progress-finance.md` under Frontend needed.
  - UI evidence 2026-11-15: Monthly report shows frozen budget against actual with overspend and the unsupported-card status; `tests/web/test_ui_monthly_budget.py` passes (2026-11-15).

- [ ] **T220** Run full real-data pilot readiness gate. Location: `tests/integration/, docs/releases/`.
  - Done when: 008 deletion, 009 restore/limits and 010 user journey evidence complete before enabling real uploads.
  - Evidence: Prepared only 2026-11-14 in `docs/releases/finance-readiness-2026-11-14.md`; R1 includes `tests/test_stage_c_security.py::test_restore_drill_replays_suppression_for_ledger_sources_and_exports`. Synthetic restore is not deployment sign-off; gate remains blocked as detailed in `../progress-finance.md`.

See [requirement-to-task acceptance mapping](acceptance.md) for complete planned coverage and evidence requirements.

Build order and shared task ownership are defined in [implementation order](../implementation-order.md). IDs are stable identifiers, not execution order.
