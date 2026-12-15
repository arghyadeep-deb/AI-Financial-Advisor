# Advisor V2: capability inventory (brief section 1)

Each capability has one state. The navigation reads these through `frontend/app/src/shell/useShellStatus.ts` and the route table in `frontend/app/src/routes.tsx`. Screens show the same state; they never invent their own.

States: enabled, disabled, unsupported, blocked by missing data, empty, error.

| Capability | Source signal | Current state (pilot) | What the user sees |
|---|---|---|---|
| Statement upload and review | GET /statement-formats (enabled flag) | disabled unless the server enables it; the synthetic import path works when enabled | "Soon" in navigation; the page explains the limit once |
| Monthly report | same as statements | disabled in the pilot build | "Soon"; page says reports are not available yet and what they will show |
| Analysis reports | last saved analysis | enabled once an analysis exists; empty before | Empty state until the first analysis |
| Dashboard | saved profile and last analysis | enabled; needs a profile | Checklist when no profile; populated monthly position after analysis |
| Profile | saved profile | enabled; essentials then optional sections | Stepped onboarding until saved |
| Health score | last analysis (health) | enabled; "not enough information" when inputs are missing | Score with components and missing inputs |
| Portfolio planner | saved profile and analysis | enabled; nothing to invest when eligible capacity is zero | "Nothing to invest" with no allocation, projection or card recommendation |
| Stocks | last analysis (named products gated or no picks) | disabled while named products are gated | "Soon" when gated; page is education only |
| Credit | self-reported score entries | enabled for dated self-reported entries; card matches unsupported | Card matches withheld; backend calculation not built |
| Advisor chat | consent and last analysis | enabled; AI explanation unavailable falls back to fixed rules | "Rules-only text today" in the footer when the AI is unavailable |
| Household | no reliable signal (API answers 404 both when off and when empty) | unknown (no "Soon" tag) | Pilot preview label; creation starts a test-mode inventory |
| Protection | no reliable signal | unknown (no "Soon" tag) | Pilot preview; no adequacy check |
| Reminders | in-app only | enabled; email and push not built | "In-app only" label |
| Recovery (password reset request) | server response | request enabled; email delivery not configured | Message says reset instructions depend on email delivery |
| Privacy notice on sign-up | owner facts | blocked (owner has not supplied facts) | No invented policy text |

## Known gaps
- Landing copy about statement upload is written by hand ("Statement upload is not live yet"); it should read from the statement-formats state so it cannot drift.
- Household and protection have no safe enabled signal; they stay unknown until the server exposes one.
- Card matches need a backend calculation; until then the page withholds them and says why.
