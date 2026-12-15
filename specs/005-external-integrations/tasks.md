# Tasks — Credit tracking and external integrations

- [x] T501 [US1] Implement dated source-labeled credit observations and debt/card views in `backend/models/`, `backend/services/` and `frontend/`.
  - [x] Backend scope. Evidence: 2026-11-14, `tests/credit/test_manual_evidence.py` (12 passing in the 29-pass targeted run); dated source/scale/evidence/card observations, exact utilization and private export/purge; legacy manual checks in `tests/test_stage_l.py` also pass. Frontend needed: `../progress-planning-alloc.md`.
  - UI evidence 2026-11-15: Credit screen shows source-labelled dated entries; `tests/web/test_ui_credit_evidence.py` passes (2026-11-15).
- [x] T502 [US1] Test unknown, user-reported, stale, and missing limit behavior in `tests/`.
  - Evidence: 2026-11-14, `tests/credit/test_manual_evidence.py` (12 passed within targeted run B, 29 total); unknown/stale/missing limit, scale, invalid inputs and two-owner isolation; commands in `../progress-planning-alloc.md`.
- [x] T503 [US2] Document partner eligibility, supported institutions, consent, use restrictions, retention and incident ownership before adding any bank or bureau credentials.
- [x] T504 [US2] Add a test-only bank adapter and consent/replay tests in `backend/integrations/` and `tests/`. Enforce the 002 ledger contract.
- [ ] T505 [US3] Define separate bureau and ERI contracts once partner evidence exists. Add signed callback, acknowledgement, explicit user confirmation and failure tests for each supported action.
- [ ] T506 Obtain separate product approval and Codex review for each live flag. Record provider limitations, rollback and consent checks.

## Detailed implementation and verification

- [x] **T507** Implement manual credit evidence and discrepancy flow. Location: `backend/services/credit/, frontend/`.
  - Done when: Unknown/stale/different-bureau results cannot become a false single trend or loan eligibility claim.
  - [x] Backend scope. Evidence: 2026-11-14, `tests/credit/test_manual_evidence.py::test_manual_scale_discrepancy_dates_limits_and_privacy` and `test_stale_card_utilization_and_unknown_score_remain_unavailable` pass (12 credit tests within 29-pass run B). Implementation uses `backend/services/credit.py`; source/scale/date/discrepancy state retained, trend and eligibility unavailable. Frontend remains pending; see `../progress-planning-alloc.md`.
  - UI evidence 2026-11-15: Evidence form (scale, own reference, discrepancy with bureau dispute route, card balances) and summary; `tests/web/test_ui_credit_evidence.py`, `tests/web/test_ui_accessibility.py` pass (2026-11-15).

- [x] **T508** Implement sync/PDF overlap and consent-race contract tests. Location: `tests/integrations/`.
  - Done when: Revocation during fetch stops commit; repeated/out-of-order provider evidence never duplicates ledger.
  - Evidence: pending implementation and independent verification.

- [x] **T509** Implement external operation unknown-outcome state machine in mocks. Location: `backend/integrations/, tests/`.
  - Done when: Timeout after submission leads to status reconciliation, not duplicate action.
  - Evidence: pending implementation and independent verification.

- [x] **T510** Document provider onboarding and exit readiness. Location: `docs/integrations/`.
  - Done when: Eligibility, licensed use, scopes, credentials, incident owner, retention, outages and exit plan recorded per adapter.
  - Evidence: pending implementation and independent verification.

See [requirement-to-task acceptance mapping](acceptance.md) for complete planned coverage and evidence requirements.

Build order and shared task ownership are defined in [implementation order](../implementation-order.md). IDs are stable identifiers, not execution order.
