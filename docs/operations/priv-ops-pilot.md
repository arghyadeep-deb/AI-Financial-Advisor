# Local pilot operations and recovery

2026-11-14. Default target: an isolated local/Docker synthetic pilot. No cloud
provider, account, credential, public ingress or paid service is required.
Existing `Dockerfile`, `docker-compose.pilot.yml`, pinned
`backend_requirements.txt`, and `.github/workflows/ci.yml` remain the deployment
inputs. This lane adds `.github/workflows/privacy-operations.yml` for backend
checks without browser dependencies. No container build or CI execution was
performed during this offline lane; historical Docker observations are in
`pilot-deployment.md`. Base image/action tags and transitive dependency locks need
immutable pinning/review before a reproducible public release is claimed.

For a clean local synthetic environment, use an unused directory with an isolated
SQLite `DATABASE_URL`, `APP_ENV=local`, generated test-only signing/storage keys,
private storage and an independent suppression journal. Do not use the repository
database. Keep all provider keys absent and fake mail enabled. Run
`python -m backend.core.migrations_runner upgrade` before the API. The migrated
schema is `0232_profile_onboarding_progress`; this lane adds no migration. Start
the API with `uvicorn backend.main:app --host 127.0.0.1 --no-proxy-headers`; inspect `/health` locally.
The fresh/legacy migration tests exercise clean upgrade, downgrade and recovery.
Production configuration tests reject missing/placeholder keys and unsafe DB/CORS
settings. They do not establish TLS or production isolation.

Use the existing `backend.workers.statements`, `backend.workers.notifications`
and `backend.workers.operations` ticks under an operator supervisor; the supplied
Docker compose API alone is not worker supervision. Run
`python -m backend.observability.health` using the same isolated DB/journal.
Readiness needs recent worker timestamps and DB/journal availability. Health
alone cannot establish scanner availability or financial correctness.

| Incident | Role / severity | Action and recovery condition |
|---|---|---|
| Queue stale / exhausted | operations / warning, escalate if sustained | Inspect leases and supervisor; retry the original logical key, never edit ledger rows; stale fences must remain denied |
| Worker or DB unavailable | operations / critical | Keep new work closed; restore connectivity, migrate if required, run worker ticks and readiness before reopening |
| Reconciliation blocked | finance operations / critical for parser regression | Stop imports for affected format/version; preserve old reports; inspect synthetic fixture regression, forward-fix and explicitly reprocess |
| Deletion stale | privacy operations / critical | Preserve independent suppression; inspect lawful hold or retry failure; run operations/resume hook until live_complete; never report backup_expired |
| Exporter outage | operations / warning | Drop metadata export, keep core processing working; no raw-payload fallback logging |
| Quota or model budget spent | operations / warning | Respect 429/Retry-After; preserve owned reads and deterministic reports; do not reset counters to admit retries |
| Key compromise | security operations / critical | Revoke sessions, block affected access; rotate signing/storage keys with overlap; test new-key recovery before removing old keys/backups |

These are responsibility roles, **not assigned people or an on-call rotation**.
Named human owners, routing, incident communications and escalation approval are
release blockers. No notifications were sent by this lane.

Restore drill: stop access; select an unused destination; retain the current
journal outside all restore sets; restore a consistent DB plus encrypted objects
into isolation. `deployment.recovery.restore` refuses the journal as source or
destination, verifies SQLite integrity, replays suppression and purges suppressed
owners with the real hooks before returning. Do not serve on any exception.
Compare schema, row counts, integer totals, survivor export equality and foreign
owner denials. Record elapsed time; keep current journal/holds through retries.
The local helper neither schedules nor encrypts DB backups and does not claim
PostgreSQL RPO/RTO. TLS, encrypted scheduled backups, filesystem/IAM, managed-key
custody/rotation and production restore are pending operator decisions/drills.

Rollback: stop new imports and paid adapters; retain immutable source/report
versions, DB and journal. Prefer previous compatible application image plus a
forward schema fix. Exercise destructive schema downgrades only on isolated
copies; do not downgrade the suppression journal or reset cost counters. Real
financial evidence must never be deleted to recover a deployment.

Parser child policy is recorded in `deployment/parser-policy.json`. Linux kernel
limits or Windows Job Object enforce 256 MiB memory and five CPU seconds; the
parent enforces configured wall time. The child rejects archives without
decompression, writes no source temp files, scrubs inherited credentials and
denies Python socket/process operations. These controls plus a fake scanner are
for synthetic CSV. A reviewed OS sandbox/egress policy and actual approved scanner
are required for hostile real files; no scanner product is represented here.
