# ops2 progress

Date: 2026-11-15. Branch `codex/ops2`. Backend/synthetic local scope only.
Base commit: `d16a7b111ce2320d54cbeae07d071d0c0e7034f5`; all ops2 changes remain
uncommitted for the owner's worker.
No frontend edits, network calls, real credentials/data, deployment or commits.
No migrations required. Prior privacy/ops, finance and planning/allocation work
was reused. `implementation-progress.md` remains untouched.

Resume review: preserved all partial implementation and evidence files. The old
`ops2-full-backend.txt` ended at 14% without a pytest summary and is **not** a
completed run. A fresh required full run now replaces that incomplete output.
No commit or Git metadata write was attempted during this resume.

The sole tracked deletion is an intentional module-to-package move:
`backend/core/limits.py` -> `backend/core/limits/__init__.py`, required by this
lane's `backend/core/limits/` boundary. Its public imports and reservation API
remain compatible. No data, test or other implementation file was deleted.

## Task status

| Task | Status / files | Executed evidence |
|---|---|---|
| T203 | Complete within synthetic local scope; task checked. Scanner Protocol/verdict/fake and fail-closed boundary; storage fake/exists interface; optional owner-bound expiring signed download policy. `backend/finance/{scanner,storage,storage_fake,download_policy}.py`, parser_runtime and statement service; feature tasks.md. | Resumed focused run: 143 passed including scanner failure/deadline/type/bytes, fake upload, signed owner/document/tamper/expiry/deactivated-owner checks, existing parser rejection/timeout/isolation and graph injection cases. |
| T206 | Complete within local scope; task checked. Fenced failure/retry on existing queue, worker loop, injectable scanner through existing graph; preserved authoritative DB checkpoint. `backend/workers/{queue,statements}.py`, `agents/monthly_finance_graph.py`; feature tasks.md. | Resumed focused run: 143 passed including four-way single-winner claim race, stale failure refusal, backoff, three-attempt cap and restart after committed checkpoint with exactly two staged rows. |
| T0801 | Local mechanism checked as subtask; top-level open for approved retention. Versioned machine inventory and strict resolver in `docs/privacy/data-inventory.json`, `backend/core/data_inventory.py`; docs/privacy/ops2-retention-controls.md; feature tasks.md. Resume adds distinct export/buffer/prompt entries and precise locations/access. | Resumed focused run: 143 passed including ORM and migrated-table coverage, explicit new-model failure, missing-store refusal, negative duration rejection and existing real-store export/purge drill. |
| T0806 | Local controls complete; task checked, real KMS/release controls still blocked. FieldCipher with locally supplied test-key rotation, null preservation and owner/field binding; existing access/audit reused. `backend/core/field_encryption.py`; feature tasks.md. | Resumed focused run: 143 passed including rotation, missing old key, tamper, wrong owner/purpose, null, support audit success/denial/expiry/revoke, MFA and storage/key/restore cases. |
| T0901 | Local definitions checked as subtask; top-level open for clean-deploy verification. Backend-only `deployment/Dockerfile.local`, `deployment/compose.local.yml`; CI timeout increased to 40 minutes; runbook; feature tasks.md. | Compose config validation passed with synthetic env; Docker daemon unavailable. Resumed focused run: 143 passed including migration roundtrip; production-config/migration checks also included in full run. No build/CI pass fabricated. |
| T0903 | Local mechanism complete; task checked, actual budgets/prices require approval. Existing limits API preserved as `backend/core/limits/__init__.py`; atomic first-use SQLite global bucket creation fixed in `backend/core/operations.py`; configurable defaults retained, paid providers disabled; feature tasks.md. | Resumed focused run: 143 passed including first-use owner/global race admitting exactly 10 paise once, no losing-owner consumption; 429/Retry-After, invalid/missing bounds, zero/default budget, deterministic report access and source-cap tests. |
| T0905 | Local experiments checked as subtask; top-level open for ratified targets. Reused existing `tests/load/test_priv_ops_local.py`; new failure/race/restart experiments in `tests/integration/test_ops2_controls.py`; measured machine/fixture details in release evidence; feature tasks.md. | Resumed focused run: 143 passed including both load tests and all integration cases; 25 readers p95 0.044020s; five duplicate uploads p95 0.186028s; exact single import/publication and -1,000,000 paise. Full suite was running concurrently; no capacity claim. |
| T0907 | Evidence/cost document checked as subtask; top-level open for named human owners. `docs/releases/ops2-local-evidence.md`: requirement mapping, observed load/recovery, labelled cost inputs/formula, unknown totals, rollback and residual risks; feature tasks.md. | Resumed focused run: 143 passed; timed local restore 0.983s, one survivor row / 7,654,321 paise and zero deleted-owner rows. Final required backend run in progress. |

## Test runs

All pytest invocations use `..\..\.venv\Scripts\python.exe -m pytest`, with
`-q -p no:warnings -p no:cacheprovider`; all databases are isolated via real
migrations and providers are fake/disabled. No `tests/web` execution.

1. Initial new integration cases: **10 passed in 6.63s**.
2. Broader run: `tests/integration tests/test_stage_b.py
   tests/test_stage_c_platform.py tests/test_stage_c_security.py
   tests/test_stage_g.py tests/test_stage_m_commercial.py tests/privacy
   tests/test_priv_ops_parser.py tests/load`: **119 passed, 5 failed in 120.14s**.
   Fixed changed stable scanner code, missing service-defined inventory model,
   SQLite first-use global-budget deadlock. No existing test weakened/deleted.
3. Intermediate `tests/integration/test_ops2_controls.py -x`: **10 passed,
   1 failed in 9.18s**, same first-use SQLite race before correction.
4. Corrected focused run: `tests/integration
   tests/test_stage_c_security.py::test_bounded_parser_rejection
   tests/test_priv_ops_parser.py
   tests/test_stage_g.py::test_zero_default_and_atomic_owner_global_model_budgets`:
   **26 passed in 16.37s**.
5. Required full command (in progress):
   `..\..\.venv\Scripts\python.exe -m pytest tests --ignore=tests/web -q -p no:warnings -p no:cacheprovider`.
6. Resume focused verification (completed):
   `..\..\.venv\Scripts\python.exe -m pytest tests/integration/test_ops2_controls.py tests/test_stage_b.py tests/test_stage_c_platform.py tests/test_stage_c_security.py tests/test_stage_g.py tests/test_stage_k_mfa.py tests/test_stage_m_commercial.py tests/privacy tests/test_priv_ops_parser.py tests/load -q -p no:warnings -p no:cacheprovider`
   **143 passed in 256.94s (0:04:16), exit code 0**.
   Output: `ops2-resumed-focused.txt`. Includes all 12 new integration test
   instances and existing audit/MFA/quota/lifecycle/parser/load acceptance.
   The required full suite ran concurrently on the same host, so the observed
   p95 figures include that contention. Each DB remains isolated.

Exact per-task test node IDs and dated Evidence lines are in the three feature
task lists. Four local task scopes are checked (T203/T206/T0806/T0903); four
top-level tasks remain open (T0801/T0901/T0905/T0907) with completed mechanism
subtasks and explicit decision/verification gaps. No real-data gate is checked.

## Frontend needed

No UI implementation added. Existing authenticated API contract:

- `GET /statement-formats` returns supported synthetic formats and configured
  file/row/time limits. Show limits and synthetic-only support before upload.
- `POST /statement-accounts/{account_id}/uploads` accepts raw CSV/text bytes
  with `Content-Type: text/csv` or `text/plain` and returns 202 with the
  existing job description. Unsupported media returns 415; oversized/empty
  content returns 413. Poll
  `GET /statement-imports/{id}` for `state`, `checkpoint`, `revision`,
  `error_code`, `error_message`, `allowed_actions`. Scanner errors are
  `scanner_unavailable`, `scanner_timeout`, `quarantined_scan`; display safe
  message and nothing-published state. Only offer server-listed actions.
- `GET /statement-documents/{id}/content` requires bearer auth on every request;
  returns private attachment with no-store/nosniff, wrong-owner 404, expired
  source 410. Optional internal signed policy grants have no public route and
  do not replace authentication; no browser token storage is required.
- Quotas return 429 and `Retry-After: 86400`; show wait/retry guidance and
  preserve access to existing deterministic reports. Dead-letter work requires
  operator recovery; do not invent automatic retry or reset-attempt buttons.

## Blocked

- T0801: owner-approved per-surface retention, backup/journal expiry, legal holds
  and D12 privacy/age/notice applicability. Catalog values are local proposals.
- T0806: real KMS wiring/key custody, operator identity/IAM/TLS and encrypted
  scheduled backup recovery/security sign-off. Local keys are test-generated.
- T0903: owner-approved actual cost/token/storage/rate budget numbers and prices.
  Any paid adapter must enforce upper bounds and reserve each attempt before
  enabling it; legacy paid-provider admission is not claimed complete.
- T0905: representative workload/hardware and owner-ratified p95/capacity/RPO/RTO
  targets. Local service measurements do not establish production capacity.
- T0907: named accountable release/incident/privacy/security owners, routing,
  cost/retention/target ratification and human sign-off. No real-data approval.
- Real scanner product and independently reviewed isolation remain out of scope;
  the supplied scanner is explicitly a synthetic fake with an interface.

## Verification limitations

Docker/Compose syntax checked; Docker daemon named pipe missing and user Docker
config unreadable. No clean image build, container run or hosted CI execution.
Reviewed base/action digests and full transitive dependency artifacts remain
unverified offline. These are local verification gaps, not invented external
provider requirements. Existing legacy thread diagnostics need owner review
before global payload-free-log claims. No other-lane files edited except shared
files explicitly required by these tasks (statement service/storage/runtime,
core global budget, queue/graph and the existing operations CI workflow).
