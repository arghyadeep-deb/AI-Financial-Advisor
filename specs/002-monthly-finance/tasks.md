# Tasks — Monthly Finance Agent

Prerequisites are 001, [spec](spec.md), [plan](plan.md), [contract](contracts/import-and-report.md), and [data model](data-model.md).

## Setup

- [ ] T201 Confirm one pilot bank layout and CSV schema. Add synthetic fixtures for supported, duplicate, mismatch, unsupported, and overlapping cases under `tests/fixtures/statements/`.
- [x] T202 Add account, document, job, staged row, evidence, ledger, review, and report migrations in `migrations/` and `backend/models/`.
- [ ] T203 Add private upload, scanner interface, size/time limits, signed download policy, and storage fakes under `backend/finance/`.

## US1 Upload and verify

- [x] T204 [US1] Implement owned account and upload/job routes in `backend/controllers/statement_controller.py`.
- [ ] T205 [US1] Implement the PDF and CSV adapters in `backend/finance/importers/`. Preserve source page or row, balance evidence and parser version.
- [ ] T206 [US1] Implement worker claim, retry, and checkpoint integration in `backend/workers/` and `agents/monthly_finance_graph.py`.

## US2 Resolve ambiguity

- [ ] T207 [US2] Implement exact reconciliation, overlap matching, revision-safe review and idempotent resume in `backend/finance/ledger.py` and `agents/monthly_finance_graph.py`.
- [x] T208 [US2] Implement import status and review UI under `frontend/`. Display balance differences and source references. Test restart and cross-user denial.
- [ ] T209 [US2] Add verified transfer, card repayment, and refund links in `backend/finance/ledger.py`. Test distinct repeated amounts, one-sided coverage and ambiguous candidates.

## US3 Publish and inspect

- [x] T210 [US3] Implement transactional commit and reversal in `backend/finance/ledger.py`.
- [ ] T211 [US3] Implement immutable report, evidence drill-down, PDF/CSV export and stale states in `backend/services/monthly_report_service.py` and `frontend/`.
- [ ] T212 [US3] Surface canonical current facts in Dashboard, Reports and Chat. Verify the deficit fixture end to end.

## US4 Explain and release

- [ ] T213 [US4] Add merchant category suggestions and factual narration with a deterministic fallback in `agents/monthly_finance_graph.py`.
- [ ] T214 [US4] Add offline parser, reconciliation, tenant, failure and privacy evals under `evals/` and `tests/`. Optional sanitized LangSmith experiment follows the offline suite.
- [ ] T215 Run the [walkthrough](quickstart.md) and [review checklist](../review-checklist.md). Record operational limits and restore evidence before any real-data pilot.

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

- [ ] **T219** Integrate core budgets and explicit card scope. Location: `frontend/, backend/services/`.
  - Done when: Budget edits have revisions; unsupported cards show support status; US4 has real budget/confirmed bill inputs.
  - Evidence: pending implementation and independent verification.

- [ ] **T220** Run full real-data pilot readiness gate. Location: `tests/integration/, docs/releases/`.
  - Done when: 008 deletion, 009 restore/limits and 010 user journey evidence complete before enabling real uploads.
  - Evidence: pending implementation and independent verification.

See [requirement-to-task acceptance mapping](acceptance.md) for complete planned coverage and evidence requirements.

Build order and shared task ownership are defined in [implementation order](../implementation-order.md). IDs are stable identifiers, not execution order.
