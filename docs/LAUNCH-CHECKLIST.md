# Launch checklist: what is left for the owner

Checked on branch `halo-complete` on 2026-12-12. Everything below needs you. The code side is done:
the Python (1,834 passed, 10 skipped), browser (240) and Node (64) suites pass. The two Docker setups were
built and run in the earlier check; they were not rebuilt after the pilot switches below.

Done in this round (code and docs, nothing deployed or merged):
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
- [ ] Say in the notice that data is stored in Singapore (Render has no India region)
- [ ] Clear or resolve each `[UNRESOLVED: ...]` note, or leave it for the SEBI/legal check in section 6

## 2. Give a redacted bank statement

- [ ] Send your own account's statement for 2 to 3 months as CSV (a PDF copy for reference is fine; the app reads CSV and text, not PDF)
- [ ] Redact account number, name, address, phone, UPI IDs and any person-to-person payee names. Keep dates, amounts and the narration style.
- [ ] Note: import is now switched on for the pilot, which means real bank data. The formal real-data gates (T215/T220 in `specs/002-monthly-finance/tasks.md`) are still open. Your own statement check here is the first real-data run; do it before inviting testers.

## 3. Pay for Render and deploy

Nothing has been deployed. `render.yaml` has not been validated by Render. Full steps are in `docs/operations/render-deployment.md`.

- [ ] Decide when to merge `halo-complete` into `main` (Render builds from a GitHub branch; this was not merged)
- [ ] Move the workspace to a paid plan (about US$13.25 a month: web US$7, database US$6, disk US$0.25)
- [ ] `python deployment/make_pilot_env.py render.env`, then keep a private copy. Losing `STORAGE_KEYS_JSON` makes stored files unreadable.
- [ ] New > Blueprint > pick the repository; enter `STORAGE_KEYS_JSON` (without the outer single quotes), `SIGNUP_ALLOWED_EMAILS`, `CORS_ORIGINS`, `FRONTEND_URL`
- [ ] Deploy from the dashboard (auto-deploy is off)
- [ ] Check `/health`; sign up with an invited address; confirm an uninvited address is refused
- [ ] Check the disk is writable by user 10001 (start-up fails creating `/data/private` otherwise)
- [ ] Confirm nothing keeps backups or disk snapshots longer than the 30 days the notice promises
- [ ] Do one restore drill (not done yet)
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
