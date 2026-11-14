# Local privacy and operations evidence

Date: 2026-11-14. Branch: `codex/priv-ops`. Release disposition: **synthetic local
evidence only; G2/public approval pending**. Named release, privacy, incident and
security owners: **unassigned; human sign-off required**. Migration baseline:
`0232_profile_onboarding_progress`, unchanged. See `specs/progress-priv-ops.md`
for final commands, counts and implementation commit IDs.

Final required backend run on 2026-11-14:
`..\..\.venv\Scripts\python.exe -m pytest tests --ignore=tests/web -q -p no:warnings -p no:cacheprovider`
— **1336 passed, 10 skipped in 1134.98s (0:18:54), exit 0**. PostgreSQL opt-in
and public tenancy exemptions account for declared skips; browser checks were
excluded. The final run repeated local load p95 at 0.034693s (service reads) and
0.096248s (duplicate uploads), and restore/key drill at 2.034s with survivor total
7654321 paise / one row and zero deleted-account financial rows. No backend
failure was reported. This remains local synthetic evidence.

Implementation base `fd2487d`; no lane commit ID exists: sandbox permissions
denied writes to parent repo `.git/worktrees/codex-priv/index.lock`. All changes
remain in the worktree; no push or permission workaround was attempted.

| Requirements | Actual evidence |
|---|---|
| F008-FR01/06 | DB-reflected field inventory plus `docs/privacy/priv-ops-inventory.md`; real schema/store coverage drill; retention/applicability approval pending |
| F008-FR02 | Wrong-password and wrong-owner API checks, private encrypted expiring delivery; retained original bytes and legacy columns included; delivery cannot be created after concurrent deletion; no credentials exported |
| F008-FR03 | Real-store purge, legacy thread ownership, orphan/temp cleanup, retry after failure, suppression without user row, journal isolation; existing DB/object restore drills |
| F008-FR04 | Session revocation, recovery enumeration/rate limits, expired/reset token replay and concurrent single-use tests |
| F008-FR05 | Local ciphertext/key-rotation/tamper/owner denial and bounded support grants/audit tests; real managed keys/IAM/TLS still pending |
| F009-FR01 | Existing production config rejection and fresh/legacy migration round trips; backend CI definition added; Docker/public reproducibility not certified offline |
| F009-FR02 | Existing lease expiry, stale fencing, heartbeat/dead-letter, worker restart, atomic upload/job and quiesced orphan tests |
| F009-FR03 | Two local concurrency observations below; no ratified API/import/availability/RPO/RTO result |
| F009-FR04 | Existing owner/global atomic reservations, zero model defaults and 429/Retry-After tests; paid pricing/adapter admission remains gated |
| F009-FR05 | Existing queue/reconciliation/auth/deletion/worker synthetic alerts; exporter outage leaves ledger untouched |
| F009-FR06 | Existing timed DB/object restore, exact balances, survivor equality and deleted-owner suppression; local runbook and rollback procedure |
| F014-FR02 | Actual isolated child: input/rows/memory/CPU/wall limits, network/process denial, archives refused without decompression; every rejection leaves staged/ledger rows empty |

Local load command:
`..\..\.venv\Scripts\python.exe -m pytest tests/load -q -p no:warnings -p no:cacheprovider`.
Result: **2 passed in 6.08s**. Environment: Windows 11 build 26300,
Intel64 Family 6 Model 198 Stepping 2, 24 logical CPUs, Python 3.13.13,
isolated SQLite, real encrypted local objects, fake scanner/providers.
Fixture `tests/fixtures/statements/supported.csv` SHA-256:
`d40a1ec3885894ec1c56d51c44cf2bc40d017baff63de6baaef57fcab85a342c`.

| Experiment | Samples/concurrency | Observed p95 | What it establishes |
|---|---|---|---|
| Owned report service reads | 25/25 | 0.037506 s | Immutable report reads plus independent wrong-owner denial; excludes HTTP/auth/browser overhead |
| Same-account identical uploads | 5/5 | 0.109000 s | Concurrent duplicate requests resolve to one document/import; one publication, two ledger entries, exact -1,000,000 paise cash movement |

These small warm-process service experiments do not establish 25 HTTP sessions,
five different imports, large PDFs, 50 pages, 10,000 rows, sustained throughput,
ratified p95, public availability or PostgreSQL capacity. Record cold/warm runs,
hardware/memory, larger supported data and approval before claiming those targets.
Windows unbuffered `pytest -s` initially hit an existing cp1252 emoji-print setup
error; normal captured pytest was used, with only sanitized observation output
explicitly exposed. No production code or existing test was weakened.

Cost model: **all prices below are fictional planning inputs, not vendor quotes
or measured costs**. Currency is integer paise. For a scenario of 2,000 completed
reports/month, assume host/DB budget 100,000 paise/month and 2 GiB retained encrypted
objects at 2,000 paise/GiB-month. Subtotal = 100,000 + 2*2,000 = 104,000 paise/month
(INR 1,040), or 52 paise/completed report. This excludes staffing, security review,
backup storage, taxes, networking, OCR and failed-work overhead, whose prices are
**unknown**, so actual total and actual cost/report are **unavailable**.

For an enabled provider the cost numerator must include **every attempt**,
including failed/unknown attempts, token/output caps, OCR pages, encrypted live
and backup GiB-time, export delivery and hosting/operations. Divide that full
numerator by completed reports; if none completed, cost/report is unavailable.
Reserve a verified price upper bound before each attempt, retain failed attempt
charges, enforce global and owner caps and bounded retry/wall time. Never infer
price from missing usage. No provider keys or outbound services are configured
or tested in this lane; deterministic access remains usable with them absent.
The existing reservation helper does not itself guard every legacy provider call;
before enabling paid providers, an owner must choose D07 prices/caps and the
approved adapter must wire admission and enforce its verified bound.

Rollback, parser stop, deletion replay, incident roles and recovery limits:
`docs/operations/priv-ops-pilot.md`. Residual release risks: D02/D03/D07/D12,
unassigned on-call/release owners, scheduled encrypted production backups,
managed key/IAM recovery, real scanner and OS sandbox review, immutable build
artifacts, API/load target ratification and independent security/legal approval.
