# Offline local pilot contract

2026-11-15. Synthetic data only. No cloud provider selected. This supplements
the existing privacy/operations runbooks rather than replacing their recovery
procedures. No real scanner, provider, credentials or personal data was used.

`deployment/Dockerfile.local` is a backend-only Python 3.13.9 image definition.
`deployment/compose.local.yml` shares an isolated SQLite volume between the
migration process, API and statement worker. Migration success gates both
consumers; only the API binds localhost port 8000. The worker has no network;
the API network is internal. No cloud or paid provider is configured. Use
`docker compose -f deployment/compose.local.yml --env-file <local-test-env> up
--build` only after the image and dependency artifacts are available locally.
The build itself installs dependencies and must not be run under this task's
no-network rule without a populated approved offline package source/cache.
Supply locally generated test signing/encryption keys; none are included here.
Do not put real credentials in this configuration or use it for real data.

Docker Compose schema validation passed with synthetic environment values using
`docker compose -f deployment/compose.local.yml config --quiet`. Docker warned
that the user-level Docker config is unreadable. `docker image ls` could not
connect to the local daemon (missing named pipe). No build, deployment, image
pull or external CI run was performed. The Python tag and pinned direct
dependencies do not pin the base digest or transitive artifacts: a certified
byte-reproducible build remains unverified. This is an explicit verification
gap, not a missing cloud-provider decision.

The existing `.github/workflows/privacy-operations.yml` runs the full backend
suite excluding `tests/web`, followed by local load observations. Its time
budget is now 40 minutes; the previous 20 minutes was below earlier full-suite
observations. CI uses fake providers from conftest. A workflow definition is
not evidence of a hosted CI run. Action digests and a complete hashed artifact
lock still require a reviewed offline build input set.

Worker failure uses `queue.fail`: only a current unexpired fence can retry,
delay is bounded at 300 seconds, default five seconds, maximum three total
claims including crashed claims. The worker loop waits five seconds between
ticks, logs only a fixed error code and never persists exception payloads.
Exhausted jobs remain dead-lettered for operator inspection. No automatic
attempt reset or publication occurs. Crashes recover through leases and the
existing statement DB checkpoint; this is not a second graph checkpoint store.

Private download policy uses a maximum 300-second encrypted, authenticated
grant bound to authenticated owner, document and purpose. Grant use rechecks
active owner, DB ownership and current source expiry. Grants are optional
internal policy objects; there is no unauthenticated signed-URL endpoint.
Existing authenticated document downloads remain available. Responses must
use `Cache-Control: no-store`; never put grant tokens in analytics or URLs.

The scanner interface requires an adapter-enforced wall deadline. The fake
only rejects synthetic markers; the parser still runs in its bounded isolated
child process. Exceptional, missing, malformed, rejected or late verdicts
cannot authorize extraction. Total scanner plus parser time uses one budget.
An arbitrary future in-process adapter that ignores its deadline can block
its worker: require reviewed external process isolation for any real scanner.
The local fake is never advertised as malware detection.

`backend.core.limits` is now a package with its existing import/API contract.
Owner and global model upper-bound reservations remain one atomic savepoint;
callers must commit admission before each attempted provider call. Defaults
are zero paise and zero model tokens. Missing bounds fail closed; no price is
inferred and unsuccessful/unknown calls cannot refund reservations. No legacy
paid adapter was enabled or represented as protected by this helper.

Rollback: stop the worker and admission, preserve the data volume and journal,
disable synthetic imports, use the existing tested backup/restore procedure
with current suppression replay before reopening access. No schema migration
was added. Never remove the volume or suppression journal as an upgrade step.
