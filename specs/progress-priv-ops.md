# priv-ops progress

Date: 2026-11-14. Worktree branch: `codex/priv-ops`. Scope: 008 T0801–T0807,
009 T0901–T0907, 014 T1402 only. No frontend, other feature tasks, existing
migrations, cloud accounts, deployment, paid service or network calls modified or
performed. No new migration required; baseline remains
`0232_profile_onboarding_progress`. No changes to `implementation-progress.md`.

## Test commands and results

All commands run from this worktree with the required venv. Providers/traces/mail
are faked or disabled by `tests/conftest.py`; DB fixtures use real migrations into
isolated temporary databases. Browser suite never run.

**A — existing acceptance before changes:**
`..\..\.venv\Scripts\python.exe -m pytest tests/auth tests/test_stage_b.py tests/test_stage_c_platform.py tests/test_stage_c_security.py tests/test_stage_g.py tests/test_stage_k_mfa.py tests/test_stage_m_commercial.py tests/integrations/test_stage_m_integrations.py -q -p no:warnings -p no:cacheprovider`
— **157 passed in 149.88s**. This establishes the existing baseline, not a final
result after subsequent changes.

**B — new lifecycle/parser checks before final export-race guard:**
`..\..\.venv\Scripts\python.exe -m pytest tests/privacy tests/test_priv_ops_parser.py -q -p no:warnings -p no:cacheprovider`
— **14 passed in 25.73s**.

**C — final lifecycle/parser checks plus affected private export/restore APIs:**
`..\..\.venv\Scripts\python.exe -m pytest tests/privacy tests/test_priv_ops_parser.py tests/test_stage_c_security.py::test_private_export_expiry_and_wrong_owner tests/test_stage_c_security.py::test_restore_drill_replays_suppression_for_ledger_sources_and_exports -q -p no:warnings -p no:cacheprovider`
— **17 passed in 29.83s**. Includes real deletion between snapshot construction
and export delivery creation: the guarded delivery receives 409 and creates no
new DB request or file after deletion.

**L — local load/failure observations:**
`..\..\.venv\Scripts\python.exe -m pytest tests/load -q -p no:warnings -p no:cacheprovider`
— **2 passed in 6.08s**. 25 concurrent service reads p95 0.037506s;
5 identical same-account concurrent uploads p95 0.109s, exactly one import and
one publication, two ledger entries summing -1,000,000 paise. Fixture hash,
hardware, sample counts, scope and proposed-target caveats in
`docs/releases/priv-ops-local-evidence.md`.

**F — required final full backend suite:**
`..\..\.venv\Scripts\python.exe -m pytest tests --ignore=tests/web -q -p no:warnings -p no:cacheprovider`
— **1336 passed, 10 skipped in 1134.98s (0:18:54), exit code 0**.
Completed 2026-11-14 at 18:22 UTC. No failures, including unrelated backend
tests. The skip declarations cover explicitly public tenancy cases and opt-in
PostgreSQL migration checks (`TEST_POSTGRES_URL` absent); no PostgreSQL server or
browser suite was run. Final run repeated load observations: service-read p95
0.034693s, duplicate-upload p95 0.096248s. Timed local restore/key drill: 2.034s,
survivor_rows=1, survivor_total_paise=7654321, deleted_rows=0.
The eval test rewrote only the generated `evals/results/latest.json` revision
stamp; that incidental artifact was restored byte-for-byte from HEAD after the
run so another lane's evidence file is unchanged.

Earlier exploratory checks: new tests exposed a mail export's intentional
redaction (test assertion corrected), and an unmapped rollback-only
`legacy_projected_value` column (inventory/export implementation fixed, data
retained). An initial `tests/load -s` attempt had **2 setup errors** from an
existing cp1252 emoji print in `utils/llm_brain.py`; rerunning normal captured
pytest passed. An earlier full backend run was interrupted at approximately 10%
to apply the legacy-column fix; a subsequent full run was interrupted to add the
export/deletion delivery-race guard. Neither is counted as final evidence. No existing
test was deleted, weakened or edited. `git diff --check` passed.

## Task status and evidence

| Task | Status and files changed | Tests actually run / evidence |
|---|---|---|
| T0801 | Partial / blocked on D03/D12. `backend/core/owned_stores.py`, `docs/privacy/priv-ops-inventory.md`: DB-reflected fields include rollback-only columns; explicit non-DB processor/location/access inventory. No approved real-data retention represented. | B (14 pass), `test_every_real_store_exports_purges_and_preserves_other_owner` checks every migrated table/field against catalog. |
| T0802 | Existing implementation verified; no separate auth stack. No auth code changed. | A (157 pass): `tests/auth/test_auth.py::test_reset_flow_revokes_sessions_and_token_cannot_be_replayed`, `test_concurrent_confirmations_of_one_token_succeed_exactly_once`, `test_unknown_email_and_wrong_password_are_indistinguishable`, `test_unknown_accounts_are_throttled_the_same_way`; `tests/test_stage_g.py::test_recovery_abuse_same_response_known_unknown_no_unbounded_tokens`; `tests/test_stage_b.py::test_session_password_controls`. |
| T0803 | Existing consent/queue/provider fencing verified. No consent code changed. | A (157 pass): `tests/test_stage_b.py::test_consent_queue_and_registry`; `tests/integrations/test_stage_m_integrations.py` revocation and owner cases. |
| T0804 | Implemented missing original-byte and legacy-column export. `backend/core/owned_stores.py`, `backend/services/privacy/exports.py`; real-source export includes explicit expired/unavailable states; corrupted ciphertext fails closed; delivery creation serializes with deletion. | C (17 pass): `test_every_real_store_exports_purges_and_preserves_other_owner`, `test_source_export_expired_missing_and_corrupt_are_distinct`, `test_legacy_thread_messages_export_and_delete`, `test_export_snapshot_cannot_create_delivery_after_concurrent_deletion`, private export/restore APIs; A: `tests/test_stage_c_platform.py::test_lifecycle_api`. |
| T0805 | Implemented missing uncommitted/temp-object purge and legacy thread messages; retry also purges objects if restored user row absent. `backend/finance/storage.py`, `backend/core/owned_stores.py`, `backend/services/privacy/lifecycle.py`, `deployment/recovery.py`. Journal refused as backup source or restore destination. | C (17 pass), all seven `tests/privacy/test_owned_store_drill.py` tests exercise real hooks, both owners, retry and delivery race; A: `tests/test_stage_c_platform.py::test_deletion_failure_resumes_and_suppresses`; C reruns restored DB/object suppression. |
| T0806 | Local controls verified; blocked for actual managed keys/IAM/TLS/backup encryption. Runbook and parser policy clarify limits; no fabricated production configuration. | A (157 pass): `tests/test_stage_c_security.py::test_private_storage_rotation_tamper_and_owner`, `tests/test_stage_g.py::test_timed_export_delete_restore_and_key_rotation_drill`, support grant/expiry/revoke/audit tests in `tests/test_stage_m_commercial.py`, `tests/test_stage_k_mfa.py`. |
| T0807 | Local fictional export/delete/restore acceptance implemented/verified; legal/retention gates remain explicit. Inventory and release evidence docs added. | B (14 pass); A: `tests/test_stage_b.py::test_export_delete_restore_drill`, `tests/test_stage_c_security.py::test_restore_drill_replays_suppression_for_ledger_sources_and_exports`, `tests/test_stage_g.py::test_timed_export_delete_restore_and_key_rotation_drill` (0.540s observed, survivor_rows=1, survivor_total_paise=7654321, deleted_rows=0). |
| T0901 | Partial / blocked for certified immutable clean Docker build offline. Added `.github/workflows/privacy-operations.yml`, `docs/operations/priv-ops-pilot.md`; reuse existing Docker/dependencies/migration/config paths. No CI/cloud run claimed. | A: `tests/test_stage_b.py::test_migration_roundtrip`; `tests/auth/test_auth.py` production missing-key/unsafe-config checks. Final F: 1336 passed / 10 skipped, including `tests/migrations/test_migrations.py` fresh/legacy/rollback evidence. |
| T0902 | Existing queue/outbox/cleanup verified; no duplicate queue implementation. Restore helper strengthened. | A: `tests/test_stage_b.py::test_expired_lease_fences_old_worker`, `test_queue_heartbeat_and_dead_letter`, `tests/test_stage_c_security.py::test_graph_worker_restart_uses_business_checkpoint`, `test_source_retention_and_orphan_cleanup`, `tests/test_stage_g.py::test_retention_tick_due_idempotent_holds_and_safe_orphans`; L (2 pass) same-account atomic upload/job/dedupe drill. |
| T0903 | Existing local quotas verified; partial / blocked for approved paid pricing/caps and provider admission. Docs explicitly state reservation helper does not guard all legacy calls; providers must remain unconfigured. | A: `tests/test_stage_c_platform.py::test_api_quota_before_expensive_work`, `test_chat_quota_owner_scope_and_completed_replay`; `tests/test_stage_b.py::test_quotas_are_atomic_and_owner_scoped`; `tests/test_stage_g.py::test_zero_default_and_atomic_owner_global_model_budgets`, `test_source_storage_cap_preserves_existing_access`. L proves deterministic owned report access with paid providers absent. |
| T0904 | Existing metadata alerts/exporter resilience verified; actionable roles/runbook documented, named human routing pending release sign-off. | A: `tests/test_stage_c_security.py::test_metadata_exporter_outage_has_no_ledger_effect`; `tests/test_stage_g.py::test_readiness_due_queue_worker_db_failure_and_safe_alerts`; `tests/test_stage_c_platform.py::test_scheduled_notification_and_alert`. |
| T0905 | Local experiments implemented; blocked for target ratification and representative API/import capacity acceptance. `tests/load/test_priv_ops_local.py`, release evidence doc. | L: 2 pass; hardware/hash/p95 above. Service samples do not establish HTTP/session or large-file throughput. |
| T0906 | Local restore/recovery verified and runbook added; production scheduled encrypted backups/real infrastructure recovery remain release blockers. `deployment/recovery.py`, `docs/operations/priv-ops-pilot.md`. | B (14 pass): journal source/destination denial and absent-user object purge; A: timed export/delete/restore/key and restored DB/object suppression drills above with exact survivor equality/paise totals. |
| T0907 | Draft release evidence/cost model completed; blocked for named human release/incident owner and ratification. `docs/releases/priv-ops-local-evidence.md`. Assumed prices explicitly fictional; missing cost inputs remain unavailable. | A/B/C/L/F evidence mapped to requirements; F: 1336 passed / 10 skipped. Documentation-only cost scenario is a planning subtotal, not measured cost or approval. |
| T1402 | Isolated synthetic runtime completed. `backend/workers/parser_process.py`, `deployment/parser-policy.json`, `tests/test_priv_ops_parser.py`: Windows Job Object/Linux resource limits, socket/process audit denial, credential-scrubbed child, no source temp files, no archive decompression, fake scanner only. | B (14 pass including 8 parser cases): `test_real_child_denies_network_processes_and_enforces_limits`, six `test_rejected_runtime_cannot_stage_or_publish` cases, `test_child_still_parses_exact_fixture`; A: existing scanner/timeout/cap rejection tests. Real hostile PDF sandbox/scanner approval remains a release gate. |

## Blocked

Final disposition: **9 lane tasks checked with passing evidence; 6 remain
unticked** (T0801, T0806, T0901, T0903, T0905, T0907). Implementation base:
`fd2487d`; lane changes are uncommitted because of the Git metadata write denial
below. Final `git diff --check` passes; no frontend or existing test files changed.

- **T0801 / D03 / D12:** approved field/surface retention periods including
  source, logs, abuse buckets, support audit, suppression/receipts, lawful holds
  and backups; dated privacy/age/rights applicability and notice text. Synthetic
  defaults never become approved policy by checking a task.
- **Legacy diagnostic handoff:** `memory/conversation_memory.py::ConversationMemory.create_thread`
  still prints title/display name. This file was left with its owning lane;
  caller/retirement review and sanitization are required before any global
  payload-free log claim. Inventory explicitly records this gap. Metrics tests
  do not certify all legacy log paths.
- **T0806 / D02:** actual operator identity/least-privilege policy, TLS boundary,
  key custody and managed-key rotation/recovery, encrypted scheduled backups and
  independent security review. Local crypto/grant tests do not establish these.
- **T0901:** certified clean deployment requires offline-reviewed immutable
  base image/action digests and complete dependency artifacts/lock, plus an
  actual clean Docker/CI run. Network and real credentials were prohibited; no
  registry fetch, Docker build or CI execution was attempted. Existing files and
  local config/migration checks are available for that drill.
- **T0903 / D07:** human-approved provider prices and maximum token/cost/attempt
  budgets. Approved adapter must wire per-attempt reservation with verified
  upper-bound output/retry/wall limits before any paid provider is enabled.
  Legacy call admission is not claimed complete.
- **T0905:** owner-ratified targets; representative HTTP/auth/session/import
  workload, supported-format sizes and deployment hardware. Only local small
  service experiments were executed.
- **T0907:** named human release/incident/privacy/security owners, routing,
  operational/security sign-off and approved cost assumptions. No G2 approval.
- **Real-data release:** real scanner selection and reviewed OS/network isolation
  are external gates. T1402 delivers a bounded synthetic process with fake
  scanner, as requested, without representing a scanner product.
- **Commits:** attempted explicit `git add` of lane files and a small privacy
  commit with the required Co-Authored-By trailer. Git failed creating parent
  repo `.git/worktrees/codex-priv/index.lock` with `Permission denied`. That path
  is outside this session's writable root; approval policy is `never`. No commit,
  push, alternate index/ref or permission workaround was performed. Changes stay
  reviewable in this worktree. Commit IDs therefore unavailable.

## Frontend needed

No frontend files edited; no unavoidable includes in another lane's files.
Existing API contract (bearer auth, never public download links):

- `GET /sessions`, `DELETE /sessions/{id}`: show own devices/session times and
  revoke action; another owner sees 404. Credential reset/change invalidates
  sessions; show sign-in again on 401.
- `GET /privacy/consents`, `POST /privacy/consents` with
  `{purpose: "model_inference"|"tracing", granted: boolean, notice_version: string}`:
  show distinct never_chosen/granted/denied choices and versioned notice; tracing
  is separate from inference. Deterministic reports remain available on opt-out.
- `POST /privacy/export` with `{password: string}`: immediate reauthenticated
  JSON, no-store. `POST /privacy/exports` with same body: 201
  `{id,kind,state,created_at,expires_at}`. Poll `GET /privacy/requests/{id}`;
  `GET /privacy/exports/{id}/download` returns private no-store JSON, 410 expired,
  404 for another owner. Show expiry and request-again action; preserve 429
  Retry-After guidance. New export surface:
  `stores.private_objects.sources[] = {document_id,encoding:"base64",state:
  "available"|"expired"|"unavailable",content?: string}`. `content` exists only
  when available. Legacy fields are historical data, never live projections.
- `POST /privacy/deletion` with `{password: string}`: 202
  `{status,backup_status:"expiry_unapproved",receipt_token}`. Persist/display
  receipt privately; session immediately revoked. `POST /privacy/deletion-receipt`
  body `{token: string}` (43-character receipt capability) returns minimal
  status/update/backup state.
  Show held/retry/live_complete separately; never promise backup erasure. Do not
  put passwords, receipt tokens, source bytes or export content in URLs/analytics.
- Quarantined statement API already returns stable `error_code`, safe
  `error_message`, and allowed reprocess/cancel actions. Archive rejection uses
  `unsupported_archive`; parser limits/failure/scanner outage remain blocked from
  publication. Show nothing-published state with safe retry/replacement guidance.
