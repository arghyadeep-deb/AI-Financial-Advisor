# FUTURE reverse-proxy template (not enabled, not selected, not tested)

2026-11-15. **This is a template for a later hosting decision. Nothing here is
configured, no host or proxy product is chosen, and trust in forwarded headers is
OFF in code and in every shipped launch command.** Do not apply it to the local
pilot, where clients connect directly.

## Today (keep this true)

- `backend/controllers/auth_controller.py` keys the per-IP auth limit on
  `request.client.host` only; the stored key is a digest.
- Uvicorn runs with `--no-proxy-headers` (both Dockerfiles, and the local run
  commands in `pilot-deployment.md` / `priv-ops-pilot.md`). Uvicorn's default
  would trust `X-Forwarded-For` from `127.0.0.1`, so the flag matters even for
  loopback clients. Tests: `tests/integration/test_w5_local_ops.py` and
  `tests/api/test_docs_and_ip_limits.py` (spoofed `X-Forwarded-For`, `Forwarded`,
  `X-Real-IP` and combinations cannot evade or split the limit).
- `scripts/start_local_advisor.py` (outside this lane) launches plain uvicorn
  without the flag; it should add `--no-proxy-headers`. Flagged to the owner.

## Preconditions before trust may ever be turned on

1. A hosting decision, with a proxy under the operator's control that
   **overwrites** (never appends to) `X-Forwarded-For` / `Forwarded` from the
   connecting socket address and strips client-supplied copies.
2. The application is reachable only from that proxy (private network or
   firewall); clients cannot connect directly, so a spoofed header cannot bypass it.
3. The proxy's exact address(es) are known and fixed.

## Template (placeholders in angle brackets; the operator must fill every one)

```text
Trusted peers  : <PROXY_IP_1>[, <PROXY_IP_2>]    # explicit addresses only
Never allowed  : "*", 0.0.0.0/0, ::/0, whole container or VPC ranges "just in case"
Proxy behaviour: set X-Forwarded-For = <client socket address>; drop inbound copies
                 of X-Forwarded-*, Forwarded, X-Real-IP; terminate TLS; add HSTS
App launch     : uvicorn backend.main:app --proxy-headers --forwarded-allow-ips=<PROXY_IP_1>
                 (replace --no-proxy-headers ONLY in that deployment's own command)
```

- Do not set `FORWARDED_ALLOW_IPS=*`. A wildcard lets any client choose its own
  source address and defeats the per-IP limit and any audit that records it.
- When the proxy is trusted, uvicorn rewrites `request.client.host` from the
  forwarded chain; the controller then needs no change. Confirm this with a test
  using a real loopback proxy hop before enabling it, and keep the spoof tests,
  adding a case from an untrusted peer that must still be ignored.
- With several chained proxies, list each proxy address and re-test; otherwise
  all users may appear to share one address and be limited together.
- Keep the published port loopback-only (`127.0.0.1:8000`) behind a host-local
  proxy, or place both on a private network. Never publish `0.0.0.0:8000`.

## Unresolved (owner)

Hosting/provider, proxy product, trusted addresses, TLS and certificate owner,
and who is accountable for the proxy configuration. None are decided.
