# W5 local operations and privacy evidence (2026-11-15)

Scope: local, fictional data, loopback only, no network, no accounts, no credentials.
Synthetic local evidence only. **No real-data, pilot, legal or release approval.**
Release/incident/privacy/security owners remain unassigned. Production targets,
budgets, retention periods and prices are **unratified**. This supplements
`ops2-local-evidence.md` and `priv-ops-local-evidence.md`; it does not replace them.

## Docker availability (verification dependency)

| Check (2026-11-15) | Result |
|---|---|
| `docker version` | Client 29.5.3 present; **server section absent** |
| `docker info` / `docker image ls` | `failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine ... The system cannot find the file specified` |
| `docker compose version` | v5.1.4 |
| `docker compose -f deployment/compose.local.yml config --quiet` and `-f docker-compose.pilot.yml config --quiet` (placeholder env values) | exit 0, no output: both files parse and interpolate |

No image was built, no container, network or volume was created, and no container or
OS-sandbox test was run. The following remain precise open verification items:
clean image build (needs a populated offline/approved package source), container
start and health, uid 10001 volume permissions, `internal: true` / `network_mode: none`
behaviour, worker confinement, and byte-reproducibility (no base-image or
dependency digests pinned). Topology is documented in
`docs/operations/docker-topology.md` and checked statically by tests.

## Local machine (actual)

Windows 11 Home Single Language 10.0.26300; Intel Core Ultra 9 275HX (24 cores /
24 logical); 31.4 GB RAM; Python 3.13.13; isolated migrated SQLite per test; fake
providers; synthetic scanner. Container and production hardware: **unknown**.
Fixture: `tests/fixtures/statements/supported.csv`, SHA256
`d40a1ec3885894ec1c56d51c44cf2bc40d017baff63de6baaef57fcab85a342c`.

## What exists, with proposed (not approved) values

| Mechanism | Configuration | Default (PROPOSED, fictional local tests) | Tests |
|---|---|---|---|
| Source purge | `SOURCE_RETENTION_DAYS` (1-3650); `backend/finance/retention.py::sweep` | 30 days | `tests/test_stage_c_security.py::test_source_retention_and_orphan_cleanup`; env override and range refusal in `tests/integration/test_w5_local_ops.py` |
| Export link expiry | `EXPORT_TTL_SECONDS` (1-3600); `exports.download` returns 410 | 300 seconds | `test_export_link_expiry_is_separate_from_export_file_deletion` |
| Export FILE deletion | `exports.expire` (sweep); skips unexpired rows and held owners; metadata row kept | n/a | same test: after expiry the link is 410 while the file still exists; only the sweep deletes it |
| Backup retention | `BACKUP_RETENTION_DAYS` (1-3650); new `deployment/recovery.py::prune_backups` deletes only `backup-*.sqlite` files older than the period; dry-run; refuses journal and invalid periods | 30 days | `test_backup_retention_prunes_only_old_named_backups` |
| Backup / restore | `deployment/recovery.py::backup/restore` (journal outside restore set) | n/a | `tests/test_stage_g.py::test_timed_export_delete_restore_and_key_rotation_drill`, `tests/test_stage_b.py::test_export_delete_restore_drill` |

Unchanged: these numbers are labelled proposals; approved real-data retention
(D03/D12) is unknown. `prune_backups` is a local mechanism, not a scheduled job.
Encrypted backups and managed keys are not represented.

## Other checks added in `tests/integration/test_w5_local_ops.py`

- Spoofed `X-Forwarded-For`, `Forwarded`, `X-Real-IP` and a combined set cannot evade
  or split the per-IP login limit; no raw IP or header value is stored.
- **Finding and fix:** plain `uvicorn backend.main:app` honours `X-Forwarded-For` from a
  loopback peer by default. A test on a real loopback socket shows the peer address
  becomes the spoofed value with default flags and stays `127.0.0.1` with
  `proxy_headers=False`. Both Dockerfiles and the local run commands in
  `docs/operations/` now pass `--no-proxy-headers`; a test enforces it. Not fixed (outside
  this lane): `scripts/start_local_advisor.py` still launches uvicorn without the flag.
  Proxy trust is not enabled anywhere; the future template is
  `docs/operations/reverse-proxy-future-template.md`.
- Compose files: loopback-only ports, no privileged/host network, no forwarded-trust
  variable; topology matches the documentation; model/provider budgets zero.
- Metadata-only monitoring: after signup, a request with a secret query value and a
  failed login, none of the unique fictional marker, query value, password or token
  appears in application logs, request metadata (only id/method/route/status/duration),
  health/readiness snapshots, span telemetry or analytics. Limitation: only the
  paths exercised were checked; legacy `ConversationMemory` print diagnostics remain
  an open owner review item from priv-ops.
- Quotas: export daily cap returns 429 with `Retry-After`, reads continue, and model
  cost budgets default to zero.
- Failure drill: an injected storage write failure during export creation leaves no
  request row and no temporary object.

## Bounded local drills: ACTUAL measurements

Commands (worktree root, `..\..\.venv\Scripts\python.exe -m pytest ... -q -p no:warnings -p no:cacheprovider`):

| Experiment | Samples / concurrency | p95 | Max | Run |
|---|---|---|---|---|
| 25 concurrent owned report service reads (incl. wrong-owner denial) | 25 / 25 | 0.035347 s | 0.036826 s | quiet host, load tests alone |
| Same-account identical uploads, exact dedupe | 5 / 5 | 0.096751 s | 0.096751 s | same |
| Same upload drill inside the 67-test combined run (more contention) | 5 / 5 | 0.163227 s | 0.163227 s | combined run |
| Export / delete / restore / key-rotation drill | 1 | elapsed 0.949 s (alone), 0.710 s (combined) | | one survivor row, 7,654,321 paise, zero deleted-owner rows |

Duplicate uploads: exactly one import and one publication, -1,000,000 paise total.
These are small in-process service calls on SQLite: no HTTP/session overhead, no
sustained traffic, no representative bank file, no container. **They establish no
production capacity, RPO or RTO.** Targets/budgets: `proposed_not_ratified`.

Final result lines: `3 passed in 8.33s` (load x2 plus restore drill);
`23 passed in 19.29s` (`tests/integration/test_w5_local_ops.py`);
`67 passed in 64.36s` (integration, load, privacy, parser, API IP-limit and telemetry,
export-expiry, source-retention, timed-drill nodes).

## Remaining external dependencies

Hosting/provider and region; approved per-surface retention and backup expiry and
legal notice (D03/D12); a running Docker engine plus approved offline package source
to verify build and container isolation; reviewed OS sandbox and real scanner;
managed keys, IAM/TLS, scheduled encrypted backups; ratified p95/capacity/RPO/RTO and
budgets; named release/incident/privacy/security owners; reverse-proxy decision and
trusted addresses; owner review of the legacy diagnostic print.
