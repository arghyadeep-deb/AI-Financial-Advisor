# Implementation progress

Last updated: 2026-11-05. Baseline commit: `818b219` (working tree uncommitted; nothing pushed).
Status words: **done** (implemented and verified by a test that was run), **partial** (works, but a stated requirement is
not yet met), **blocked**, **unstarted**. Nothing here is marked done on the strength of code alone.

## Stage A — Foundation (feature 001)

| Task | Status | What is true now | What is still missing |
|---|---|---|---|
| T101 dependencies/setup | **done** | `backend_requirements.txt` (UTF-8, pinned), `frontend/requirements.txt` (pinned), `requirements-dev.txt`, `.env.example`, README setup/test commands fixed, `.gitignore` covers `.venv/`, `backups/`, `*.db`. | No hash-locked file; versions are exact pins. `pip-audit` on the pins: no known vulnerabilities (after upgrading PyJWT, starlette, langchain*, anthropic, streamlit, pillow; suite re-run on the new versions). |
| T102 baseline reproductions | **done** | `tests/baseline/` B1–B8. Run against `818b219`: B1, B2b, B4, B5, B5b, B6, B7 reproduced the defects; B2/B8 passed trivially (see handoff). They now pass as regression tests. | B2 (default-secret forgery) cannot be reproduced locally because `.env` supplies a key. |
| T103 migrations / DB wiring | **done** | Alembic 0001 (legacy baseline) + 0002 (money/auth/revisions). Legacy-DB stamp path with backup and row counts. Migration + downgrade + restore exercised on a **copy** of the real local `advisor.db` (8 users, 30 messages preserved). | PostgreSQL 16 (Docker) run on 2026-11-07: `tests/migrations/test_postgres.py` 2 passed (fresh upgrade to head, unique idempotency constraint, two racing profile writers → exactly one wins). Only these 2 tests are Postgres-backed; the rest of the suite runs on SQLite. Legacy-DB stamp path on PostgreSQL is untested. |
| T104 exact money + revisions | **done** | Integer paise columns, `Decimal` at the API edge, NaN/inf/overflow/3-decimal rejection, immutable `ProfileRevision`, compare-and-swap with `expected_revision` (409). | — |
| T105 affordability / unknown / observed-vs-projected | **done** | `engines/cashflow.py` (`cashflow.v1`), FIN-01 and FIN-14 hand-computed tests, unknown credit never defaulted, debt balance vs payment distinct, declared investments never replaced by projections. | Liquid-cash minimum from `financial-rules.md` deferred to feature 002 (needs ledger evidence). |
| T106 agent output validation / status | **done** | `output_guard` runs after agents; canonical numbers overwrite model numbers; surplus-during-deficit, unsupported amounts, named products, income-band tax figures rejected; overall status complete/degraded/partial/failed; superseded runs. | Optimizer named-product filter is a regex denylist (known limitation). |
| T107 frontend wiring | **done** (UI later re-implemented as HTML/CSS/JS, see handoff; Streamlit removed) | Health/Credit/Portfolio forms send edited values as a `scenario`; "unknown credit score" checkbox everywhere; debt-payment field; `expected_revision`; stale/degraded/what-if labels; chat uses `client_message_id` with idempotent fallback; None-safe stats. 6 Streamlit AppTest tests pass. **Real-browser pass done** (local servers, empty model keys, throwaway DB): signup → profile save (unknown credit default) → full analysis (degraded notice, ₹0 SIP, deficit action) → Health form with edited income (what-if + degraded banners; DB shows scenario run, saved profile still revision 1) → chat (degraded deterministic reply). The pass found and fixed one crash (health page with unknown credit score). | Dashboard still shows an allocation pie and an empty wealth chart during a deficit, and a best-card recommendation (product-owner question). Streamlit login is not persisted across a page reload. Portfolio and Credit forms are covered by AppTest only, not by the browser pass. |
| T108 auth | **done** | Argon2id, separate signing key, claim checks, server-side sessions + logout revocation, DB-backed login throttle, single-use hashed reset tokens, legacy hash verify-and-rehash, key rotation list, production config refusal. | No mail provider: reset tokens are not delivered in production-like environments. Throttle is per email only. |
| T109 tenant boundary | **done** | Every route (parametrised over the live route table) rejects missing credentials; two-user object-level tests; foreign resources return the same 404 as missing. | — |
| T110 chat idempotency / fallback | **done** | Unique `(thread_id, client_message_id, role)`; replay; conflict on different text; stream interrupted → no assistant row, retry completes; outage → deterministic reply flagged `degraded`; contradictory reply replaced. 8 tests. | Provider retry bounds are unit-level only; no live-provider timing test. |
| T111 telemetry + evals | **done** | Metadata-only spans, export off unless flag **and** key, payload redactors, hide flags forced; 6 tests (parent/child/exception/stream/export). | `evals/` has 20 offline safety cases (4 profiles × 5 hostile narratives); the first run failed 8 and drove guard fixes. Results in `evals/results/latest.json` (revision, counts). Mocked provider only: says nothing about live-model quality, and the guard binds amounts to the allowed set, not to meaning. |
| T113 auth acceptance | **done** | `tests/auth/` (25) covers forged/malformed/expired/wrong-issuer tokens, legacy migration, throttling, reset, revocation. | — |
| T114 contracts | **partial** | `engines/precedence.py` (`precedence.v1`) + tests; API/analysis/chat/last-analysis agree from one snapshot (`/analysis/last` now returns `snapshot`). | No export/report surface exists yet to compare; ledger sources arrive in 002. |
| T115 numeric edge cases | **done** | NaN/inf/overflow/rounding/binary-float artefacts, corrupted legacy values become unknown (migration test). | — |
| T112 CI, migration/restore, browser, Codex review | **partial** | `.github/workflows/ci.yml` written (tests, Postgres service, `pip-audit`, secret grep). Representative migration + downgrade + restore on a copy of local data. Local `pip-audit` clean, local secret grep clean, real-browser pass done. Full suite: 167 passed, 8 skipped (incl. 12 browser tests). | CI has **not run** (no push). Codex review run via the bridge on 2026-11-07: 7 findings, all fixed with tests (see handoff); round 2 (7 further findings: canonical contribution in simulation, unknown migrated debt/savings blocks affordability, null-safe profile editor, atomic revision-guarded state write, first-message idempotency index (migration 0003), explicit unknown-credit what-if, parser-fallback marked degraded) all fixed with regression tests. Alembic head is now 0003. |

## Later stages
Stages B and beyond (features 002–014) are **unstarted**. Per `implementation-order.md` they wait for Stage A to be
accepted, in particular T112 (browser verification, Codex review, CI green on PostgreSQL).

## Decisions made (routine, reversible)
See `specs/implementation-handoff.md` → "Decisions and deviations".

## 2026-11-09 — Ledger frontend verification

Windows verification in worktree `ui2`, branch `frontend-v2`. In `frontend/app`, ran `npm install` (exit 0; 47 obsolete installed packages removed; npm warned that esbuild's postinstall was blocked), then `npx tsc --noEmit` (exit 0). The first `npm run build` failed because Vite 5's esbuild config loader tried to scan an inaccessible Windows ancestor directory. Renamed `vite.config.ts` to `vite.config.js` and added `scripts/vite.mjs` to load the ESM config directly with `configFile: false`; package scripts use that launcher. `npm run build` then passed: 122 modules, Vite 5.4.11, 809 ms. An accidental invocation from the worktree root failed with ENOENT (no root package.json); the successful build ran in `frontend/app`.

Confirmed `frontend/dist/index.html`, `theme-init.js`, two Geist and eight Newsreader font assets/references. Built CSS references local `/app/assets/` fonts and contains zero external URLs. Vite's warning about the non-module theme-init script is expected: that external file is copied into dist and runs before first paint under CSP.

From the worktree root, with `PYTHONUTF8=1`, ran these commands using `C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe`:

```powershell
& 'C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe' -m pytest tests/web -q -p no:cacheprovider -W ignore
# 75 passed in 216.42s (0:03:36), exit 0
& 'C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe' -m pytest tests -q -p no:cacheprovider -W ignore --ignore=tests/web
# 935 passed, 10 skipped in 543.50s (0:09:03), exit 0
```

No build ran during the browser suite. No tests, backend behavior, finance calculations, CSS, or TSX were changed. The non-browser suite regenerated `evals/results/latest.json`; preserved that output in `.cache/ledger-verification/latest-evals.json` and restored the initially clean tracked file.

Preview: `Get-NetTCPConnection` was denied by Windows; `netstat -ano -p tcp` showed no listener on 8800, so no process needed stopping. Started from the worktree root using:

```powershell
$ledgerRuntime = Join-Path (Get-Location) '.cache/ledger-verification'
Start-Process -FilePath 'C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe' -ArgumentList @('-m','uvicorn','backend.main:app','--port','8800') -WorkingDirectory (Get-Location).Path -WindowStyle Hidden -RedirectStandardOutput (Join-Path $ledgerRuntime 'server.stdout.log') -RedirectStandardError (Join-Path $ledgerRuntime 'server.stderr.log') -PassThru
```

Environment: `APP_ENV=test`, `DATABASE_URL=sqlite:///C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.worktrees/ui2/.cache/ledger-verification/demo.db`, `SECRET_KEY=test-only-signing-key-0123456789abcdef0123456789abcdef`, `LEGACY_PASSWORD_SECRET=legacy-test-secret`, `MAIL_PROVIDER=fake`, `MAIL_LIVE_ENABLED=false`, `NOTIFICATION_EMAIL_ENABLED=false`, `MFA_REQUIRED=false`, `PYTHONUTF8=1`; tracing disabled. Hidden launcher PID 12004; listener PID 38784. `Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8800/app/` returned 200; HTML exactly matched dist and referenced `/app/assets/main-UtXy0O0S.js`. Strict CSP remained present.

Ran `& 'C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe' ledger_screenshots_tmp.py` using Playwright Chromium. Final run exited 0: all ten requested routes in light/dark at 1440×900 and 390×844 (40 primary screenshots), plus 14 mobile bottom captures, six review contact sheets, and `audit.json`, under `design/v2/shots-ledger/`. Reviewed the final contact sheets and representative full-size captures. Zero document overflow, visible text clipping, text contrast failures, inline style attributes, or page errors; minimum content clearance above mobile tabs at page bottom was 23.73 px. No broken screen found, so no CSS/TSX fix or additional affected-test rerun was needed. Stocks/household show their actual pilot-gated/empty states. The mobile landing's decorative sheet extends beyond its container but is clipped; document overflow is zero.

Early capture attempts hit CSP-blocked `wait_for_function` evaluation and captured desktop loading frames; these were replaced using locator assertions, settled viewport captures, and pre/post skeleton checks. Playwright caret hiding was disabled to avoid tool-injected style attributes. The temporary runner was removed after capture. `node --check frontend/app/scripts/vite.mjs`, `node --check frontend/app/vite.config.js`, and `git diff --check` passed.

Path deviation: the requested screenshot destination and demo DB were outside the allowed worktree. Both were placed inside it to honor the explicit all-files-inside rule and filesystem restrictions. No commit, push, or merge performed.


## 2026-11-09 - Backend fixes after Ledger frontend

Owner-authorized backend fixes in `ui2` / `frontend-v2`. Read feature 001, 007,
008 and 010 specs/plans, tax/household specifications, financial rules, agent
controls and privacy contracts before behavior changes. D04/D05/D06 decisions,
free controlled pilot, synthetic-inr-v1-only scope, real-data gates and disabled
billing/providers/live integrations remain unchanged. No commit, push or merge.
No frontend files were edited by this backend pass; pre-existing frontend/build,
web-test and deployment-file changes were left intact.

### Changes and new regression evidence

1. SIP: `engines/investment_engine.py`, `agents/investment_agent.py`,
   `backend/services/output_guard.py`. Independent fund rounding, extra mixed
   NPS contributions and truncating the final cap lost rupees and distorted
   asset shares; omitted small/liquid rows and capped-fund overflow also lost
   money. Use Decimal/integer Hamilton allocation first by class then by fund,
   deterministic input-order ties, keep overflow within class and exclude the
   unaccounted mixed NPS addition. Always inject engine rows into AI success
   results. Preserve the existing whole-rupee contribution boundary. Add
   `rounding_note`; no allocation percentages or tax-service rules changed.
   New `tests/test_ledger_sip_rounding.py` tests:
   - `test_sip_rows_conserve_budget_and_stated_asset_split` (5 cases)
   - `test_sip_largest_remainder_ties_are_stable`
   - `test_sip_unavailable_or_nonpositive_budget_has_no_rows` (3 cases)
   - `test_backend_defensive_sip_cap_conserves_whole_rupees`
   - `test_model_written_sip_rows_are_replaced_by_engine_rows`
   - `test_sip_exact_decimal_string_budget_retains_existing_whole_rupee_boundary`
2. Figures: `backend/services/chat_service.py`, message model properties,
   response schemas, chat/thread controllers. Chat discarded the context
   figures instead of storing a receipt. Add exact string `figures_used` to
   normal responses, final stream events and stored/read messages. Replay
   reads the saved receipt even after a profile change. Profile values and
   partial/stale ledger figures are unverified; missing values stay unknown.
   Ledger/profile mixed provenance is preserved. Fallback receipts omit stored
   analysis figures unused by the rules reply. New tests:
   - `test_figures_used_are_exact_stored_and_replayed` (4 cases)
   - `test_figures_used_without_snapshot_are_empty`
   - `test_ledger_figure_receipt_preserves_mixed_and_partial_provenance`
   - `test_missing_ledger_profile_does_not_invent_emergency_or_credit_figures`
3. Consent: `backend/services/consent_service.py`, platform controller and
   consent model documentation. API permission projection conflated no row
   with an explicit false row. Preserve boolean permission fields and add
   `choices` with never_chosen/null, allowed/true or denied/false; POST adds
   state. Existing rows and fail-closed permission behavior are unchanged.
   `test_consent_never_chosen_allowed_denied_and_owner_isolation` covers the
   append-only transitions, storage and two-owner isolation. The existing
   lifecycle test's exact response assertion now includes the additive fields;
   none of its old assertions were removed.
4. Reply source: same chat service/model/schema/controllers. Only transient
   degraded status existed; conversation reads omitted responder provenance.
   Persist `reply_source` ai/rules_only in existing JSON and expose it on final
   responses and all three owned conversation-read routes. Historical/user
   messages default to unknown without inferring from old degraded status.
   New tests:
   - `test_reply_source_survives_reopen_and_replay` (4 cases)
   - `test_old_message_source_is_unknown_even_with_degraded_status`
   - `test_stream_rejected_answer_persists_rules_only_receipt`
   - `test_ledger_rules_reply_includes_receipt_without_model_call` (2 cases)

Contract: `docs/ledger-backend-contracts.md`. No schema migration is needed:
consent absence already represents unset and message JSON already stores
metadata. No migration, upgrade/downgrade or production database mutation was
performed. No frontend build/browser run is required by the conditional request
because this pass made no frontend change. No npm build ran during any test.

### Commands actually run (worktree root)

The following use the requested repository venv. Red results below were observed
before their corresponding fixes; no failing test was weakened or deleted.

```powershell
& 'C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe' -m pytest tests/test_ledger_sip_rounding.py -q -p no:cacheprovider -W ignore
# Initially 6 failed in 2.30s; repeated 6 failed in 1.48s after an edit script
# aborted before writing. After the fix: 6 passed in 1.20s.
& 'C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe' -m pytest tests/api/test_chat.py -k figures_used -q -p no:cacheprovider -W ignore
# Red: 5 failed, 8 deselected in 7.49s.
& 'C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe' -m pytest tests/api/test_chat.py -q -p no:cacheprovider -W ignore
# Green: 13 passed in 18.15s (figures slice).
& 'C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe' -m pytest tests/api/test_ledger_consent.py -q -p no:cacheprovider -W ignore
# Red: 1 failed in 3.98s.
& 'C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe' -m pytest tests/api/test_ledger_consent.py tests/test_stage_c_platform.py::test_lifecycle_api -q -p no:cacheprovider -W ignore
# Green: 2 passed in 5.09s.
& 'C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe' -m pytest tests/api/test_chat.py -k 'reply_source or old_message_source' -q -p no:cacheprovider -W ignore
# Red: 5 failed, 13 deselected in 8.42s.
& 'C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe' -m pytest tests/api/test_chat.py -q -p no:cacheprovider -W ignore
# Green: 18 passed in 25.58s (reply-source slice).
& 'C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe' -m pytest tests/test_ledger_chat_figures.py -q -p no:cacheprovider -W ignore
# Mixed-source refinement red: 2 failed in 1.71s; green: 2 passed in 1.10s.
& 'C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe' -m pytest tests/test_ledger_sip_rounding.py -q -p no:cacheprovider -W ignore
# Additional cap/AI/zero-budget coverage: 11 passed in 1.40s.
& 'C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe' -m pytest tests/test_ledger_sip_rounding.py -k exact_decimal -q -p no:cacheprovider -W ignore
# Exact-string refinement red: 1 failed, 11 deselected in 1.34s.
$env:PYTHONUTF8='1'
& 'C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe' -m pytest tests/test_ledger_sip_rounding.py tests/test_ledger_chat_figures.py tests/api/test_chat.py tests/api/test_ledger_consent.py tests/test_stage_c_platform.py::test_lifecycle_api -q -p no:cacheprovider -W ignore
# Green: 34 passed in 28.40s, exit 0. Three final chat cases were added afterward
# and are included in the final complete suite below.
```

An earlier full-suite invocation with the command below was deliberately
interrupted (exit 1, no final count) because it predated the last provenance and
exact-input refinements. It is not counted as passing evidence. The final run
uses PYTHONUTF8=1 and all final tests.


```powershell
$env:PYTHONUTF8='1'
& 'C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe' -m pytest tests -q -p no:cacheprovider -W ignore --ignore=tests/web
# 963 passed, 10 skipped in 581.16s (0:09:41), exit 0.
git diff --check
# Exit 0; only pre-existing Windows line-ending warnings.
```

All 28 added regression cases passed in the complete suite: SIP 12, figure
receipts 7, consent 1, reply-source/replacement/ledger rules 8. The ten skips are
eight explicitly public routes excluded from the authentication-required check
and two opt-in PostgreSQL tests (`TEST_POSTGRES_URL` not configured). Existing
SQLite migration tests ran through the normal suite; no new migration exists.
The generated `evals/results/latest.json` was preserved at
`.cache/ledger-backend-fixes/latest-evals.json`, then the initially clean tracked
file was restored byte-for-byte from HEAD. Existing owner/frontend edits were
not restored or overwritten. No build or browser tests were run in this pass
because there were no frontend changes. Final API/UI consumer inspection
confirmed existing named consent boolean reads remain compatible.
