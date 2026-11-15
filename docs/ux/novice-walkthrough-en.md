# Novice walkthrough (English)

Status: a PREPARED script. No session has been run. No result is recorded here.
Use with `usability-session-template.md`.
Written from the screens in `frontend/app/src/views/` as of 2026-11-15.
The app screens are in English only. A Hindi or Hinglish facilitator uses
`novice-walkthrough-hi.md` and the participant still sees English screen text.

## Who this is for

A first-time user with no finance background. Adult. Has agreed to take part.
Fictional data only. Never ask for real figures, real statements or a real bank.

## Before you start (facilitator)

1. Use a test build with fictional data. Check that Statements and Monthly report are
   switched on. If they show "not available yet", record that and skip steps 5 to 7.
   Do not turn anything on during the session.
2. Make a fresh test email for the participant (for example `p01@example.com` is not
   accepted by the app, as reserved domains are refused, so use a test domain you control).
   Record the code `P01`, never the name.
3. Prepare the fictional CSV below. Edit the dates to the PREVIOUS calendar month.
4. Ask for consent to record (screen or audio). If no, take notes only.
5. Say: "We are testing the app, not you. If something is confusing, that is the app's
   fault. Please think aloud. You can stop any time."
6. Do not help unless the participant is stuck for 2 minutes or asks. Record any help.

Fictional CSV (save as `sample-statement.csv`):

```
Date,Description,Amount
03/10/2026,Salary from Test Employer,45000.00
05/10/2026,Rent to Test Landlord,-15000.00
08/10/2026,Grocery Test Mart,-4200.50
12/10/2026,Electricity bill,-1800.00
15/10/2026,Loan EMI,-6000.00
18/10/2026,Mobile recharge,-399.00
22/10/2026,Cafe Test,-650.00
```

Change the month and year to match the previous month. Date format in the file is
day/month/year. Amounts: money in is positive, money out is negative.

## Task scripts

Read each task aloud. Start the timer when you finish reading. Stop when the
participant says they are done or gives up.

### T1. Understand what is supported
Say: "You have heard about this app. Open the home page. Tell me what you think it can
do and what it cannot."
Done when: participant says it is a test pilot with fictional data, and names at least
one thing it does not do (for example no bank link, no tax filing, no trades).
Watch for: do they notice the "test pilot, fictional figures only" notice? The FAQ
"What can I do in the pilot?" and "Does Advisor invest or file taxes for me?"

### T2. Try the demo
Say: "Without making an account, look at the sample."
Done when: participant opens the Sample report and can say what "Left in this example"
means and that nothing is saved.
Watch for: do they understand the money is invented? Do they understand the
"own-account transfer" line is not spending?

### T3. Sign up
Say: "Now create an account for yourself."
Done when: account is created and the Profile page opens.
Watch for: the warning banner (fictional figures only), password rule (minimum 10
characters), error messages. Do they use "Show password"? Do they type real details?

### T4. Add profile basics
Say: "Fill in this profile with the invented person: age 32, salaried, income 45,000 a
month, expenses 28,000, loan payments 6,000, savings 1,20,000, total debt 2,40,000.
Choose moderate risk and a medium time horizon. Leave the credit score blank."
Done when: "Profile saved" appears.
Watch for: do they understand "Risk comfort", "Time horizon", "Total outstanding debt"
versus monthly payment? Do they find "I don't know my credit score"? Do they understand
leaving a field blank means "unknown"?

### T5. Add a synthetic statement
Say: "Add a bank account called Test Savings and bring in the file I give you."
Steps they should find: Statements, add an account (a name and a token), then "Upload a
CSV from any bank", choose the file, say which column is which, Preview, then "Import
rows for review".
Note: the first upload box accepts only the documented sample format. The generic CSV
route is the one for the file above. Record if the participant picks the wrong route.
Done when: the import shows in "Your imports" as "Needs your review".
Watch for: the words "token", "separator", "date format", "debit and credit". Where do
they hesitate? Do they understand nothing counts yet?

### T6. Review and check a category
Say: "Look at each row. Is anything wrong? Try to fix any category that looks wrong."
Then: "Confirm the import."
Done when: import state becomes "Imported".
Watch for: the review table shows a category for each row. In the code inspected, the
only decisions per row are "Add as new entry", "Same as an existing entry" and
"Different from those entries". No control to change a category was found. Record
whether the participant looks for one, what they try, and what they expect.
Also record the "Balances not verified" message and the checkbox "Import anyway,
balances unverified". Do they understand it?

### T7. Read the monthly report
Say: "Make a report for last month. Tell me what came in, what went out, and what was
left."
Steps: Monthly report, pick the month, Create report.
Done when: participant states money in, money out and left over correctly, and finds one
entry behind a total (Details or "Show the entries behind this total").
Watch for: "Not every day is covered" and "How much can you invest? We can't say yet."
Do they understand them? Do they trust the numbers? Ask: "Why does it not suggest an
amount to invest?"

### T8. Set a budget
Say: "Make a budget for this month. Plan about 15,000 for rent and 6,000 for food."
Steps: Plan, Budgets, add a budget, month, categories and amounts, save.
Done when: the budget shows as planned for the month.
Watch for: "Rollover", "A budget is not investment capacity". Then, if a report exists,
look at "Budget against actual" in the Monthly report.

### T9. Export
Say: "You want a copy of your own data. Get it."
Steps: Settings, "Download your data", enter password, "Prepare my download",
"Download my data (JSON)". Optional: from Monthly report, "Download CSV".
Done when: a file is saved.
Watch for: the password re-ask, the short time the link works, whether they can find
the file after download. Is the JSON file understandable to them? (Expect no.)

### T10. Delete the account
Say: "You are done with the test. Close your account."
Steps: Settings, Delete account, password, type DELETE, "Delete my account", then save
the receipt.
Done when: the receipt is shown and sign-out is offered.
Watch for: the warning that backups may remain and that no date is given. Do they
understand? Do they keep the receipt?
Always do T10 last. It ends the test account.

## Phone session script

Use this instead of the desktop run, or as a second session. Use a real phone.

Set-up:
- Phone in portrait. Participant holds it in one hand and uses the thumb.
- Slow network: use the phone's "slow 3G" or data-saver test mode, or move to a weak
  signal spot. Record exactly how you slowed it down.
- Screen recording only if the participant consents.
- Participant gets the sample file on the phone ahead of time (Downloads folder).

Tasks (shorter): T1 (home page), T3 (sign up), T4 (profile), T7 (monthly report, if on),
T9 (export), T10 (delete).

Ask them to use one hand only. Do not tell them where to tap.

Observer records on the phone session:
- Can they reach every button with the thumb? Any control too small or too close to
  another? Any mis-tap?
- Does the bottom tab bar (Home, Plan, Credit, Ask) help them find things? Do they find
  the More page, Settings and Profile?
- Does the keyboard cover a field they are typing in? Does the page scroll to the error?
- Do number fields open the number keypad? Do amounts show with Indian grouping
  (1,20,000)?
- Wide tables (review rows, report entries): do they scroll sideways? Do they notice
  there is more to the right?
- Slow network: waiting time per screen, whether a loading state shows, whether they
  tap twice, whether any step times out. Any message that does not say what to do next.
- File choose: can they find the CSV on the phone?
- Download: where did the JSON file go? Could they find it?
- Both light and dark mode if the phone is set to dark.
- Battery, heat, interruptions (calls, notifications) that changed the session.

## After the tasks (5 questions)

1. In your own words, what is this app for?
2. What number would you trust least? Why?
3. What did you not understand?
4. Would you enter your real bank data? What would you need to see first?
5. What would you change first?

## Observer rules

- Record facts: what was done, said, and the time. Do not interpret in the moment.
- Mark each task: completed unaided / completed with help / abandoned.
- Do not lead. Do not say "good" or "wrong".
- Take a screenshot reference only if the participant consented. Never keep raw
  statements or real details.
- Record every help given and why.
- Do not write conclusions as if they were results until all sessions are counted.
