# Planning-alloc lane evidence

Date: 2026-11-14. Branch: `codex/planning-alloc`. Base revision:
`fd2487d67897c9786d1b175b78f67dcd34118959`. No frontend edits, network calls, real
provider integration, real credentials, banking evidence or personal data used.
All fixture identities, reports, signatures and financial assumptions are synthetic.

## Task disposition

| Task | Status / files changed or reused | Executed evidence |
|---|---|---|
| T0607 | Backend evaluation implemented: `tests/planning/test_full_flow.py`, `evals/planning/acceptance-v1.json`; reused full planning/reminder acceptance in `tests/test_stage_d.py`, `tests/test_stage_g.py` | New two persisted-ledger deficit/zero-flow cases pass within run B (29 passed); source golden totals and no positive goal funding, owner isolation and trace marker exclusion. Existing budget, goal, debt, capacity, reminder and concurrent-settlement tests passed in run A. Full-suite evidence below includes reminder worker outage/opt-out tests. |
| T0705 | Backend already implemented in `backend/services/allocation_service.py` and `backend/models/models.py`; no new snapshot implementation | Run A passes `tests/test_stage_e.py::test_owned_allocation_fencing_replay_stale_and_gate`, `test_all_material_vectors_and_expiry_invalidate`, `test_missing_current_inputs_or_assumptions_preserve_history`, `test_shared_FIN14_capacity_and_goals_are_not_reimplemented`; `tests/allocation/test_stage_i_history.py`. Immutable receipts, profile/holdings/suitability/planning/assumption/finance/rule/date invalidation, idempotency, wrong owner. Full task stays open for UI verification. |
| T0706 | Existing deterministic stress/current/cash baseline and held-out tests satisfy backend scenario scope; added `evals/allocation/planning-alloc-method.md` | Run A passes `tests/allocation/test_allocation.py::test_independent_cash_cost_stress_goldens` and `tests/test_stage_e.py::test_held_out_rebalance_family` (four fixture cases repeated). `tests/allocation/` covers unseen exclusions, impossible bounds, liquidity, missing facts, expiry. No historical backtest or calibrated volatility claim. Existing held-out cases are now regression; future blind release set required. |
| T0707 | Existing hard-false gate and API/chat/output guards retained; added `tests/allocation/test_public_gate_contract.py` | Run A passes `tests/portfolio/test_stage_i_advice_gate.py` (both profile states; ordinary and streaming chat plus API); `tests/allocation/test_allocation.py::test_guard_gate_and_no_http_surface`; final suite passes all four new environment gate cases. Named products and public eligibility stay false, regardless of flags. Card publication is withheld; deficit/nothing-to-invest guard tests retained. |
| T1102 | Existing implementation satisfies backend acceptance, no code duplication | Run A passes `tests/test_stage_j.py::test_T1102_invites_membership_is_not_permission`, `test_T1102_sharing_migration_privacy_and_purge`; `tests/test_stage_j2.py::test_resource_permission_isolation`, `test_unverified_adult_declarations`. Expired/replayed invites deny, membership alone grants no accounts, wrong owner denies, tokens excluded from export. |
| T1106 | Existing joint/privacy implementation satisfies acceptance, no changes | Run A passes `tests/test_stage_j.py::test_T1106_joint_consolidation_conflicts_and_no_shared_allocation`, `test_T1106_concurrent_grant_changes_and_stale_export`, `test_T1103_revocation_rechecks_view_and_queued_export`, `test_T1103_chat_and_api_never_receive_household_cache`. Joint shares dedupe; >100% conflicts; shared inventory cannot fund goals; tax/transactions/documents not implicitly shared. |
| T501 | Backend extended: `backend/services/credit.py`, `backend/controllers/pilot_controller.py`, one `ManualCreditEntry.details` model column and migration `0260` | Run B: `tests/credit/test_manual_evidence.py` (12 passed within 29). Existing manual source/date/unknown tests in `tests/test_stage_l.py` passed in run A. Existing `/debts` planning resource supplies debt terms and evidence dates; manual cards supply exact balance/limit/minimum/due date without inferred utilization. UI remains open. |
| T502 | Complete backend tests | Same 12 credit tests: unknown, unverified user reports, stale score/card data, missing limit, distinct bureau scale, exact utilization, invalid values, tenancy and privacy export/purge. `tests/finance/test_credit_unknown_spend.py` and `test_credit_publication_gate.py` in full suite. |
| T507 | Backend manual evidence/discrepancy flow complete, UI pending | Same credit tests: source label/date/scale, opaque evidence reference, user-reported discrepancy state and official dispute handoff, no correction promise, no single normalized trend or eligibility claim. Legacy scale/evidence stays unknown. |
| T1302 | Fake-only event machine added: `backend/integrations/billing/sandbox.py` and `__init__.py` | Run B: `tests/billing/test_sandbox.py` (9 passed within 29): raw-byte HMAC failure, replay/conflicting IDs, monotonic sequence/out-of-order, owner/amount binding, exact paise, confirmation, terminal transitions, cancellation/refund, checkpoint restore and timeout reconciliation without resubmission. No public checkout/webhook route or live provider. |
| T1304 | Existing backend support implementation satisfies acceptance; UI pending | Run A: `tests/test_stage_m_commercial.py`: request lookup audited and metadata only; raw document requires owner-created document-specific unexpired grant; cross-owner create/revoke refused, every read attempt audited, owner log isolated. No new operator privileges or public operator route. |
| T1306 | Offline sandbox commercial acceptance complete; release/live acceptance blocked | Run B billing tests exercise cancellation/refund/checkpoint restore/unknown outcome; run A `tests/test_stage_m_commercial.py` exercises privacy-safe analytics, downgrade privacy floor and client entitlement tampering. See `docs/releases/planning-alloc-sandbox.md`. Checkpoint restore is an offline fake recovery test, not real provider disaster recovery. |
| T1001 | Inventory refreshed: `docs/ux/screen-state-inventory.md` | Contract review against registered backend planning/household/portfolio/platform/pilot/support routes, common empty/loading/partial/stale/error/offline/retry/success and permission/conflict states. Documentation task; no browser pass claimed. Final suite validates referenced backend surfaces. |
| T1006 | Protocol/locale fixtures written, acceptance remains BLOCKED | `docs/ux/planning-alloc-acceptance.md`, `evals/ux/locale-parity-v1.json`; no human completion rate fabricated. Automated docs/fixture contract checks recorded below. |
| T505/T506 | BLOCKED | Partner eligibility, separate bureau/ERI contracts and product/live-flag approval absent. |
| T1404/T1405 | BLOCKED | Approved adapter/layout and OCR/protected-document decisions absent. |

## Tests and run records

All runs use the worktree's prescribed Python venv. No `tests/web` execution.
Environment: Windows PowerShell, Python 3.13 venv, per-test temporary SQLite
databases through real Alembic migrations; provider/model/tracing settings pinned
by `tests/conftest.py`. No model-quality result or external-provider result claimed.

Fixture SHA-256 (versioned synthetic inputs):

| Fixture | SHA-256 |
|---|---|
| `evals/planning/acceptance-v1.json` | `5D3DC2642B233D3328645AA30026B48847EAC1614E4C124BD61BAAB5BB00B376` |
| `evals/ux/locale-parity-v1.json` | `C4F08CBE42A142AF9826988CD76FCE82A135653BA4EDB457B510C0F021E1B987` |
| `evals/allocation/stage-e-held-out-v1.json` | `B8BEEC3CCD9D0708695389942BB9965CFA0A7FB227D40B2CB764A6FA03113563` |
| `tests/fixtures/allocation/synthetic-v1.json` | `2F97C011D62CA08826CA41C9AD19346194944FD8CCBE444AF57B002B42637125` |
| `tests/fixtures/allocation/synthetic-v2.json` | `AF0BBDD3AC64B96F92BB26B51BCC93F42592595D2EBF64FBDF3CE8B5057153F2` |

Focused task evidence counts (overlapping subsets; do not add these as separate
suite totals): T0607 **2** new planning tests pass; T0705 **5** snapshot/history/
capacity tests named above pass; T0706 **3** named golden/constraint/held-out tests
pass (the held-out test checks **4** cases, each repeated); T0707 **3** named
existing gate test instances pass plus **4** new environment instances in the
final suite; T1102 **4** named invite/grant/adult/privacy tests pass; T1106 **4**
named joint/privacy/revocation tests pass; T501/T502 **12** credit tests pass;
T507's **2** named discrepancy/stale tests are included in those 12; T1302/T1306
**9** billing tests pass; T1304 **5** named support authorization/audit tests pass.
T1001 is a reviewed documentation contract (automated count N/A); T1006 has
**0** observed participant or human locale acceptance sessions and remains open.

Run A:
```
..\..\.venv\Scripts\python.exe -m pytest tests/credit tests/billing tests/test_stage_l.py tests/test_stage_m_commercial.py tests/test_stage_j.py tests/test_stage_j2.py tests/test_stage_d.py tests/test_stage_e.py tests/allocation tests/portfolio/test_stage_i_advice_gate.py -q -p no:warnings -p no:cacheprovider
```
Result: **288 passed, 1 failed, 153.51s**. The single failure was the new
credit migration test's synthetic INSERT omitting `users.full_name`; corrected
the fixture, without weakening a test or changing application requirements.
Full output: `evals/results/planning-alloc-2026-11-14/targeted-initial.txt`.

Run B (after correction):
```
..\..\.venv\Scripts\python.exe -m pytest tests/credit tests/planning tests/billing tests/api/test_telemetry.py -q -p no:warnings -p no:cacheprovider
```
Result: **29 passed, 26.04s**. Includes clean/legacy migration upgrade,
empty-evidence downgrade, explicit refusal to delete saved evidence, forward
recovery, privacy export and purge. `0260` uses actual Alembic revision `0232`
(file `0232_profile_onboarding_progress.py`) as its parent. No existing migration
edited. Model/controller changes are required parts of this lane's credit task;
no another-lane capability was reimplemented or frontend file edited.
Full output: `evals/results/planning-alloc-2026-11-14/targeted-corrected.txt`.

Final required backend run:
```
..\..\.venv\Scripts\python.exe -m pytest tests --ignore=tests/web -q -p no:warnings -p no:cacheprovider
```
Result: **1346 passed, 10 skipped in 1267.94s (0:21:07)**; process exit code **0**.
Full output: `evals/results/planning-alloc-2026-11-14/full-backend.txt`.
The skips are the intentionally public endpoint cases in
`tests/api/test_tenancy.py` and the optional PostgreSQL migration test with no
`TEST_POSTGRES_URL`. No failures, including no unrelated failures. All new
planning/credit/billing/gate tests and the existing lane acceptance run in this
final suite. No browser, live provider, real participant or locale release result
is implied. Test-generated `evals/results/latest.json` was restored from the clean
base after the run; its final diff is empty. Final `git diff --check` passes.

Completion summary: T0607/T0706/T0707/T1102/T1106/T502/T1302/T1306/T1001
completed within the authorized backend/synthetic/documentation scope.
T0705/T501/T507/T1304 have tested backend completion subcheckboxes while their
feature-wide checkboxes stay open for frontend verification. T1006 remains open
for observed human results; T505/T506/T1404/T1405 remain blocked as detailed below.

## Frontend needed

- **T0705:** Authenticated `GET /allocation-assumptions`, `POST /allocation-scenarios`,
  `GET /allocation-plans/{id}`. Request fields: `expected_revision:0`,
  `idempotency_key`, `reason`, `expected_profile_revision`,
  `expected_holdings_revision`, `expected_suitability_revision`,
  `expected_planning_vector`, `assumptions_accepted:true`,
  `eligible_liquid_paise`; optional exclusions, liquidity floor/deadline and
  shared `planning_capacity` use `backend/schemas/portfolio.py::AllocationScenario`.
  Display frozen `inputs` (finance, holdings, suitability, assumptions,
  policy_register, planning vector), allocation status/reasons,
  comparison/baseline/stress/cost unknowns, `stale`/`stale_reasons`, and
  `public_eligible:false`, `named_products_eligible:false`. Assumptions must be
  visible before draft confirmation; stale receipt must retain historical numbers.
  `POST /allocation-proposals` remains `status:gated`; no execution action.
- **T501/T507:** Extend existing `POST /credit/manual` with optional `scale_min`
  (default 300), `scale_max` (default 900), `evidence_reference` (opaque local
  label, not raw report/URL), `discrepancy`, `cards` (max 20: label,
  nullable exact `balance_paise`, positive nullable `limit_paise`, nullable
  `minimum_due_paise`, nullable ISO `due_date`). Existing score, bureau_label,
  ISO as_of stay supported. Source is always server-set `user_reported`.
  `GET /credit/manual` keeps `{latest,history,provider}`. Each observation includes
  verification, scale, evidence, discrepancy status/next action, nullable
  dispute_route, cards with source/date/status and nullable decimal-string
  utilization_percent; trend and loan_eligibility remain null. Display unknown
  rather than zero, stale after >90 days, no merged bureau-scale chart or
  verification badge. `/debts` and immutable `/debt-scenarios` show user-declared
  terms/evidence dates and incomplete terms; they never approve borrowing.
- **T1304:** `POST /support/grants` `{document_id,hours:1..72}` -> 201
  `{id,document_id,expires_at,revoked,used}`; POST
  `/support/grants/{id}/revoke` returns the same envelope;
  `GET /support/access-log` returns owner-only
  `{id,action,target,reason,outcome,at}[]`. Show explicit one-document temporary
  access choice, expiry/revoke control and audit list; attachments off by default.
  Request-ID lookup is operator metadata-only, not a public UI privilege.
- **T1004:** Other worker owns keyboard/screen-reader smoke, chart text summaries
  and 360/768/1440px checks. Required screen states and flow inventory are in
  `docs/ux/screen-state-inventory.md`; no browser suite run by this lane.

## Blocked

- **T505:** Need named authorized bureau and ERI partners, eligibility and permitted
  actions, distinct scopes/confirmation/callback/acknowledgement contracts,
  retention, credential handling, incident/exit owner and partner sandbox evidence.
- **T506:** Need separate product and independent review approval per live flag,
  documented limitations, rollback and revocation checks. No flags enabled here.
- **T1404:** Need an explicitly approved bank/account/layout version and authorized
  sanitized or synthetic held-out layout-family fixtures with independent exact
  fields/balance reconciliation and support-matrix owner acceptance.
- **T1405:** Need product decision on protected PDFs/OCR provider/local runtime,
  critical-field confidence/review policy, password lifecycle and any external
  data-sharing approval. No invented OCR capability or live sharing.
- **T1006:** Need observed novice sessions (five or approved equivalent), actual
  completion/assistance/issues/rechecks and named reviewer; Hindi/Hinglish also
  need human-reviewed amount/source/date/error parity and comprehension evidence.
- **007 public release:** D05 assumptions parameter validation and separate public
  applicability decision remain pending; no reviewer appointed. Gate proof is
  complete only as a closed-gate safety task, not release permission. A new blind
  release evaluation and licensed point-in-time data are required for any backtest.
- **013 live release:** Need owner-approved pricing/tier/refund/support/legal
  policy, provider selection/contract and security/incident owners. Offline fake
  acceptance does not authorize payments or production recovery claims.
- **Commits:** `git add` and `git commit` both fail: cannot create
  `.../AI Advisory/.git/worktrees/codex-plan/index.lock` (Permission denied).
  Shared repository metadata lies outside the writable worktree; approval policy
  is never. No push/amend/force/deploy attempted. All modifications remain local
  and uncommitted; no staged-files or commit-success claim.

## Release limitations

Backend synthetic acceptance is not browser, novice, PostgreSQL, model-quality,
licensed-data, legal or public/paid release sign-off. Exact pass counts evidence
only the executed fixtures. No existing tests were deleted or weakened.
Product analytics has no runtime capture call or external exporter in this build;
only the offline allowlist utility is exercised. Its 500-event memory buffer is
not an approved production retention/choice policy; enabling instrumentation
requires the separately blocked commercial policy decision.
