# Data flow summary (plain language)

Built from the code and docs as of 2026-11-15. Scope of the source inventory:
"synthetic-local-only". Everything here describes a local test setup with
fictional data. The "Live free pilot" section below adds the hosting facts as of 2026-12-12.
This is not legal advice and not a compliance statement.

## Source files

- `docs/privacy/data-inventory.json` : the machine-readable list of every table and store.
- `docs/privacy/ops2-retention-controls.md` : how the list and retention values work.
- `docs/privacy/priv-ops-inventory.md` : what each group holds, where, who can read it.
- `docs/privacy/stage-b-contracts.md` : earlier privacy contract.
- `specs/decision-register.md` : open decisions D03 (retention) and D12 (notice, age, rights).
- `specs/compliance-register.md` : Indian rules to be checked by a professional.
- App screens: `frontend/app/src/views/Auth.tsx`, `Profile.tsx`, `Statements.tsx`,
  `statements/Mapped.tsx`, `statements/Imports.tsx`, `Monthly.tsx`, `Planning.tsx`,
  `Chat.tsx`, `settings/ConsentCard.tsx`, `settings/DataCards.tsx`, `settings/SupportCard.tsx`.

## Live free pilot (as of 2026-12-12)

- App: Render web service, free plan, Singapore. It sleeps after 15 minutes idle.
- Main database: Supabase Postgres, free plan, Singapore. No automatic backups.
- Statement files, the export file and the deletion journal sit on the app server's
  temporary storage (no disk on the free plan). They are wiped on every restart or deploy.
- AI model: Groq (United States), used only if the user allows "AI explains my numbers".
  It receives the question, the user's first name and a summary of saved figures.
  Statement files are never sent.
- Email: not sending. Password-reset emails are not delivered.
- Support contact: arghyadeepdeb020703@gmail.com. Operator city: Guwahati, Assam.

## What goes in, and why

| What the user gives | Where it appears | Why we use it |
|---|---|---|
| Name, email, password | Sign-up | To make and secure the account. The password is stored as a hash, not readable. |
| Age, work type, risk comfort, time horizon | Profile | To shape the plan. Age must be 18 to 80 to save a profile. |
| Monthly income, expenses, debt payments, card spend, savings, investments, debts | Profile | To calculate surplus and the health score. Blank stays "unknown". |
| Credit score, date, source (self-reported) | Profile, Credit | To show a dated score. Not checked with any bureau. |
| Goals and top spending categories (free text) | Profile | To guide advice. |
| Statement files (CSV or text) and the rows in them | Statements | To build monthly reports from rows the user confirmed. |
| Budgets, bills, goals, debts | Plan | To plan and compare with actual spending. |
| Chat messages | Ask the advisor | To answer questions about the user's own figures. |
| Consent choices | Settings, Your choices | To record "AI explains my numbers" and "share diagnostic traces", with date and notice version. |
| Support access grants | Settings, Support access | To let support open one file for 1, 24 or 72 hours, if the user allows it. |
| Notification choices | Settings, Reminders | In-app notices only. |
| Optional second sign-in step (MFA) | Account security | To protect the account. Secrets are never exported. |

## Where it is stored

- Main database: nearly all of the above (about 50 tables in the inventory).
- Private file store (`PRIVATE_STORAGE_ROOT`): the original statement files, encrypted.
  Also the encrypted export file made when the user asks to download their data.
- Memory only (lost when the program stops): metrics, request lookup, analytics buffer,
  parser input, chat prompt context.
- Deletion journal (a separate small database): numeric IDs of deleted accounts, event
  times, a digest of the receipt, hold codes. It exists so a restored copy cannot bring a
  deleted account back.
- Backups: none on the live free pilot (see below).
- Logs: local program output. Where they go and how long they stay is not decided.
- In the browser: the sign-in token lives in page memory only (not in cookies or
  local storage). The browser does store the colour theme choice (`theme`) and, for the
  current tab session, the Monthly page filter (`monthly.filter`).

## Where it goes out

By the inventory: nowhere. All processors are "local only; external processors disabled".

- AI model provider: disabled. The provider and location are unknown. A provider
  contract and the user's consent are both required first. Without it, replies come from
  fixed rules and are labelled so.
- Diagnostic tracing: disabled.
- Analytics: capture disabled.
- Email: password-reset email is "not set up yet in this environment". The inventory
  records a local fake mail adapter only.
- Statement file contents are never sent to an AI model or any outside service (stated
  on the Statements screen).

## Rights in the app

- See choices: Settings, Your choices. Allow or do not allow, any time.
- Download: Settings, Download your data. Asks for the password again. Gives one JSON
  file. The link lasts a short time (5 minutes in the test setting).
- Delete: Settings, Delete account. Asks for password and the word DELETE. Gives a
  receipt shown once. The screen says copies in backups may remain. On the live free
  pilot there are no backups. `[UNRESOLVED: update the delete screen wording to match]`
- Support access: off unless the user allows it, one file, short time, every look is listed.
- Correction: the profile and plan can be edited by the user. There is no category-edit
  control on the import review screen in the code inspected (see gaps below).

## How long it is kept

Every period is labelled `proposed_local_default`. None is approved.

- Most tables: until the account is deleted.
- Uploaded statement files: 30 days (proposed), then removed. Financial rows stay until
  deletion.
- Backups: none on the free plan. A manual copy, if ever made, is deleted within 30 days.
- Export download copy: 300 seconds (proposed).
- Login-attempt counters: operator review, no value.
- Deletion journal: operator review. Never to be purged while any backup could be restored.
- Logs: no value decided.

## Things not done (for the notices)

No bank linking. No tax filing. No money movement or trades. No named investment advice
(public allocation scenarios are gated off). No scanned-PDF or photo reading (no OCR).
No credit bureau pull. No model training on user data is authorised.

## Gaps and mismatches found between the product and the inventory

1. The browser keys `theme` (local storage) and `monthly.filter` (session storage) are
   not in the inventory. They hold no financial figures but are stored on the device.
2. The inventory has no row for any age declaration. The profile requires age 18 to 80.
   The decision register mentions an "adult self-declaration, recorded as unverified" for
   the pilot, but the sign-up screen has no such checkbox. Only the profile age field exists.
3. The `users`, `consent_records`, and notice versions exist, but no published notice text
   exists yet. The app tells users that terms are "not published yet".
4. Specs (F010-FR06) promise a way to report a wrong category with evidence-sharing choice.
   No feedback screen was found in the front-end code.
5. The import review screen shows a category per row but offers only "add as new / same as
   existing / different" decisions. No control to change a category was found.
6. Logs: a legacy helper prints a thread title and display name (noted in
   `priv-ops-inventory.md`). Logs cannot be called payload-free until it is reviewed.
7. The deletion journal keeps numeric IDs of deleted accounts. The delete screen does not
   mention this.
8. The Hindi/Hinglish locale is not released. The app screens are English only.
9. Statements and Monthly reports show "not available yet" when the pilot switch is off.
   The landing FAQ says general bank-PDF upload and live bank connections are not available.
