# Acceptance and requirement traceability

**Planned tests, not executed results.** Use independent expected values and the actual API/browser/service entry points. Every row additionally requires ownership, invalid-input, source-revision and retry checks where applicable; document justified N/A.

| Requirement | Task(s) | Acceptance scenario |
|---|---|---|
| FR-001 | T401, T407 | Only chosen period/regime/person scope accepted; adjacent period never silently mixed. |
| FR-002 | T402, T403, T408 | Identity and income/withholding conflict requires evidence-backed review. |
| FR-003 | T404, T407, T408 | Boundary cases independently calculated for supported rules; unsupported income stops computation. |
| FR-004 | T405, T406 | Export says draft with source/pack; no official acknowledgment or filing action. |
| F004-FR05 | T407 | Input support matrix has explicit supported/excluded cases and form versions. |
| F004-FR06 | T407, T409 | Every statutory parameter maps to official period source and independently checked boundary. |
| F004-FR07 | T408 | Disagreement between sources is surfaced; correction preserves originals. |
| F004-FR08 | T405, T409 | New rule pack/source revision marks prior draft stale; unsupported regime comparison unavailable. |

## Handoff evidence

For every row record test names and command, fixture version/hash, code revision, actual result, skipped checks and residual risks. UI rows include browser evidence. Release decisions also require [shared gates](../release-gates.md), [evaluation rules](../evaluation-plan.md) and [review checks](../review-checklist.md). Requirements with pending evidence remain pending regardless of a checked task box.

## Executed backend evidence — 2026-11-15

Synthetic-only lane; **no official-tax or browser acceptance**. Starting revision
`d16a7b111ce2320d54cbeae07d071d0c0e7034f5`; changes remain uncommitted by Round 2
instruction. Command, fixture digest, counts and full-backend result are recorded
in [progress-tax](../progress-tax.md). Focused command
`..\..\.venv\Scripts\python.exe -m pytest tests/tax tests/test_stage_e.py -q -p no:warnings -p no:cacheprovider`
passed **234 tests** (R2, 45.21s). Tests below are overlapping evidence, not
independent evaluation datasets; the 49 new instances are regression fixtures.

| Requirement | Actual test evidence | Remaining release limit |
|---|---|---|
| FR-001 | `test_rule_pack_framework.py::test_synthetic_unsupported_has_reason_and_no_amount`; `test_stage_h.py::test_scope_stops_before_draft` | D04 real period/regime/taxpayer choice blocked |
| FR-002 | `test_stage_h.py::test_conflicts_pause_until_explicit_evidence_review`, `::test_resolution_cannot_mix_other_person_or_period_income`; `test_rule_pack_framework.py::test_owned_parser_review_export_refresh_and_revision` | Only structured synthetic JSON; no real-layout parsing |
| FR-003 | `test_rule_pack_framework.py::test_independent_synthetic_boundaries`, `::test_unknown_withholding_is_not_zero_and_expired_pack_pauses`, `::test_synthetic_unsupported_has_reason_and_no_amount` | Invented arithmetic only, no official rule data |
| FR-004 | `test_rule_pack_framework.py::test_owned_parser_review_export_refresh_and_revision`; `test_stage_h.py::test_tax_privacy_delete_restore_and_metadata`, `::test_pdf_draft_is_valid_deterministic_owned_and_labelled` | UI/human review pending; PDF is legacy-test-only |
| F004-FR05 | `test_rule_pack_framework.py::test_parser_refuses_unsupported_layout_period_and_ambiguous_money`; `docs/tax/scope-matrix.md` | Official forms/periods not selected; matrix explicitly excludes them |
| F004-FR06 | `test_rule_pack_framework.py::test_pack_schema_refuses_approval_and_missing_provenance`, `::test_publication_gate_cannot_be_opened_by_flags_or_approval` | Official sources, parameter entry and qualified reviewer sign-off blocked; `docs/tax/source-register.md` lists required evidence |
| F004-FR07 | `test_stage_h.py::test_owned_review_replay_conflicts_and_originals`, `::test_real_two_session_cas_and_replay`; four conflict cases above | Synthetic retained field selection only |
| F004-FR08 | `test_rule_pack_framework.py::test_owned_parser_review_export_refresh_and_revision`, `::test_pack_pin_detects_changed_file_and_revalidates_constructed_pack`; `test_stage_h.py::test_pack_changes_unavailable_and_quota_refusals` | Official annual refresh/browser behavior pending |

Authorization: owned case/review/draft/export tests use two isolated owners;
foreign/missing returns 404. Writes have invalid-money/schema, stale-revision,
CAS and exact-replay checks. Pure calculations have no ownership/retry semantics
(N/A); persistence enforces them. Trace privacy, purge and deletion suppression
reuse the actual tax store hooks. `test_all_tax_reads_writes_and_exports_closed_outside_tests`
proves development/staging/production refuse all result/download paths despite
the sandbox flag. No human release, network or provider result is implied.

Resume verification 2026-11-15: the same focused command passes **238 tests**
(93.91s). Additional `test_compute_revalidates_copied_case_money` (three values)
rejects negative, boolean and fractional money even after model copying;
`test_parser_route_refuses_invalid_unicode_without_echo` proves safe 422 handling.
The final full backend result is recorded in progress-tax.md.
