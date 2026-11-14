# Tasks — Production reliability, deployment and cost controls

**Planning backlog only.** Build prerequisites and pilot subsets follow [implementation order](../implementation-order.md). Read [spec](spec.md) and [plan](plan.md). Use dependency stages, not numerical task order. A task may cover several requirements; the implementation handoff must complete the requirement-to-test matrix for all requirements.

- [ ] **T0901** Define reproducible deployment and CI. Location: `deployment/, .github/workflows/, docs/operations/`. Requirements: F009-FR01.
  - Done when: Clean environment deploys; missing production secrets fails startup; migration recovery tested.
  - [x] Local definitions: backend-only `deployment/Dockerfile.local`, isolated localhost `deployment/compose.local.yml`, migration-before-consumers and full-backend CI workflow with a 40-minute timeout.
  - Evidence: 2026-11-15, Compose config validation passed with synthetic environment; ops2 resumed focused run **143 passed**, including `tests/test_stage_b.py::test_migration_roundtrip`. Actual clean image/container/hosted CI execution remains unverified because the local daemon is unavailable; immutable offline build inputs also unverified. See `../progress-ops2.md` and `../../docs/operations/ops2-local-pilot.md`; task remains open for its clean-deploy criterion.
  - Evidence: 2026-11-14 partial: production-config/migration tests passed (A: 157 passed); backend-only CI definition and local runbook added. Immutable dependency/image artifacts and actual clean Docker/CI execution remain unverified offline. See `../progress-priv-ops.md` Blocked.

- [x] **T0902** Implement durable queue recovery. Location: `backend/workers/`. Requirements: F009-FR02.
  - Done when: Lease expiry and stale worker fencing prevent duplicate commit; atomic outbox and orphan cleanup tested.
  - Evidence: 2026-11-14; `tests/test_stage_b.py::test_expired_lease_fences_old_worker`, `test_queue_heartbeat_and_dead_letter`, `tests/test_stage_c_security.py::test_graph_worker_restart_uses_business_checkpoint`, `test_source_retention_and_orphan_cleanup`, `tests/test_stage_g.py::test_retention_tick_due_idempotent_holds_and_safe_orphans` (A: 157 passed); `tests/load/test_priv_ops_local.py::test_five_same_account_imports_preserve_dedupe_and_exact_totals` (L: 2 passed). Commands/results in `../progress-priv-ops.md`.

- [x] **T0903** Implement quotas and cost budgets. Location: `backend/core/limits/`. Requirements: F009-FR04.
  - Done when: 429/retry paths work; exhausted model budget returns deterministic report; no runaway retries.
  - Evidence: 2026-11-15, configurable local mechanism, ops2 resumed focused run **143 passed**: `tests/integration/test_ops2_controls.py::test_atomic_global_budget_race_and_missing_bounds_fail_closed`, `::test_retry_limit_backoff_and_restart_checkpoint`; `tests/test_stage_b.py::test_quotas_are_atomic_and_owner_scoped`; `tests/test_stage_c_platform.py::test_api_quota_before_expensive_work`, `::test_chat_quota_owner_scope_and_completed_replay`; `tests/test_stage_g.py::test_zero_default_and_atomic_owner_global_model_budgets`, `::test_source_storage_cap_preserves_existing_access`; `tests/load/test_priv_ops_local.py`. Zero model-budget defaults, first-use owner/global atomicity, invalid/missing bounds and Retry-After are tested. Actual caps/prices need owner approval and every future paid adapter needs per-attempt admission; none enabled. See `../progress-ops2.md`.
  - Evidence: 2026-11-14 partial: 429/Retry-After, atomic reservations, zero-model-default and storage-cap tests passed (A: 157 passed); deterministic owned reads passed (L: 2 passed). Approved D07 prices/caps and per-attempt admission wiring for an approved provider remain pending, including legacy-call boundaries. Providers remain unconfigured. See `../progress-priv-ops.md`.

- [x] **T0904** Add privacy-safe metrics and alerts. Location: `backend/observability/`. Requirements: F009-FR05.
  - Done when: Synthetic incidents trigger actionable alerts; exporter outage has no ledger effect.
  - Evidence: 2026-11-14; `tests/test_stage_c_security.py::test_metadata_exporter_outage_has_no_ledger_effect`, `tests/test_stage_g.py::test_readiness_due_queue_worker_db_failure_and_safe_alerts`, `tests/test_stage_c_platform.py::test_scheduled_notification_and_alert` (A: 157 passed). Local actionable role/runbook: `../../docs/operations/priv-ops-pilot.md`; named on-call routing remains a release blocker. See `../progress-priv-ops.md`.

- [ ] **T0905** Run load and failure experiments. Location: `tests/load/ and tests/integration/`. Requirements: F009-FR03.
  - Done when: Record dataset, hardware and p95 against ratified targets, including concurrent same-account imports.
  - [x] Local experiments: two existing load drills plus claim race, scanner outage, retry-limit, restart and global-budget failure cases.
  - Evidence: 2026-11-15, ops2 resumed focused run **143 passed**, including all `tests/load/test_priv_ops_local.py` and `tests/integration/test_ops2_controls.py`; 25-reader p95 **0.044020s**, five-upload p95 **0.186028s** on recorded Windows/SQLite machine, with the full backend suite also running. Dataset/hash and limitations: `../../docs/releases/ops2-local-evidence.md`. Ratified targets and representative workload/hardware remain external decisions; top-level task stays open.
  - Evidence: 2026-11-14 partial: `tests/load/test_priv_ops_local.py` 2 passed; fixture/hash/hardware and p95 for 25 service readers / 5 same-account duplicate uploads recorded in `../../docs/releases/priv-ops-local-evidence.md`. Targets are not ratified and representative HTTP/import capacity remains unverified. See `../progress-priv-ops.md`.

- [x] **T0906** Implement backup/restore and incident runbooks. Location: `docs/operations/ and deployment/`. Requirements: F009-FR06.
  - Done when: Time a restore and compare exact totals, record counts and deleted-account suppression.
  - Evidence: 2026-11-14, isolated local restore only; `tests/test_stage_g.py::test_timed_export_delete_restore_and_key_rotation_drill`, `tests/test_stage_c_security.py::test_restore_drill_replays_suppression_for_ledger_sources_and_exports` (A: 157 passed), `tests/privacy/test_owned_store_drill.py::test_restore_refuses_journal_as_source_or_destination`, `test_restore_suppression_purges_objects_even_when_user_row_is_absent` (B: 14 passed). Actual timed survivor total/counts and runbook limits in `../progress-priv-ops.md`, `../../docs/operations/priv-ops-pilot.md`; no production RPO/RTO or scheduled encryption claim.

- [ ] **T0907** Prepare release evidence and cost model. Location: `docs/releases/`. Requirements: F009-FR03, F009-FR04, F009-FR06.
  - Done when: Named owner, limits, monthly cost assumptions, rollback and residual risks recorded; no checkbox-only approval.
  - [x] Prepared local evidence and explicit cost formula: `docs/releases/ops2-local-evidence.md`; all numeric defaults labelled proposed, unknown price/workload/total inputs remain unknown, rollback and residual risks recorded.
  - Evidence: 2026-11-15, documentation maps the ops2 resumed focused run (**143 passed**) to requirements, including `tests/load/test_priv_ops_local.py`, `tests/integration/test_ops2_controls.py` and `tests/test_stage_g.py::test_timed_export_delete_restore_and_key_rotation_drill` (0.983s, one survivor row, 7,654,321 paise, zero deleted-owner rows). Named human owners, target/cost ratification and release sign-off remain open; see `../progress-ops2.md`.
  - Evidence: 2026-11-14 partial: `../../docs/releases/priv-ops-local-evidence.md` records actual A/C/L results, limits, fictional cost inputs, unavailable components, rollback and risks. Named human owners, target/cost ratification and release sign-off remain pending. See `../progress-priv-ops.md`.

See [requirement-to-task acceptance mapping](acceptance.md) for complete planned coverage and evidence requirements.
