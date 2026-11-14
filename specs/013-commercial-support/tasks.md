# Tasks — Commercial readiness, subscriptions and customer support

**Planning backlog only.** Build prerequisites and pilot subsets follow [implementation order](../implementation-order.md). Read [spec](spec.md) and [plan](plan.md). Use dependency stages, not numerical task order. A task may cover several requirements; the implementation handoff must complete the requirement-to-test matrix for all requirements.

- [x] **T1301** Record pricing and service policy. Location: `docs/product/`. Requirements: F013-FR01, F013-FR05.
  - Done when: No fabricated pricing assumptions; owner decides tiers and support capacity.
  - Evidence: implementation revision, automated results and applicable browser/operational record; currently pending.

- [x] **T1302** Implement provider sandbox and event machine. Location: `backend/integrations/billing/`. Requirements: F013-FR02.
  - Done when: Replay, signature failure, refund and out-of-order event tests pass.
  - Evidence: 2026-11-14, `tests/billing/test_sandbox.py` (9 passed in 29-pass run B). Fake-only signed events, owner/amount binding, replay/conflict/out-of-order/refund/restore and timeout reconciliation. No real provider or public endpoint. Commands/results in `../progress-planning-alloc.md`.

- [x] **T1303** Implement entitlements and downgrade. Location: `backend/services/entitlements/`. Requirements: F013-FR03.
  - Done when: Downgraded user retains privacy/export access; client flag cannot unlock paid capability.
  - Evidence: implementation revision, automated results and applicable browser/operational record; currently pending.

- [ ] **T1304** Build safe support tools. Location: `backend/services/support/ and frontend/`. Requirements: F013-FR04, F013-FR05.
  - Done when: Request-ID lookup is audited; raw documents require explicit authorized access.
  - [x] Backend scope. Evidence: 2026-11-14, existing `tests/test_stage_m_commercial.py::test_request_lookup_returns_metadata_only_and_is_audited`, `test_raw_document_needs_owner_grant_and_every_attempt_is_visible_to_owner`, `test_expired_and_revoked_grants_refuse_and_are_logged`, `test_other_user_cannot_revoke_grant`, `test_support_routes_require_authentication` pass in run A. UI remains pending; contract in `../progress-planning-alloc.md`.

- [x] **T1305** Implement privacy-safe analytics. Location: `backend/observability/`. Requirements: F013-FR06.
  - Done when: Payload capture shows no financial/customer document fields.
  - Evidence: implementation revision, automated results and applicable browser/operational record; currently pending.

- [x] **T1306** Run commercial acceptance. Location: `tests/billing/ and docs/releases/`. Requirements: F013-FR02, F013-FR06.
  - Done when: Cancellation/refund/restore and unknown-outcome scenarios verified before live payments.
  - Evidence: 2026-11-14, `tests/billing/test_sandbox.py` (9 passed in 29-pass run B); existing `tests/test_stage_m_commercial.py` analytics/downgrade/support checks passed in run A. Acceptance is explicitly the authorized offline fake scope; live payments and provider durability remain blocked. See `docs/releases/planning-alloc-sandbox.md` and `../progress-planning-alloc.md`.

See [requirement-to-task acceptance mapping](acceptance.md) for complete planned coverage and evidence requirements.
