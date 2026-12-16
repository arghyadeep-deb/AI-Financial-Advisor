# Privacy notice (DRAFT)

> **DRAFT FOR PROFESSIONAL LEGAL REVIEW. NOT PUBLISHED.**
> This text has not been reviewed by a lawyer. It is not accepted on the owner's behalf.
> It is not a compliance certification and not legal advice.
> Every fact in `[UNRESOLVED: ...]` is unknown and must come from the owner
> (see `owner-facts-checklist.md`). Do not show this to users until it is reviewed,
> completed and approved.

Based on the data-flow inventory as of 2026-11-15 (`docs/privacy/data-inventory.json`).
That inventory covers a local test setup with fictional data only.
Hosting facts updated on 2026-12-12 for the live free pilot (Render web service and Supabase database, both in Singapore, both on free plans).

## Questions for the reviewing lawyer

- Which parts of India's data-protection law and rules are in force on the launch date,
  and what must this notice contain? (Question only. No section is cited here.)
- Does any Indian rule on investment advice or research apply to this product's
  explanations, scenarios or chat? The product says it gives educational estimates only.
- What is the right treatment of age, and of anyone under 18?
- What must be said about retention, backups, and the deletion record?
- Are processor contracts needed before any provider is switched on?

## 1. Who we are

Operator: Arghyadeep Deb, an individual, Guwahati, Assam, India.
Product name: Advisor `[UNRESOLVED: confirm public product name]`
Contact and support: arghyadeepdeb020703@gmail.com. We aim to reply within 1 to 2 days.
Complaints: Arghyadeep Deb, at arghyadeepdeb020703@gmail.com. `[UNRESOLVED: lawyer to confirm whether a postal address and fixed complaint timelines are required]`

## 2. What this is

Advisor is a free test pilot for personal money planning in India, until March 2027.
It is an educational tool, not financial advice.
For now it is for fictional figures only. Please do not enter real financial or
identity information. `[UNRESOLVED: change this line when real-data use is approved]`

## 3. What we collect and why

| What | Why |
|---|---|
| Name, email, password (kept as a hash) | To make and secure your account |
| Age, work type, risk comfort, time horizon | To shape your plan |
| Monthly income, expenses, debt payments, card spend, savings, investments, debts | To work out surplus and your health score |
| Credit score, date and source that you type in | To show a dated score. We do not check it with a credit bureau. |
| Goals and spending categories you type in | To guide the plan |
| Statement files (CSV or text-based PDF) and the rows you confirm | To build monthly reports |
| Budgets, bills, goals, debts | To plan and compare with what you spent |
| Chat messages | To answer questions about your own figures |
| Your consent choices, with date and notice version | To respect your choices |
| Sign-in sessions, password-reset records, optional second-step sign-in data | To keep the account safe |
| In-app notice preferences | To send you reminders inside the app |
| Support access permissions and a log of any look | So support can open one file only if you allow it |
| Login-attempt counters (a digest of the address, not the raw address) | To stop abuse |
| Technical details of a request (request ID, page route, status, time). No amounts. | To fix errors |

If you leave a number out, we show it as unknown. We do not guess.
We do not collect identity documents. We do not link to your bank. We do not read
scanned pages or photos.

Advisor can read text-based PDF statements you upload. CSV is the most reliable format.
Scanned or password-protected PDFs are not supported, and some layouts may not read. The
uploaded file is processed to extract the rows you review and confirm. The original file
is kept for up to 30 days (see section 7).

## 4. Where your data is kept

- Main database: your profile, plan, rows, reports, chat and choices.
  It is a Supabase database (free plan) in Singapore. The app itself runs on Render
  (free plan), also in Singapore. This means your data is stored outside India.
- Encrypted private file store: your original statement files and your download file.
  On the free plan these sit on the app server's temporary storage, not on a lasting disk.
  They are wiped whenever the app restarts or is redeployed, so a statement file may be
  gone before its 30 days are up. The rows you confirmed stay in the main database.
- A separate deletion record: numeric account IDs of deleted accounts and a digest of
  the receipt. It is also kept on temporary storage and is wiped when the app restarts.
  `[UNRESOLVED: how long this record is kept once there is a lasting disk]`
- Backups: none. The free database plan has no automatic backups. If the owner ever makes
  a manual copy, it is deleted within 30 days.
- Logs: kept by Render for its own short period. `[UNRESOLVED: confirm how long Render keeps free-plan logs]`
- Your browser keeps your colour theme choice, and your Monthly page filter for the
  current tab. Your sign-in token stays in page memory only.

## 5. Who else sees your data

Your data is stored with Render and Supabase, the two hosting providers named above.

- AI model: off by default. If you allow "Use an AI model to explain my numbers" in
  Settings, your question, your first name and a summary of your saved figures are sent
  to Groq (in the United States) to write the reply. Your statement files are not sent.
  `[UNRESOLVED: whether Groq keeps the data or uses it for training]` If you do not allow it, you get replies from fixed rules.
  The AI explains the numbers. It cannot change them.
- Diagnostic traces: off. If allowed, they carry metadata only, never your figures or
  messages. `[UNRESOLVED: provider and country]`
- Email: none. Password reset by email is not available; write to arghyadeepdeb020703@gmail.com.
- Analytics: `[UNRESOLVED: none, or provider]`
- Statement file contents are never sent to an AI model or any outside service.
- Support staff cannot open your files unless you allow one file for a short time.
  Every look is listed in Settings.
- Legal or safety requests: `[UNRESOLVED: lawyer to advise wording]`

## 6. Your choices and rights

- Choices: Settings, Your choices. Change them any time.
- Download your data: Settings, Download your data. We ask for your password again.
  You get one JSON file. The link works for 5 minutes.
- Delete your account: Settings, Delete account. Password and the word DELETE are
  needed. You get a receipt shown once. Keep it.
- Fix your data: you can edit your profile and plan yourself.
  `[UNRESOLVED: how to ask for other corrections]`
- Complaints: see section 1.
- Other rights and how to use them: `[UNRESOLVED: lawyer to advise, including
  nominee rules and withdrawal of consent]`

## 7. How long we keep data

The owner chose the 30-day and 5-minute periods on 2026-12-12. They have not had legal review.

| Data | Period | Approved by owner? |
|---|---|---|
| Account and most records | Until you delete the account | `[UNRESOLVED]` |
| Uploaded statement file | 30 days, then removed, or sooner if the app restarts. Confirmed rows stay until deletion. | Yes |
| Download file | 5 minutes | Yes |
| Backups | None on the free plan. Any manual copy: no longer than 30 days | Yes |
| Login-attempt counters | not decided | `[UNRESOLVED]` |
| Support access records | until account deletion | `[UNRESOLVED]` |
| Deletion record | Until the app restarts (temporary storage) | `[UNRESOLVED]` |
| Logs | not decided | `[UNRESOLVED]` |

When you delete your account, your data is removed from the live system.
There are no automatic backups, so no backup copy stays behind.
A legal hold can delay deletion. `[UNRESOLVED: lawyer to confirm wording]`

## 8. What the product does not do

- It does not link to your bank.
- It does not file taxes or send anything to a tax authority.
- It does not move money, buy, sell or trade.
- It does not give named investment recommendations. Allocation scenarios are not
  shown publicly. Card matches are held back.
- It does not read scanned pages or photos.
- It does not train any model on your data. (No such use is authorised.)
- It gives educational estimates. It is not licensed investment, tax or credit advice.

## 9. Security

Passwords are stored as hashes. Statement files and download files are encrypted.
Each account can only see its own data. Sign-in has attempt limits. Optional
second-step sign-in is available. No system is perfectly safe.
`[UNRESOLVED: real key custody, backup encryption and security review status]`

## 10. Age

The profile asks for age and accepts 18 to 80.
`[UNRESOLVED: minimum age, how age is checked, rule for children. Ask the lawyer.]`

## 11. Changes

`[UNRESOLVED: how users are told of changes and which version applies]`
Notice version used in the app today: `v1` (consent records store this label).
`[UNRESOLVED: align the in-app version label with the final published text]`

## 12. Open items summary

Public product name; log and deletion-record retention; whether Groq keeps chat data;
age rule; correction route; change notice; legal review.
See `owner-facts-checklist.md`.
