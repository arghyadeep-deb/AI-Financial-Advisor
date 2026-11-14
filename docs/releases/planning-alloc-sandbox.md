# Offline commercial acceptance — planning-alloc, 2026-11-14

Scope: T1302/T1304 backend/T1306. No checkout, payment, billing webhook or live
adapter is exposed. `backend.integrations.billing.sandbox` accepts only its own
FakeProvider. Signing keys are supplied by synthetic tests, never configuration
credentials. The state machine cannot grant an entitlement.

Prepared → explicit confirmation → submitted → active or outcome_unknown.
An unknown outcome queries status and cannot submit again. Signed events bind
owner, operation, exact amount and monotonic sequence. Duplicate bytes replay;
changed bytes under an existing event ID conflict. Earlier sequence is ignored.
Cancellation/refund are terminal against reactivation. Failed outcomes remain
failed. Checkpoint/recovery restores operation and event dedupe state for the
offline fake; no production storage durability or actual provider restore claim.

`tests/billing/test_sandbox.py` verifies signature tampering, replay, identity
conflict, out-of-order events, cancellation/refund/restore, ownership and exact
money, confirmation and unknown-outcome reconciliation with exactly one submit.
`tests/test_stage_m_commercial.py` covers downgrade privacy/export/deletion floor,
client entitlement tampering, analytics payload rejection, audited request lookup
and explicit document-grant access/revocation. Actual commands/counts and blocked
live policy/provider decisions are in `specs/progress-planning-alloc.md`.

Executed evidence: 2026-11-14, targeted corrected run **29 passed** (including
all 9 billing tests); required complete backend run **1346 passed, 10 skipped**,
exit 0, in 1267.94 seconds. `tests/web` excluded. Full sanitized output is retained
in `evals/results/planning-alloc-2026-11-14/full-backend.txt`.

Rollback: remove use of the offline fake; there are no public routes, entitlements
or live charges to reverse. Support operations continue to require authenticated
operator controls outside public routes and explicit owner grants for raw evidence.
Live operation requires separate product, provider and release approval.
