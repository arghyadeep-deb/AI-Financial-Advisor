# Tasks — Tax preparation agent

- [ ] T401 Define the exact supported period, regime, taxpayer scope, documents and official-reference examples under `engines/tax/` and `tests/fixtures/tax/`.
  - Blocked 2026-11-15: owner D04 choice and official rule entry/qualified review required. Synthetic SAMPLE-0001 is a fixture, not a supported official period; see `../progress-tax.md`.
- [x] T402 [US1] Add case, period, source fields and revision storage in `backend/models/` and `migrations/`.
- [ ] T403 [US1] Add owned parser and field-evidence review under `backend/finance/tax/` and `frontend/`.
  - [x] Backend synthetic JSON parser and retained field-evidence review; official document layouts and frontend remain open.
    - Evidence: 2026-11-15, `tests/tax/test_rule_pack_framework.py::test_owned_parser_review_export_refresh_and_revision`, `::test_parser_preserves_source_values_hash_and_ignores_no_instructions`, `::test_parser_refuses_malformed_oversize_injection_and_duplicate_keys`, `::test_parser_refuses_unsupported_layout_period_and_ambiguous_money`; focused run 234 passed.
- [x] T404 [US2] Implement versioned computation and unsupported-case checks under `engines/tax/`.
  - Evidence: 2026-11-15, SYNTHETIC framework only as explicitly scoped for this lane: `tests/tax/test_rule_pack_framework.py::test_independent_synthetic_boundaries`, `::test_synthetic_unsupported_has_reason_and_no_amount`, `::test_pack_schema_refuses_approval_and_missing_provenance`, `::test_unknown_withholding_is_not_zero_and_expired_pack_pauses`; focused run 234 passed. No official rules or user-visible tax results approved.
- [ ] T405 [US3] Add draft export, stale status and evidence drill-down under `backend/services/` and `frontend/`.
  - [x] Backend synthetic export/stale/evidence contract; frontend remains open.
    - Evidence: 2026-11-15, `tests/tax/test_rule_pack_framework.py::test_owned_parser_review_export_refresh_and_revision`, `tests/tax/test_stage_h.py::test_draft_export_consistency_stale_and_private_evidence`, `::test_tax_privacy_delete_restore_and_metadata`; focused run 234 passed.
- [x] T406 Test period boundaries, identity and withholding conflicts, scope refusals, draft consistency, authorization and trace payloads. Record review and release limits.
  - Evidence: 2026-11-15, `tests/tax/test_stage_h.py::test_conflicts_pause_until_explicit_evidence_review`, `::test_resolution_cannot_mix_other_person_or_period_income`, `::test_real_two_session_cas_and_replay`, `::test_tax_privacy_delete_restore_and_metadata`; `tests/tax/test_rule_pack_framework.py::test_all_tax_reads_writes_and_exports_closed_outside_tests`, `::test_publication_gate_cannot_be_opened_by_flags_or_approval`; focused run 234 passed. Review limits: `docs/tax/scope-matrix.md`, `docs/tax/source-register.md`, `../progress-tax.md`. Official-reference/human/browser release review remains blocked.

## Detailed implementation and verification

- [ ] **T407** Write tax scope matrix and source register. Location: `engines/tax/, docs/tax/`.
  - Done when: Exact forms/period/rules and exclusions chosen; all statutory parameters have official references.
  - Evidence: 2026-11-15 scope matrix and source register written in `docs/tax/`; remains BLOCKED because official scope, parameter sources and qualified reviewer are not selected/verified. See `../progress-tax.md`.

- [x] **T408** Implement conflict resolution and rule-pack release gate. Location: `backend/finance/tax/, tests/tax/`.
  - Done when: Identity/period/income/withholding mismatch pauses; no draft from unsupported inputs.
  - Evidence: 2026-11-15, `tests/tax/test_stage_h.py::test_conflicts_pause_until_explicit_evidence_review`, `::test_resolution_cannot_mix_other_person_or_period_income`; `tests/tax/test_rule_pack_framework.py::test_publication_gate_cannot_be_opened_by_flags_or_approval`, `::test_all_tax_reads_writes_and_exports_closed_outside_tests`, `::test_synthetic_unsupported_has_reason_and_no_amount`; focused run 234 passed. Gate remains CLOSED.

- [ ] **T409** Add annual refresh, boundary fixtures and draft revision tests. Location: `tests/tax/, frontend/`.
  - Done when: Independent boundary calculations pass; changed rule pack marks draft stale; export clearly says draft.
  - [x] Backend synthetic boundaries, replacement/digest invalidation, immutable revision and DRAFT export.
    - Evidence: 2026-11-15, `tests/tax/test_rule_pack_framework.py::test_independent_synthetic_boundaries`, `::test_owned_parser_review_export_refresh_and_revision`, `::test_pack_pin_detects_changed_file_and_revalidates_constructed_pack`; `tests/tax/test_stage_h.py::test_pack_changes_unavailable_and_quota_refusals`; focused run 234 passed. Frontend and official-reference boundary review remain open.

See [requirement-to-task acceptance mapping](acceptance.md) for complete planned coverage and evidence requirements.

Resume Evidence: 2026-11-15, all named backend tests above rerun in the focused
suite: **238 passed in 93.91s**. Also
`tests/tax/test_rule_pack_framework.py::test_compute_revalidates_copied_case_money`
(three cases) and `::test_parser_route_refuses_invalid_unicode_without_echo`
pass. Full-suite result and unchanged external blockers are in progress-tax.md.

Build order and shared task ownership are defined in [implementation order](../implementation-order.md). IDs are stable identifiers, not execution order.
