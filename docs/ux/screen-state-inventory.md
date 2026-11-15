# Screen and state inventory (T1001)

Source of truth for what each screen shows and how it fails. A screen is only listed as enabled if the feature is on by default in the free pilot. Anything behind a sandbox flag appears only when its backend flag is on and otherwise shows the "not available yet" notice. Updated 2026-11-08 against the former plain-JS UI (`frontend/static`, since removed in favour of `frontend/app`).

Common states for every signed-in screen: **loading** (page renders after its first request), **session ended** (401 -> back to log in with a message), **offline / server error** (red banner with the server text or "Cannot reach the server"), **nothing yet** (an empty-state illustration with the next step), **feature unavailable** (blue notice; other tools keep working).

| Route | Purpose | Enabled by default | Specific states |
|---|---|---|---|
| `#/` landing | Explain the product | yes | signed-out only |
| `#/login`, `#/signup` | Authentication | yes | wrong credentials (generic message), throttled (429 wait message), weak password, MFA code step when MFA is on |
| `#/dashboard` | Summary of the last analysis | yes | no profile yet (go to profile), no analysis yet, **stale** (profile changed since), **degraded** (AI unavailable: fixed-rule numbers only), nothing to invest (deficit: no plan, projection or card) |
| `#/profile` | Income, expenses, debts, goals | yes | unknown stays unknown (empty field -> unknown, never 0), revision conflict (409: reload, input kept) |
| `#/health` | Health score and what-if | yes | not enough information, what-if banner (saved profile unchanged), stale |
| `#/portfolio`, `#/stocks` | Holdings and market view | yes (labelled educational) | no named products for personal recommendations, stale prices labelled |
| `#/credit` | Credit score entry and card matches | yes | no score on record (never guessed), score current / **stale (over 90 days)** / unknown, bureau lookup "not available yet", no card matches when nothing is spare |
| `#/reports` | Older analysis reports | yes | none yet |
| `#/statements` | Add account, upload, CSV column mapping, review | needs synthetic-statement gate (pilot sandbox) | unavailable notice, waiting to be read, **needs review**, balance mismatch (cannot import), balances unverified (acknowledge), unsupported scanned/PDF/photo message, preview problems listed by line, possible duplicates warned |
| `#/monthly` | Monthly report from confirmed entries | same gate | no accounts, no report yet, **stale** (accounts changed), coverage gaps warned, spending above money in (no investable amount suggested), comparison unavailable, net worth unavailable |
| `#/chat` | Ask the advisor | yes | streaming interrupted (retry), model unavailable (fixed-rule answer), thread switch while streaming blocked |
| `#/settings` | Sessions, password, consent, preferences, export/delete | yes | consent off -> model not used, other sessions revoked, export / deletion receipt |
| Planning, reminders, household | Budgets/goals/debt, in-app reminders, household and net worth | built in lane N | each shows the unavailable notice when its backend flag is off |

## Hidden or deferred (not in navigation)

Tax drafting and allocation sandboxes (flags default off; refused in production-like environments), live bank or bureau integrations (no provider), paid billing (deferred), OCR (deferred), email delivery (off), Hindi/Hinglish (not released).

## Failure handling rules

1. Never show a number the server did not provide; unknown renders as "unknown".
2. A stale or degraded result always carries a banner saying why.
3. A conflict (409) keeps what the user typed and asks them to reload; nothing is overwritten silently.
4. Text from users, files or models is shown as plain text only.

## Backend inventory refresh — 2026-11-14 (T1001)

This is a screen contract, not a browser verification record. Capability/feature
flags and authenticated responses determine availability; an entitlement alone
does not enable a sandbox. Shared state requirements apply to every row:
empty → explain next input; loading → bounded pending status; partial → list
missing sources; stale → show revision/date and request revalidation; error →
preserve draft and show request ID; offline → keep draft and retry; 401 → sign in;
404 → uniform unavailable/unauthorized; 409 → reload revisions while retaining
draft; 422 → field corrections; 429 → wait; success → saved revision or receipt.
These states are required UI behavior and must not be read as observed results.

| Screen / context | Backend surface | Domain states and next action |
|---|---|---|
| Sign in / security | auth, MFA, password reset and sessions | invalid/expired/replayed token; generic recovery response; enroll/verify/recover; revoked session returns to login |
| Onboarding / profile | `/profile`, onboarding progress | essential-only/optional unknown; resumable owner draft; stale revision retains typed values; synthetic demo clearly labelled and isolated |
| Dashboard / health / reports | analysis and `/finance-snapshot` | no evidence; incomplete coverage; profile or ledger source; stale revision; deterministic fallback; deficit suppresses contribution/card pitch |
| Transactions / documents | statement accounts, uploads, import review and manual/split routes | queued/running/review/rejected/cancelled/failed/completed; unsupported layout, scanner unavailable, reconciliation mismatch; explicit review/reprocess; original source retained |
| Monthly | monthly report routes | selected scope, unknown coverage/classification, current versus stale, restatement labelled; cash movement distinct from spending; source drill-down keeps filters |
| Budget / bills | `/budgets`, `/obligations`, `/obligation-candidates`, `/planning/vector` | candidate requires confirmation; variable/annual/paused/settled; budget revisions/archive; overspend and opt-in rollover; split sum error |
| Goals / debt | `/goals`, `/goal-plans`, `/planning/capacity`, `/debt-scenarios` | unknown capacity; explicit forward assumptions; shortfall/past deadline; missing/floating debt rate; negative amortization; scenarios cannot change loans |
| Portfolio / allocation preview | holdings/valuation/suitability, `/allocation-assumptions`, `/allocation-scenarios`, `/allocation-plans/{id}` | owner-confirmed unverified holdings; missing quote/basis/liquidity; suitability conflicts; infeasible/insufficient_data; immutable historical plan with stale reasons and assumptions; public proposals gated |
| Manual credit | `POST/GET /credit/manual` | unknown/current/stale; source, date, scale and unverified label; missing limit means unavailable utilization; discrepancies require issuing-bureau review; no eligibility or combined trend |
| Household / net worth / protection | capability endpoints; households/invites/grants; networth/policies | disabled/empty/data; adult invite/accept; expired/consumed token; membership without data rights; explicit resource/permission grants; revoke and export reauthorization; partial ownership and unknown policy facts |
| Tax preview | tax sandbox endpoints | disabled outside sandbox; evidence missing/conflicting; supported synthetic case only; immutable stale draft; no filing or automatic document sharing |
| Education / research | education and knowledge routes | only approved current sourced material; stale/conflicting/unavailable; abstain on unsupported claims; no named-product advice bypass |
| Chat | `/chat`, `/chat/stream`, threads | unavailable model/consent, interrupted stream, duplicate logical turn, stale facts, guarded response replacement; no trade/payment/filing tools |
| Preferences / notifications | `/preferences`, `/notifications` | opted out, quiet hours/deferred, delivered/suppressed; channel verification; safe reminder copy and event dedupe |
| Privacy / support / billing | privacy export/deletion/receipt; `/support/grants`, `/support/access-log`; `/billing/entitlement` | queued/ready/expired export; held or completed deletion; one-document expiring/revoked grant with audit; billing disabled; no payment request |

Flows: sign in → resume onboarding or isolated demo → supported-format check →
upload/status → review/correct → report/source inspection → optional planning.
Edit evidence → old derived result visibly stale → revalidate into a new result.
Household invite → explicit adult acceptance → no access → resource grant →
shared summary → revocation denies subsequent view and queued export. Support
request ID → metadata-only operator lookup → optional owner document grant →
owner-visible access log → revoke. Accessibility execution belongs to T1004;
participant/locale acceptance is tracked in `planning-alloc-acceptance.md`.
