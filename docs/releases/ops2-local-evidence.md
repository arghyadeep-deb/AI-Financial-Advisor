# ops2 local release evidence and cost model

Date: 2026-11-15. Scope: T203, T206, T0801, T0806, T0901, T0903,
T0905, T0907, synthetic backend mechanisms only. Author: Codex; release,
incident, privacy and security approvers: **unknown/unassigned**. No human
sign-off or G2 release approval is claimed. No commit was attempted under the
round-two worktree restriction. The exact run commands and final result are in
`specs/progress-ops2.md`.

Build identity: branch `codex/ops2`, base commit
`d16a7b111ce2320d54cbeae07d071d0c0e7034f5` plus the uncommitted ops2 working-tree
changes listed in the progress file. There is no committed ops2 artifact ID.
Inventory version 1 contains 45 tables and 12 other storage surfaces; schema
coverage is independently checked against the migrated isolated database.

| Requirement | Evidence artifact |
|---|---|
| F002-FR02/13 | Private encrypted storage and fake; signed internal policy tests check owner, expiry, tampering and active account; injected scanner exception through real graph quarantines without rows |
| F002-FR07/13 | Four competing claims have one winner; stale fence cannot retry; three failed attempts dead-letter; fresh DB session recovers committed checkpoint without restaging |
| F008-FR01/06 | Versioned `docs/privacy/data-inventory.json`; model and migrated-table coverage; unknown model/store refuses configuration; real existing lifecycle store drills retained |
| F008-FR05 | Field-level read-old/write-new rotation, wrong owner/field, tamper, absent key and null tests; existing support success/refusal/expiry/revocation metadata audit tests |
| F009-FR01 | Backend-only local Docker/Compose definition; Compose config validation; existing production-config and migration recovery tests; actual container execution unverified |
| F009-FR02/04 | Shared queue retries/checkpoint tests; atomic owner/global quota reservations, invalid/missing bounds, first-use global race, 429 with Retry-After; existing zero-default deterministic/report tests |
| F009-FR03 | Local 25-reader and five-duplicate-upload observations; test fixture hash and machine below; no ratified performance threshold |
| F009-FR06 | Existing isolated restore/export/delete/key drill; exact survivor counts/totals and current journal suppression; no production RPO/RTO |

The initial broader run had 119 passed and five failures in 120.14s. Three
failures exposed the new scanner wrapper changing the stable `quarantined_scan`
error code; that code was restored. Inventory missed service-defined
`profile_onboarding_progress`; its model and explicit entry were added. A new
first-use global reservation race exposed SQLite read-to-write lock upgrading;
the global bucket now uses an insert-on-conflict write before reading. The
corrected focused run passed 26 tests in 16.37s. Existing tests were not changed.

Local experiment environment: Windows 11 build 26300, Intel64 Family 6 Model
198 Stepping 2 GenuineIntel, 24 logical CPUs, Python 3.13.13, isolated migrated
SQLite databases, encrypted local objects, synthetic scanner and no providers.
Physical RAM and host contention were not measured; container/production
hardware is unknown. Fixture: `tests/fixtures/statements/supported.csv`, SHA256
`d40a1ec3885894ec1c56d51c44cf2bc40d017baff63de6baaef57fcab85a342c`.

Initial broader run observations (both load tests passed despite unrelated
failures elsewhere in that run):

| Experiment | Samples / concurrency | Observed p95 | Maximum |
|---|---|---|---|
| Owned immutable report service reads, including wrong-owner denial | 25 / 25 | 0.035336 s | 0.035392 s |
| Same-account identical uploads | 5 / 5 | 0.094089 s | 0.094089 s |

Duplicate uploads produced exactly one document/import and one publication,
two entries and -1,000,000 paise total. These are small local service calls,
excluding HTTP/auth overhead, sustained traffic and representative bank PDFs.
No production capacity claim follows. Ratified targets remain unknown.
The initial local restore drill took 0.742s, with one survivor row totaling
7,654,321 paise and zero deleted-owner rows. It is not a production RTO.

Resume verification on the same machine: **143 passed in 256.94s**, exit code 0,
including all 12 new integration instances and the existing two load tests.
The required full backend suite was also running, so contention differs from
the initial observation. Output: `ops2-resumed-focused.txt`.

| Resume experiment | Samples / concurrency | Observed p95 | Maximum |
|---|---|---|---|
| Owned report service reads | 25 / 25 | 0.044020 s | 0.044865 s |
| Same-account identical uploads | 5 / 5 | 0.186028 s | 0.186028 s |

Duplicate import/publication counts and exact totals remained unchanged. The
resume restore/export/delete/key drill took 0.983s and retained exactly one
survivor row / 7,654,321 paise, with zero deleted-owner rows. These remain local
observations rather than ratified capacity or disaster-recovery targets.

Cost model (all money in integer paise):

| Input | Status / value |
|---|---|
| Owner model daily token/cost cap and global cost cap | Implemented configurable local default: 0; proposed, needs owner approval |
| Upload / analysis / chat / export daily owner limits | Implemented proposed Config defaults: 20 / 100 / 200 / 10 |
| Daily source upload bytes / retained source cap | Implemented proposed defaults: 50 MiB / 100 MiB; excludes DB/export/backup/encryption overhead |
| Source / export / backup retention | Proposed defaults: 30 days / 300 seconds / 30 days; approved policy unknown |
| Retry attempts | Implemented bound: at most three claims; paid-provider retries not enabled |
| Model/OCR attempt prices, output upper bound and actual usage | Unknown; live providers disabled |
| Host, storage, backup, networking, staff, taxes and security cost | Unknown; no paid activity or quotes |
| Monthly completed reports and failed attempts | Unknown; local test sample counts are not monthly workload |
| Monthly total and cost per completed report | Unknown |

Planning equation: monthly total = host + DB + source GiB-time + export
GiB-time + backup GiB-time + sum(cost of **every** provider attempt, including
failed/unknown outcomes) + networking + operations + applicable taxes. Each
summand requires an explicit measured or owner-approved assumption. Do not
treat an unknown as zero. Cost/report is unavailable until the total is known
and completed reports > 0. A zero admission cap does not make hosting free.

Rollback and local configuration: `docs/operations/ops2-local-pilot.md`.
External blockers: approved retention/legal notice, real scanner isolation,
managed keys/IAM/TLS/encrypted backup custody, human operational owners,
budget/price/target ratification and release sign-off. Local verification gap:
Docker daemon unavailable, no container build/deploy or hosted CI run,
base/action digests and transitive offline artifacts not certified. Existing
legacy thread diagnostics still require owner review before a global
payload-free-log claim. No schema migration, frontend changes or real-data
enablement are included.
