# Tasks — Privacy, consent and account lifecycle

**Planning backlog only.** Build prerequisites and pilot subsets follow [implementation order](../implementation-order.md). Read [spec](spec.md) and [plan](plan.md). Use dependency stages, not numerical task order. A task may cover several requirements; the implementation handoff must complete the requirement-to-test matrix for all requirements.

- [ ] **T0801** Create data inventory and retention configuration. Location: `docs/privacy/ and backend/core/`. Requirements: F008-FR01, F008-FR06.
  - Done when: Every storage surface and processor mapped; no unresolved retention default before real-data release.
  - [x] Local mechanism: versioned machine inventory, explicit owner/purpose/access/location/retention/purge hooks and strict unknown-surface refusal.
  - Evidence: 2026-11-15, ops2 resumed focused run **143 passed**: `tests/integration/test_ops2_controls.py::test_inventory_requires_explicit_entry_for_every_new_model` checks migrated tables, ORM coverage and hypothetical unlisted model failure; `tests/privacy/test_owned_store_drill.py::test_every_real_store_exports_purges_and_preserves_other_owner` exercises existing hooks. `docs/privacy/data-inventory.json` separates sources, exports, buffers and transient context. Real-data retention/legal approval stays open; see `../progress-ops2.md`.
  - Evidence: 2026-11-14 partial: DB-reflected inventory and real-store drill (C: 17 passed). D03 retention/backup expiry and D12 privacy/age/notice applicability require approved decisions. See `../progress-priv-ops.md` Blocked and `../../docs/privacy/priv-ops-inventory.md`.
  - Evidence: 2026-11-15 W5, local scope: retention/export-TTL/backup-retention are environment-configurable with range refusal (subprocess config tests), link expiry (410) and export-file deletion are tested separately, and `deployment/recovery.py::prune_backups` adds a tested backup-retention mechanism (`tests/integration/test_w5_local_ops.py`: 23 passed in 19.29s). 30 days / 300 seconds / 30 days remain PROPOSED fictional-test values. Still open: owner-approved per-surface retention and backup expiry, D12 applicability. See `../../docs/releases/w5-local-ops-evidence-2026-11-15.md`.

- [x] **T0802** Implement sessions, recovery and reauthentication. Location: `backend/core/ and backend/services/auth_service.py`. Requirements: F008-FR04.
  - Done when: Reset replay fails, sessions revoke, enumeration responses match, rate limits tested.
  - Evidence: 2026-11-14; `tests/auth/test_auth.py::test_reset_flow_revokes_sessions_and_token_cannot_be_replayed`, `test_concurrent_confirmations_of_one_token_succeed_exactly_once`, `test_unknown_email_and_wrong_password_are_indistinguishable`, `test_unknown_accounts_are_throttled_the_same_way`; `tests/test_stage_b.py::test_session_password_controls`; `tests/test_stage_g.py::test_recovery_abuse_same_response_known_unknown_no_unbounded_tokens`. Command A: 157 passed; see `../progress-priv-ops.md` for final backend result and frontend handoff.

- [x] **T0803** Implement consent records and revocation checks. Location: `backend/models/ and backend/services/consent/`. Requirements: F008-FR06.
  - Done when: A job queued before revocation cannot fetch or publish afterward.
  - Evidence: 2026-11-14; `tests/test_stage_b.py::test_consent_queue_and_registry`, `tests/integrations/test_stage_m_integrations.py::test_revocation_during_fetch_commits_nothing`, `test_consent_is_owner_scoped_and_validated`, `test_operation_needs_active_consent_and_owner`. Command A: 157 passed; details in `../progress-priv-ops.md`.

- [x] **T0804** Implement owned data export. Location: `backend/services/privacy/`. Requirements: F008-FR02.
  - Done when: Export requires recent auth and expires; second user cannot read it.
  - Evidence: 2026-11-14; `tests/privacy/test_owned_store_drill.py::test_every_real_store_exports_purges_and_preserves_other_owner`, `test_source_export_expired_missing_and_corrupt_are_distinct`, `test_legacy_thread_messages_export_and_delete` (B: 14 passed); `tests/test_stage_c_platform.py::test_lifecycle_api`, `tests/test_stage_c_security.py::test_private_export_expiry_and_wrong_owner` (A: 157 passed). Includes retained bytes and rollback-only DB columns. See `../progress-priv-ops.md`.

- [x] **T0805** Implement deletion orchestrator and suppression journal. Location: `backend/workers/ and backend/services/privacy/`. Requirements: F008-FR02, F008-FR03.
  - Done when: Injected failure resumes; all listed stores covered; backup restoration cannot reactivate deleted user.
  - Evidence: 2026-11-14; all seven real-store tests in `tests/privacy/test_owned_store_drill.py` plus affected export/restore APIs (C: 17 passed); `tests/test_stage_c_platform.py::test_deletion_failure_resumes_and_suppresses` (A: 157 passed). Covers orphan/temp objects, absent restored account, legacy messages and export/deletion race. Backup expiry remains explicitly unapproved. See `../progress-priv-ops.md`.

- [x] **T0806** Configure encryption, access and audit controls. Location: `deployment/ and backend/core/`. Requirements: F008-FR05.
  - Done when: Key rotation and least-privilege denial exercised; operator access recorded without payloads.
  - Evidence: 2026-11-15, local code/config scope, ops2 resumed focused run **143 passed**: `tests/integration/test_ops2_controls.py::test_field_rotation_binding_tamper_missing_key_and_null`; `tests/test_stage_c_security.py::test_private_storage_rotation_tamper_and_owner`; `tests/test_stage_m_commercial.py::test_request_lookup_returns_metadata_only_and_is_audited`, `::test_raw_document_needs_owner_grant_and_every_attempt_is_visible_to_owner`, `::test_expired_and_revoked_grants_refuse_and_are_logged`, `::test_other_user_cannot_revoke_grant`; `tests/test_stage_k_mfa.py`. Uses locally supplied test keys and existing access/audit services. Real KMS, operator IAM/TLS, scheduled encrypted backup custody and sign-off remain release blockers in `../progress-ops2.md`; this checkbox does not approve them.
  - Evidence: 2026-11-14 partial: local rotation/tamper/owner, MFA and support grant/audit tests passed (A: 157 passed). Actual key custody, managed-key/IAM/TLS and encrypted scheduled backup recovery approval/drill remain pending. See `../progress-priv-ops.md` Blocked.

- [x] **T0807** Verify lifecycle acceptance. Location: `tests/privacy/ and docs/privacy/`. Requirements: F008-FR03, F008-FR06.
  - Done when: Complete export/delete/restore drills with fictional unique identifiers and recorded evidence.
  - Evidence: 2026-11-14, local synthetic acceptance only; `tests/privacy/test_owned_store_drill.py` (B: 14 passed), `tests/test_stage_b.py::test_export_delete_restore_drill`, `tests/test_stage_c_security.py::test_restore_drill_replays_suppression_for_ledger_sources_and_exports`, `tests/test_stage_g.py::test_timed_export_delete_restore_and_key_rotation_drill` (A: 157 passed). D03/D12 and production controls remain blocked under T0801/T0806; see `../progress-priv-ops.md` and `../../docs/releases/priv-ops-local-evidence.md`.

See [requirement-to-task acceptance mapping](acceptance.md) for complete planned coverage and evidence requirements.
