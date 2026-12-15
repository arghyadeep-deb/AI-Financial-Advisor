# Claude work authorisation and queue — 15 November 2026

## Basis and limits

The owner asked Codex to approve and set the work that can proceed for Claude.
This document records development authorisation and selected conservative defaults.
It is NOT a real-user pilot, legal, tax, investment, provider or release approval.
No release gate is marked passed by this document.

## Read the current work before changing it

The Claude terminal is open in the parent `AI Advisory` folder, whose specs are
older than several files in `.worktrees/ui2`. On inspection, that worktree reported
branch `halo-complete` and contained newer finance/operations evidence. These are
observations, not an instruction to switch branches, reset files or merge blindly.

1. Identify the current branch/worktree and all running workers. Inspect relevant
   local branches, commits and uncommitted edits before assigning ownership.
2. Compare current task evidence with `.worktrees/ui2/specs/decision-register.md`,
   `progress-finance.md`, `progress-ops2.md`, `progress-planning-alloc.md` and the
   applicable feature tasks. Preserve completed work and existing task IDs.
3. Work in the suitable current checkout. Reuse verified implementations; do not
   recreate them from older unchecked task lists. Do not overwrite another lane.
4. Keep implementation evidence separate from approval to enable a live feature.

## Development decisions authorised now

- **Environment:** local development and fictional data. Free pilot preparation.
  Cloud provider/region, public exposure, VPS purchase, mail domain and production
  support responsibility remain pending. Loopback-only binding for local services.
- **Spending:** no new paid services or live provider calls. Keep model/provider
  budgets at zero until an actual monetary ceiling is approved. Offline/rules-only
  paths must work. Do not select prices, create accounts or enter credentials.
- **Git:** logical local commits on suitable isolated branches are authorised for
  this work. Stage explicit owned paths only. Preserve existing owner changes.
  No force operations, blanket staging, push, PR publication or deployment.
- **Delegation:** independent Codex backend slices and local integration after
  review and relevant tests are authorised. Avoid overlapping file ownership.
  Do not use Astra. Select among actually available permitted models: lighter
  models for routine docs/style work, stronger ones for money/security/contracts.
  Record the requested model; do not invent verification of the actual model.
- **Quota:** continue available independent work with Claude now. Resume Codex
  only when it is actually available. The quoted Nov 16 reset time is unverified;
  do not promise it, spin retry loops or leave all work waiting for a reset.
- **Release scope:** profile, statements/review, monthly reports, budgets, debt and
  emergency savings, plus explanations tied to supported source figures.
  Named investment advice, live integrations, billing and public allocation stay
  closed. Advanced household/protection/tax modules stay outside this release.
- **Allocation:** internal fictional scenarios, snapshots, constraints and UI/test
  fixtures may be built and verified. This does not open the public scenario gate
  or approve illustrative assumptions as personalised recommendations.
- **Tax:** retain the previously recorded historical FY2024-25 / AY2025-26,
  one adult resident, salary-only, one-employer development scope where that
  decision applies. Do not silently call it current-year coverage. No reviewer or
  rule-pack certification is appointed. Tax does not block the core release work.
- **Retention:** implement/configure/test purge, export and backup mechanisms.
  Existing 30-day source/backup and five-minute export-link values may remain
  explicitly PROPOSED for fictional local tests. They are not approved real-data
  retention promises. Link expiry and actual export-file deletion are separate.
- **Legal preparation:** a factual questionnaire, data-flow inventory and DRAFT
  privacy/service documents are authorised. Mark unknown operator/provider,
  retention, support and other business facts visibly unresolved. No publication,
  acceptance on behalf of the owner, compliance certification or invented facts.
- **Card visuals:** polished text fallbacks and labelled fictional fixture previews
  may proceed. Genuine card artwork remains pending source/usage evidence. Keep
  unvalidated card recommendations withheld.

## Ordered work queue

First inventory the evidence; implement only remaining gaps. For each item record
the exact acceptance cases, code changed, checks run and unresolved dependencies.

### W1 — T114 money and source-precedence contract

Complete the versioned API/snapshot contract. Preserve integer paise/Decimal
semantics, unknown versus zero, period, source type/ID, revisions and rule versions.
Manual/profile versus ledger conflicts must be explicit and must not be silently
added together. Verify the SAME snapshot across API, UI, chat and export. Test
stale revisions and late asynchronous responses. Reuse existing money services.

### W2 — T309/T310 portfolio consumer gaps

Read `003-portfolio-risk/consumer-contract.md` first. Reuse existing 007 invalidation
evidence. Finish genuine remaining source-date, holdings/price correction, partial
coverage and projection/observation separation checks in consumers and UI.
For 011, enforce identity/ownership reconciliation and no duplicate net-worth
counting. Do not create automatic household ingestion merely to tick a checkbox.
Where integration is intentionally absent, document the exact remaining contract
and deferred feature status. Public advice and sharing gates remain closed.

### W3 — Budget undo reliability

Reproduce the reported flaky undo test. Distinguish a race or stale response in the
product from a test that assumes timing. Fix the cause, preserve owner/revision
and conflict handling, and verify delayed/duplicate responses and navigation.
Do not hide the issue with retries, arbitrary sleeps or a weakened assertion.

### W4 — Import work independent of a bank sample

Inspect what already exists before implementing: upload limits, quarantine/storage,
owned access, generic CSV manual mapping, preview, exact money/date validation,
opening/closing balance reconciliation, duplicates, overlap and month boundaries.
Prepare synthetic fixtures for these cases and a format-support matrix.
Treat actual bank layout recognition and adapter compatibility (T201/T205) as
pending until an authorised/redacted representative fixture exists. No invented
bank support. Scanned PDFs remain explicitly unsupported unless separately scoped.
Do not request or search for the owner's private files or bank credentials.

### W5 — Local operations and privacy preparation

Finish independent parts of T0801/T0901/T0905/T0907: configurable retention,
documented Docker topology, parser isolation, quotas, metadata-only monitoring,
backup/restore and bounded local load/failure drills. Preserve existing code.
For local direct connections, do not trust forwarded headers; test spoofed headers.
Document a separate future reverse-proxy template with explicit trusted peers;
never enable wildcard proxy trust. No hosting purchase is needed for this work.
Record actual hardware, fixtures and measurements; production targets and budgets
remain unratified. A missing Docker image/network/runtime is a precise verification
dependency, not grounds to claim a successful sandbox test.

### W6 — Draft policy facts and reviewer/tester preparation

Prepare draft privacy/service documents from the actual data-flow inventory and a
short owner-facts checklist. Prepare novice English and Hindi/Hinglish walkthroughs,
including a phone session, plus an issue/evidence template. Do not claim sessions
occurred, appoint support/release owners or send invitations without instruction.
Keep T1006/T215/T220 open until real observed evidence and required approval exist.

### W7 — Complete remaining UI verification

Use the current Halo rollout and existing screenshots, not an older redesign brief.
Inspect newly populated planning, report tabs, chat sources/loading/retry, both
themes, phone widths, keyboard focus, long currency values and unavailable states.
Use fictional data. Changes should repair observed issues and preserve backend
capability gates. Do not call a token restyle a complete per-screen redesign.

## Corrections to the blocker summary

- A bank sample and a host are NOT sufficient by themselves for a real-data pilot.
  T215/T220 and applicable privacy/security/restore gates remain required.
- T505/T506 belong to bureau/ERI integration contracts and per-provider live
  approval, not general payment implementation. Billing is feature 013.
- An npm security audit requires permitted network access to its registry; it does
  not require pushing the repository. Request necessary network permission, run
  the read-only audit and report results. Do not run a force dependency upgrade.
- Existing D04 decisions should be reconciled before asking the owner to choose
  the same historical tax scope again. Certification and public release are separate.
- Generic import, local operations, draft legal text, contracts and tests can proceed
  while actual owner inputs remain pending.

## Inputs still genuinely pending

One bank/account type and authorised layout fixtures; production hosting/region,
proxy topology and budgets; real-data retention approval; tax/assumption reviewers;
paid offer/provider agreements; business/legal facts; real novice participants;
named support/incident/release owners; original card artwork; push/CI publication
permission; final real-data release sign-off. Do not mark these approved by Codex.

## Reporting and stopping rule

Continue independent ready items instead of stopping at the first dependency.
Use relevant tests after each slice and integration tests after combining changes.
Report actual commands/results, build/branch, browser evidence and remaining gaps.
If a request cannot execute because of tooling/quota/permissions, record that exact
limit and continue unrelated work. Stop when the ready queue is completed or all
remaining items have concrete external dependencies. Do not loop without useful work.

This file sets the queue; it does not claim that Claude has received it or started.
