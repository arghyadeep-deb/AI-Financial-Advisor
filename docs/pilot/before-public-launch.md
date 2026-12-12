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

## Not built (stays off, nothing to switch)

- Tax suggestions in Reports: removed on purpose because they would need a tax profile the app does
  not collect; the tax sandbox runs only in tests.
- Exporting an analysis report: not built.
- Automatic credit bureau lookup: no provider adapter exists (needs a provider agreement, consent flow
  and legal review). Manual score entry works.
