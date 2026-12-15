# Local pilot Docker topology

2026-11-15. Fictional data, loopback only. Describes what the two compose files
DEFINE. **No container was built or run on the machine that produced this
document**: the Docker client is installed but the Docker Desktop engine was not
running (see `docs/releases/w5-local-ops-evidence-2026-11-15.md`). Everything
below is checked statically by `tests/integration/test_w5_local_ops.py`
(compose parsing), not by a running stack.

## A. `deployment/compose.local.yml` (backend only, SQLite, synthetic)

| Service | Image / command | Network | Volumes | Exposed |
|---|---|---|---|---|
| `migrate` | `deployment/Dockerfile.local`; `python -m backend.core.migrations_runner upgrade`; runs once | `network_mode: none` | `pilot:/data` | nothing |
| `app` | same image; `uvicorn ... --host 0.0.0.0 --port 8000 --no-proxy-headers` (all container interfaces, which are internal to the container) | network `local` (`internal: true`: no outbound route) | `pilot:/data` | host port `127.0.0.1:8000` only |
| `worker` | same image; `python -m backend.workers.statements --loop` | `network_mode: none` | `pilot:/data` | nothing |

| `operations` | same image; a 60-second loop of `backend.workers.operations` and `backend.workers.notifications` | `network_mode: none` | `pilot:/data` | nothing |

- `app`, `worker` and `operations` start only after `migrate` exits successfully.
- One named volume `pilot` holds `/data/advisor.db`, `/data/private` (encrypted
  source and export objects) and `/data/journal/suppression.db`. The suppression
  journal shares a volume with the database in this local layout; a restore drill
  must still treat the journal as OUTSIDE the restore set (`deployment/recovery.py`
  refuses it). A real deployment must keep it on separate storage.
- Environment (shared anchor): `APP_ENV=local`, synthetic statements enabled,
  `MODEL_DAILY_COST_PAISE`, `GLOBAL_MODEL_DAILY_COST_PAISE`, `MODEL_DAILY_TOKEN_LIMIT`
  all `0`, `MAIL_PROVIDER=fake`, `MAIL_LIVE_ENABLED=false`, tracing off.
  `SECRET_KEY`, `STORAGE_KEYS_JSON`, `STORAGE_ACTIVE_KEY` have no default: supply
  locally generated test values at run time; none are in the repository.
- No database server, reverse proxy, scanner, mail, model or object-store container.
  Parser isolation is the in-image subprocess described in `parser-isolation.md`.

## B. `docker-compose.pilot.yml` (single host, PostgreSQL; template for later)

| Service | Image | Network | Volumes | Exposed |
|---|---|---|---|---|
| `db` | `postgres:16` | default project network | `dbdata` | none (no `ports`) |
| `migrate` | root `Dockerfile`; upgrade then exit | default project network | none | none |
| `operations` | root `Dockerfile`; 60-second loop of the operations and notification workers | default project network | `private`, `journal` | none |
| `app` | root `Dockerfile` (includes built web UI); `APP_ENV=production` | default project network | `private`, `journal` | host `127.0.0.1:8000` only |

- Production-like config checks apply (strong `SECRET_KEY`, exact CORS origin,
  API docs disabled). `BILLING_MODE=free_pilot`; live mail off.
- Nothing is public. As the file comment says, a TLS reverse proxy must sit in
  front; see `reverse-proxy-future-template.md` (not enabled, no hosting chosen).
- Containers run as non-root uid 10001. The root `Dockerfile` builds the frontend
  (needs the npm registry), so a build needs network that this task did not use.

## Invariants kept by tests

- every published port is bound to `127.0.0.1`;
- no `privileged`, no `network_mode: host`, no `FORWARDED_ALLOW_IPS`;
- both Dockerfiles launch uvicorn with `--no-proxy-headers` and no
  `--forwarded-allow-ips` (uvicorn's default would otherwise honour
  `X-Forwarded-For` from a loopback peer; demonstrated on a real loopback socket);
- model/provider budgets default to zero; offline/rules-only paths stay available.

## Not verified here

Image build, container start, health check, volume permissions for uid 10001,
inter-container isolation (`internal: true`, `network_mode: none`) and
published-port behaviour on Docker Desktop. Base image digests and transitive
dependency hashes are not pinned.
