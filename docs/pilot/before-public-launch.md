# Before any public launch (until SEBI clears it)

The live pilot is set up for the owner's own testing. Sign-up is limited to the invite list
(`SIGNUP_INVITE_ONLY=true`, `SIGNUP_ALLOWED_EMAILS`), and new sign-ups close after 31 March 2027.
Do not open sign-up to the public until a lawyer or the college legal cell has answered
`docs/pilot/sebi-question.md`.

## Must go back off

| What | How it is on now | How to turn it off |
|---|---|---|
| Named stock and fund ideas (Stocks page, named funds in the SIP plan and chat) | `PILOT_PREVIEW_FEATURES=true` on Render | Set `PILOT_PREVIEW_FEATURES=false` on Render and redeploy. Highest SEBI risk: these read as investment advice. |
| Household and Protection pages | `PILOT_PREVIEW_FEATURES=true` on Render | Same switch. Data people typed in stays in the database. |
| Tax tab in Reports (FY 2026-27 old vs new regime estimate and suggestions) | `PILOT_PREVIEW_FEATURES=true` on Render | Same switch. Saved tax details stay in the database and in the owner's data download. |
| Download PDF of the latest analysis (Reports, About this report) | `PILOT_PREVIEW_FEATURES=true` on Render | Same switch. Limited by `EXPORT_DAILY_LIMIT`. |
| Bank statement PDF import (Statements, "Upload a CSV or PDF from any bank": text PDFs in SBI, HDFC, ICICI, Axis and Kotak style layouts) | `PILOT_PREVIEW_FEATURES=true` on Render, on top of statement import being on | Same switch: PDFs are then refused as before and the PDF routes answer 404. Only the rows read from the PDF are kept (as the same canonical text a mapped CSV becomes); the PDF itself is not stored. Limits: `STATEMENT_MAX_BYTES`, `STATEMENT_MAX_ROWS`, `STATEMENT_MAX_PAGES` (default 50). Scanned and password-protected PDFs are refused; no password is ever asked for. Tested on made-up PDFs only: check against real statements from each bank before relying on it, and note pypdf runs in the same bounded parser child, not a reviewed OS sandbox. |

`PILOT_PREVIEW_FEATURES` only works while sign-up is invite-only with a non-empty invite list, so
switching `SIGNUP_INVITE_ONLY` off also switches these features off. Still set it to `false` on purpose.

Turn the stock ideas off before inviting testers other than yourself, unless the lawyer says showing
named securities to a few invited testers is fine.

## Review before launch

- Suggested percentage splits for low and high risk (moderate already shows none). These are the main
  "investment advice" question for SEBI. See LAUNCH-CHECKLIST section 5.
- Groq AI chat: what Groq keeps, and the consent wording.
- Statement import with real bank data (`STATEMENT_IMPORT_ENABLED=true`): the formal real-data checks
  (T215/T220 in `specs/002-monthly-finance/tasks.md`) are still open.
- Privacy notice and terms: every `[UNRESOLVED]` marker, and publish them in the app (sign-up still
  says to use made-up figures because the notice is not published).
- Email (if turned on with Resend): sender domain, daily cap, and that reminders are opt-in.
- Tax estimate (`engines/tax/estimate_fy2026_27.py`): have a chartered accountant check the FY 2026-27
  slabs, rebate, marginal relief, deduction limits and the suggestion wording. It is labelled as an
  educational estimate and not tax advice, refuses incomes above ₹50 lakh (no surcharge rules), and uses
  old section names (80C, 80D, 80CCD(1B), 24(b)) as labels although the Income-tax Act, 2025 renumbers
  them. Update the rules each April after the Budget. Ask the lawyer whether showing it to the public is fine.
- Analysis PDF: it repeats what the Reports page shows, including stock ideas when those are on, so it
  carries the same SEBI question.

## Not built (stays off, nothing to switch)

- The full tax framework under `/tax` (cases, filing support) still runs only in tests. The pilot Tax
  tab above is a separate, smaller estimate.
- Automatic credit bureau lookup: no provider adapter exists (needs a provider agreement, consent flow
  and legal review). Manual score entry works.
