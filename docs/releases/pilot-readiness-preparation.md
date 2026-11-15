# Pilot readiness preparation (2026-11-15)

Status of everything below: **OPEN**. This file is preparation only.
It does not close T1006, T215 or T220. It does not approve a pilot.
No usability session has been held. No owner or approver has been named.
No invitation has been drafted or sent.

Sources: `specs/010-product-experience/tasks.md` (T1006),
`specs/002-monthly-finance/tasks.md` (T215, T220, quickstart),
`specs/progress-finance.md`, `specs/progress-planning-alloc.md`,
`docs/ux/planning-alloc-acceptance.md`, `docs/claude-work-authorisation-2026-11-15.md`,
`specs/implementation-order.md` (gate G2).

## What now exists (prepared, not evidence)

- `docs/legal-drafts/owner-facts-checklist.md` : questions only the owner can answer.
- `docs/legal-drafts/privacy-notice-DRAFT.md`, `terms-of-service-DRAFT.md` : drafts with
  `[UNRESOLVED]` marks. Not reviewed. Not published.
- `docs/legal-drafts/data-flow-summary.md` : plain summary of the data inventory.
- `docs/ux/novice-walkthrough-en.md`, `novice-walkthrough-hi.md` : scripts.
- `docs/ux/usability-session-template.md` : evidence template.

These make the work possible. They are not results.

## T1006 (usability and locale acceptance): OPEN

Needed before it can be closed:

| # | Need | State |
|---|---|---|
| 1 | Real novice participants: five, or an owner-documented equivalent pilot | OPEN. None recruited. |
| 2 | Participants' consent to take part and to any recording or screenshots | OPEN |
| 3 | Real observed sessions, run with the scripts, using fictional data | OPEN. None held. |
| 4 | Completed session sheets and issue records (real timings, quotes, severity) | OPEN |
| 5 | Result against the proposed target (at least 4 of 5 completing upload, review and report unaided), with real denominators and abandoned attempts | OPEN |
| 6 | Fixes for issues found, and rechecks | OPEN |
| 7 | Hindi/Hinglish locale: reviewed labels, errors and glossary; parity with canonical amounts, sources, dates, missing values (`evals/ux/locale-parity-v1.json`); reviewer name, exact output, pass or fail per case | OPEN. The app has English only today. |
| 8 | A named observer or researcher | OPEN. Not appointed. |
| 9 | A named human locale reviewer | OPEN. Not appointed. |
| 10 | Owner sign-off to close the task | OPEN |
| 11 | Phone and keyboard accessibility run (frontend lane) | OPEN |

Product gaps the sessions should watch (found while writing the scripts):
no category-edit control found on the import review screen; no feedback/report-a-wrong-
category screen found (F010-FR06); statement upload and monthly reports depend on a
pilot switch.

## T215 (walkthrough and review checklist, before any real-data pilot): OPEN

Needed:

| # | Need | State |
|---|---|---|
| 1 | Run the `specs/002-monthly-finance/quickstart.md` walkthrough and the review checklist in a real selected environment; record actual results | OPEN. Backend evidence exists (see `docs/releases/finance-readiness-2026-11-14.md`) but is not sign-off. |
| 2 | Real restore evidence from the selected deployment, with deletion suppression replayed | OPEN. Local synthetic restore tests do not substitute. |
| 3 | Ratified capacity, cost and operational limits | OPEN |
| 4 | Browser, keyboard, phone and accessibility evidence | OPEN |
| 5 | A named operational owner | OPEN. Not appointed. |
| 6 | Human release approval | OPEN |

## T220 (real-data pilot readiness gate): OPEN

Needed:

| # | Need | State |
|---|---|---|
| 1 | All T215 items | OPEN |
| 2 | An actual bank or account type with an authorised, redacted layout fixture (T201/T205) | OPEN. Pending from the owner. |
| 3 | Approved real-data retention periods (decision D03) | OPEN. Current values are proposed test defaults. |
| 4 | Approved notice, age and rights position (decision D12), with reviewed privacy notice and terms | OPEN. Only drafts exist. |
| 5 | Hosting provider and region, proxy topology, budgets | OPEN |
| 6 | External processor contracts, if any processor is ever enabled | OPEN. All processors are disabled. |
| 7 | Managed key custody, TLS, backup encryption | OPEN |
| 8 | Named support, incident and release owners | OPEN. Not appointed. |
| 9 | Full purge, export and restore evidence in the selected environment | OPEN |
| 10 | Final real-data release sign-off (gate G2) | OPEN |

A bank sample and a host are not enough on their own (see the authorisation file).

## Who must decide (none are named here)

- Owner: facts checklist, retention, hosting, support, pricing, participants.
- A qualified legal reviewer: privacy notice and terms.
- A usability observer and a locale reviewer.
- Support, incident and release owners.

No person has been assigned to any role in this document.

## Do not do until the owner instructs

- Do not tick T1006, T215 or T220.
- Do not claim a session, restore or approval that did not happen.
- Do not send invitations or contact any participant.
- Do not publish the drafts or add a terms-acceptance box on the owner's behalf.
- Do not enter real financial data into the pilot.
