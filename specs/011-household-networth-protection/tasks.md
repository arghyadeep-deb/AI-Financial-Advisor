# Tasks — Household net worth and protection inventory

**Planning backlog only.** Build prerequisites and pilot subsets follow [implementation order](../implementation-order.md). Read [spec](spec.md) and [plan](plan.md). Use dependency stages, not numerical task order. A task may cover several requirements; the implementation handoff must complete the requirement-to-test matrix for all requirements.

- [x] **T1101** Implement assets/liabilities and ownership shares. Location: `backend/models/ and backend/finance/networth/`. Requirements: F011-FR01, F011-FR06.
  - Done when: Duplicate asset and partial share fixtures produce correct consolidated totals.
  - Evidence: implementation revision, automated results and applicable browser/operational record; currently pending.

- [x] **T1102** Implement household invites/grants. Location: `backend/services/household/`. Requirements: F011-FR02.
  - Done when: Expired/replayed invites fail; membership does not grant account access.
  - Evidence: 2026-11-14, existing `tests/test_stage_j.py::test_T1102_invites_membership_is_not_permission`, `test_T1102_sharing_migration_privacy_and_purge` and `tests/test_stage_j2.py::test_resource_permission_isolation`, `test_unverified_adult_declarations` passed in run A. Reused existing service; no duplicate implementation. Commands/results in `../progress-planning-alloc.md`.

- [x] **T1103** Enforce revocation on every view/export. Location: `backend/controllers/ and tests/`. Requirements: F011-FR02, F011-FR03.
  - Done when: Cached dashboard, chat and queued export deny access after revocation.
  - Evidence: implementation revision, automated results and applicable browser/operational record; currently pending.

- [x] **T1104** Implement protection inventory and reminders. Location: `backend/services/protection/ and frontend/`. Requirements: F011-FR04, F011-FR05.
  - Done when: Missing policy fields remain unknown; reminders require preferences.
  - Evidence: implementation revision, automated results and applicable browser/operational record; currently pending.

- [x] **T1105** Build net-worth and household UI. Location: `frontend/`. Requirements: F011-FR01, F011-FR05, F011-FR06.
  - Done when: Each value shows date/source/share; personal versus shared context is clear.
  - Evidence: implementation revision, automated results and applicable browser/operational record; currently pending.

- [x] **T1106** Evaluate joint ownership and privacy. Location: `tests/household/`. Requirements: F011-FR03, F011-FR06.
  - Done when: Concurrent grant changes, double allocation and private-tax-document access tested.
  - Evidence: 2026-11-14, existing `tests/test_stage_j.py::test_T1106_joint_consolidation_conflicts_and_no_shared_allocation`, `test_T1106_concurrent_grant_changes_and_stale_export`, `test_T1103_revocation_rechecks_view_and_queued_export`, `test_T1103_chat_and_api_never_receive_household_cache` pass in run A. Existing tests live in `tests/test_stage_j.py` rather than a duplicate household suite. Commands/results in `../progress-planning-alloc.md`.

See [requirement-to-task acceptance mapping](acceptance.md) for complete planned coverage and evidence requirements.
