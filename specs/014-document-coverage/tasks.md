# Tasks — Document coverage, OCR and transaction corrections

**Planning backlog only.** Build prerequisites and pilot subsets follow [implementation order](../implementation-order.md). Read [spec](spec.md) and [plan](plan.md). Use dependency stages, not numerical task order. A task may cover several requirements; the implementation handoff must complete the requirement-to-test matrix for all requirements.

- [x] **T1401** Create format registry and support UI. Location: `backend/finance/importers/ and frontend/`. Requirements: F014-FR01.
  - Done when: Supported versus unsupported/scanned/protected states are explicit.
  - Evidence: implementation revision, automated results and applicable browser/operational record; currently pending.

- [x] **T1402** Implement isolated parser/scanner runtime. Location: `backend/workers/ and deployment/`. Requirements: F014-FR02.
  - Done when: Oversize, malicious, timeout and unavailable-scanner cases cannot reach publication.
  - Evidence: 2026-11-14; `tests/test_priv_ops_parser.py::test_real_child_denies_network_processes_and_enforces_limits`, all six `test_rejected_runtime_cannot_stage_or_publish` cases, `test_child_still_parses_exact_fixture` (B: 14 passed including privacy tests); existing `tests/test_stage_c_security.py::test_bounded_parser_rejection`, `test_parser_row_byte_timeout_and_scanner_caps` (A: 157 passed). Fake scanner and bounded synthetic process only; reviewed OS isolation/real scanner remain real-data release gates. Policy: `../../deployment/parser-policy.json`; evidence: `../progress-priv-ops.md`.

- [x] **T1403** Implement manual cash and split API. Location: `backend/finance/ledger.py and backend/controllers/`. Requirements: F014-FR05.
  - Done when: Paise conserved; later bank import match and cash withdrawal do not double count.
  - Evidence: implementation revision, automated results and applicable browser/operational record; currently pending.

- [ ] **T1404** Add one additional approved adapter. Location: `backend/finance/importers/ and tests/fixtures/`. Requirements: F014-FR01, F014-FR06.
  - Done when: Held-out files pass exact fields and reconciliation; support matrix records actual scope.
  - Evidence: implementation revision, automated results and applicable browser/operational record; currently pending.
  - Synthetic/generic scope 2026-11-15 (task stays OPEN, no adapter approved): generic mapped CSV and format matrix in `docs/statement-format-support-matrix.md`; `tests/test_w4_import_generic.py`. No held-out real file exists.

- [ ] **T1405** Implement optional protected/OCR path. Location: `backend/finance/importers/`. Requirements: F014-FR03, F014-FR04.
  - Done when: No password persistence; low-confidence critical field pauses; external OCR disabled without appropriate data-sharing choice.
  - Evidence: implementation revision, automated results and applicable browser/operational record; currently pending.

- [x] **T1406** Verify adapter regression/reprocess. Location: `evals/importers/ and tests/integration/`. Requirements: F014-FR06.
  - Done when: Parser rollback, drift quarantine, restart and unchanged old snapshot tests pass.
  - Evidence: implementation revision, automated results and applicable browser/operational record; currently pending.

See [requirement-to-task acceptance mapping](acceptance.md) for complete planned coverage and evidence requirements.
