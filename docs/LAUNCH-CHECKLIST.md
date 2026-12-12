# Launch checklist: what is left for the owner

Checked on branch `halo-complete` on 2026-12-12. Everything below needs you. The code side is done:
the Python (1,844 passed, 10 skipped), browser (240) and Node (64) suites pass. The two Docker setups were
built and run in the earlier check; they were not rebuilt after the pilot switches below.

Free hosting (added later): `render.yaml` is now a Render free web service with no Render Postgres, no disk and no worker. The database is an
external Supabase Postgres (SSL on, pooler-safe). Retention and notices run inside the web app. The docker-compose pilot is unchanged.

Done in the earlier round (code and docs, nothing deployed or merged):
- Statement import is on for the pilot in `render.yaml` (`STATEMENT_IMPORT_ENABLED=true`): CSV or plain text only,
  1 MB and 5,000 rows at most, source files deleted after 30 days. The app refuses to start in production with import
  on unless private storage keys are set and retention is 30 days or less.
- New sign-ups close after 31 March 2027 (`PILOT_SIGNUP_CLOSES_AFTER=2027-03-31` in `render.yaml`, India time).
  After that date sign-up shows "The pilot has ended: new sign-ups closed after 31 March 2027." Existing users can still sign in.
- Owner name "Arghyadeep Deb" is filled into the privacy notice and terms drafts.
- Drafts for you to send: `docs/pilot/tester-invite.md` and `docs/pilot/sebi-question.md`.
- The repo was made private (see the end of this file).

## 1. Fill in the privacy notice details

Edit `docs/legal-drafts/privacy-notice-DRAFT.md` and `docs/legal-drafts/terms-of-service-DRAFT.md`.
Replace every placeholder:

- [x] Owner name (Arghyadeep Deb) is filled in
- [ ] `[SUPPORT EMAIL]` (the address that answers within 1 to 2 days; it is also the only way to reset a password, because mail is off)
- [ ] `[CITY]`
- [ ] Say in the notice that data is stored in Singapore (Render and Supabase, free plans)
- [ ] Clear or resolve each `[UNRESOLVED: ...]` note, or leave it for the SEBI/legal check in section 6

## 2. Give a redacted bank statement

- [ ] Send your own account's statement for 2 to 3 months as CSV (a PDF copy for reference is fine; the app reads CSV and text, not PDF)
- [ ] Redact account number, name, address, phone, UPI IDs and any person-to-person payee names. Keep dates, amounts and the narration style.
- [ ] Note: import is now switched on for the pilot, which means real bank data. The formal real-data gates (T215/T220 in `specs/002-monthly-finance/tasks.md`) are still open. Your own statement check here is the first real-data run; do it before inviting testers.

## 3. Set up the free hosting and deploy

Nothing has been deployed and no accounts were created. `render.yaml` has not been validated by Render. The pilot runs on free plans only
(US$0): Render free web service and a Supabase free Postgres. Step by step: `docs/operations/free-hosting-setup.md`.

- [ ] Create the Supabase project (Singapore) and copy the **Session pooler** connection string
- [ ] Decide when to merge `halo-complete` into `main` (Render builds from a GitHub branch; this was not merged)
- [ ] `python deployment/make_pilot_env.py render.env`, then keep a private copy. Losing `STORAGE_KEYS_JSON` stops the app starting.
- [ ] Render: New > Blueprint > pick the repository; enter `DATABASE_URL`, `STORAGE_KEYS_JSON` (without the outer single quotes), `SIGNUP_ALLOWED_EMAILS`, `CORS_ORIGINS`, `FRONTEND_URL`
- [ ] Deploy from the dashboard (auto-deploy is off); the first start runs the migrations
- [ ] Check `/health`; sign up with an invited address; confirm an uninvited address is refused; check the log line "operations run inside the web process"
- [ ] Set the GitHub repository variable `APP_URL` to the Render address and run the `keep-awake` workflow once (step 7 of the setup doc). Scheduled workflows are switched off by GitHub after 60 days without repo activity.
- [ ] Accept the free-plan limits, and tell testers about them:
  - Supabase pauses after 1 week without use and has no automatic backups (use the app weekly; restore a paused project from the dashboard)
  - Render sleeps after 15 minutes idle; the first visit takes about 1 minute
  - Render free has no disk: stored statement files and the deletion record are temporary and are lost on restart
- [ ] Update the privacy notice for this: data in a Supabase database in Singapore as well as Render; no backups; original statement files are temporary. (Notice drafts still say "Backups: kept by the host" and "Hosted on Render".)
- [ ] Restore drill: not applicable without backups. If you take a manual `pg_dump`, delete it within 30 days.
- [ ] Note: behind Render all visitors may share one address for sign-in limits. Fine for a few testers.

## 4. Run 3 to 5 test sessions

Script: `docs/testing/pilot-test-script.md` (30 minutes each, friends or family, 18 or older). Invite text: `docs/pilot/tester-invite.md`.

- [ ] Add each tester's email to `SIGNUP_ALLOWED_EMAILS` first
- [ ] Use the made-up person in the script; no real figures or bank names
- [ ] Fill in one notes sheet per tester
- [ ] Note whether testers expect a suggested split at moderate risk

## 5. Decide on percentage splits for low and high risk

- [ ] Moderate risk shows no split (decided). Low and high risk still show a suggested split and monthly plan.
- [ ] Choose: keep them for low and high, or turn them off as well. If off, change `engines/advice.py` and the matching checks in `backend/services/output_guard.py`, and update the tests that now use `risk_tolerance="high"` to keep a split (`tests/finance/test_analysis_api.py`, `tests/finance/test_money_correctness_wave11.py`).

## 6. SEBI check before any public launch

- [ ] Have a lawyer or the college legal cell say whether this needs SEBI registration (investment adviser or research analyst rules), given that the app suggests investments
- [ ] Send `docs/pilot/sebi-question.md` to a lawyer or the college legal cell (fill in your city first)
- [ ] Do not open sign-up beyond the invite list until you have the answer
- [x] The end date is now real: new sign-ups close after 31 March 2027 (set by `PILOT_SIGNUP_CLOSES_AFTER`). It only stops new sign-ups; to shut the pilot fully, also delete users' data and the service.
