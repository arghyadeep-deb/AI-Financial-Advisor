# Profile and onboarding contract (W2A-PROFILE)

Backend contract for issues **9 (unknown versus zero)** and **10 (onboarding progress)**.
All examples describe fictional data. Authentication is required on every route.
D04/D05/D06 and pilot gates are unchanged.

## Unknown values and exact money

`POST /profile` remains a full profile replacement, with `expected_revision` for
optimistic concurrency. `GET /profile` returns the saved profile.

### Owner-scoped existence probe (SOL-BACKEND / A)

`GET /profile/status` requires the signed-in session and returns exactly
`{"exists": false, "revision": null}` before the owner's first profile save,
or `{"exists": true, "revision": 1}` (the actual integer revision) afterward.
It reads only the authenticated owner's profile, accepts no owner ID, and does
not create financial data or treat onboarding progress as a financial profile.
Use this probe for first-run routing. `GET /profile` deliberately retains its
404 response when there is no saved profile. Unauthenticated probes return 401.

Incomplete saved profiles can expose independent known income/expense facts
through `/analysis/state` and Chat's snapshot. Missing balances remain null,
reserve funding and contribution remain null/unavailable, and no investment
instruction is authorized. `/analysis` still requires its existing complete
calculation inputs and may return `profile_incomplete` (422).

The following optional numeric fields accept `null`, an empty or whitespace-only
string, or omission as **unknown**:

- `existing_savings`, `existing_investments`, `existing_debts`
- `monthly_debt_payment`, `monthly_credit_spend`, `credit_score`

An explicit `"0"` means a declared zero amount. The frontend must send it only
after the user enters zero or chooses “none”; a blank control must send `null`.
Credit score remains bounded to 300–900 when supplied, so zero is invalid there.
Required income and expense fields still reject blank/null; they never become zero.
Age, employment, risk tolerance and investment horizon retain their existing
required validation. This change does not invent default preferences.

For a replacement save, omitting an optional value clears it to unknown, including
when a previous revision supplied a number. Send retained values explicitly.
The API cannot distinguish a blank that a client already converted to `"0"`
from a real declaration of none. The current `frontend/app/src/views/Profile.tsx`
still makes that conversion and must be changed by its owner in the next wave.

Supply money as decimal rupee **strings** with at most two decimal places. Indian
grouping such as `"1,18,24,657.23"` is accepted. The authoritative response fields
are nullable integer `*_paise`, including the newly exposed
`monthly_credit_spend_paise`. Format these with Indian grouping for display
(e.g. `1182465700` paise → `₹1,18,24,657`); render null as “Not provided”, never ₹0.
Deprecated rupee number aliases and legacy float DB mirrors remain for existing
consumers. They are derived from paise and must never be used for new calculations.
This patch does not migrate that pre-existing legacy boundary to exact decimals.

Example request:

```http
POST /profile
Authorization: Bearer <test-session>
Content-Type: application/json
```

```json
{
  "age": 30,
  "employment_type": "salaried",
  "monthly_income": "65000.00",
  "monthly_expenses": "55000.00",
  "existing_savings": "30000.00",
  "existing_investments": "0",
  "existing_debts": "0",
  "monthly_debt_payment": "0",
  "risk_tolerance": "moderate",
  "investment_horizon": "long",
  "monthly_credit_spend": null,
  "credit_score": null
}
```

Response excerpt (GET returns the same facts):

```json
{
  "revision": 1,
  "money_schema_version": 1,
  "monthly_income_paise": 6500000,
  "monthly_expenses_paise": 5500000,
  "existing_savings_paise": 3000000,
  "existing_investments_paise": 0,
  "existing_debts_paise": 0,
  "monthly_debt_payment_paise": 0,
  "monthly_credit_spend": null,
  "monthly_credit_spend_paise": null,
  "credit_score": null,
  "needs_reentry": []
}
```

Unknown values persist as SQL NULL, including legacy mirrors and immutable
`ProfileRevision.snapshot` paise fields. Changing unknown → zero → unknown creates
distinct profile revisions. No historical zeros are relabelled: their original
user intent cannot be recovered reliably.

`profile_money()` preserves nullable investment balance and credit spend.
`to_agent_dict()` preserves unknown credit spend. Unknown savings/debt balances
already block affordability; unknown investment balance now also blocks the
legacy snapshot pipeline with HTTP 422 `profile_incomplete`, rather than being
coerced to zero by cashflow.v1. A scenario can supply a known amount without
changing the saved profile. Optional credit spend does not block health/cash-flow
analysis, and is excluded from `needs_reentry`. This list means missing legacy
calculation inputs, not proof of corrupt data.

**FIN handoff:** legacy `agents/credit_agent.py`, `engines/reward_engine.py`,
`rag/retriever.py` and `rag/rag_pipeline.py` format/multiply numeric credit spend without supporting
null. In the current build unknown spend causes a failed standalone credit run
and a partial full analysis. Replace that legacy error with an explicit
unavailable credit/reward result; do not restore a zero fallback. These files are
outside W2A ownership. Profile API/storage/adapter and health analysis are covered
here; a polished credit-analysis unavailable state remains a shared dependency.

## Independent onboarding progress and essential draft, schema version 1

`GET /profile/onboarding` works even before a profile exists. An owner with no
saved record receives this response, without a database write or inferred legacy
completion:

```json
{
  "schema_version": 1,
  "revision": 0,
  "completed_essential_steps": [],
  "completed_optional_sections": [],
  "skipped_optional_sections": [],
  "draft_essentials": {
    "age": null,
    "employment_type": null,
    "monthly_income": null,
    "monthly_expenses": null,
    "existing_savings": null,
    "existing_investments": null,
    "existing_debts": null,
    "monthly_debt_payment": null,
    "reserve_months": null,
    "monthly_reserve_funding": null,
    "credit_score": null,
    "monthly_credit_spend": null,
    "financial_goals": null
  },
  "updated_at": null
}
```

`PUT /profile/onboarding` replaces the complete progress record, including its
essential-input draft. Send all retained values and lists, and the revision
returned by GET. Partial drafts do not require risk tolerance or investment
horizon and do not create a financial profile. Example request:

```json
{
  "schema_version": 1,
  "expected_revision": 0,
  "completed_essential_steps": ["personal_details"],
  "completed_optional_sections": [],
  "skipped_optional_sections": ["investment_preferences"],
  "draft_essentials": {
    "age": 30,
    "employment_type": "salaried",
    "monthly_income": "65000.23",
    "monthly_expenses": "55000.01",
    "existing_savings": "30000.09",
    "existing_investments": null,
    "existing_debts": "0",
    "monthly_debt_payment": "",
    "reserve_months": 6,
    "monthly_reserve_funding": "3000.07",
    "credit_score": 740,
    "monthly_credit_spend": "1,18,24,657.23",
    "financial_goals": ["house", "retirement"]
  }
}
```

Example response after first save:

```json
{
  "schema_version": 1,
  "revision": 1,
  "completed_essential_steps": ["personal_details"],
  "completed_optional_sections": [],
  "skipped_optional_sections": ["investment_preferences"],
  "draft_essentials": {
    "age": 30,
    "employment_type": "salaried",
    "monthly_income": "65000.23",
    "monthly_expenses": "55000.01",
    "existing_savings": "30000.09",
    "existing_investments": null,
    "existing_debts": "0.00",
    "monthly_debt_payment": null,
    "reserve_months": 6,
    "monthly_reserve_funding": "3000.07",
    "credit_score": 740,
    "monthly_credit_spend": "11824657.23",
    "financial_goals": ["house", "retirement"]
  },
  "updated_at": "2026-11-09T10:00:00"
}
```

`updated_at` is server-generated UTC (the existing DB convention is a naive UTC
datetime). Allowed essential step IDs: `personal_details`, `monthly_money`,
`balances`. Allowed optional section IDs: `investment_preferences`, `credit`,
`goals`. Lists are serialized in sorted order; use IDs rather than array positions.
An optional section absent from both lists is pending. To revisit a skipped section,
remove it from the skipped list; add it to completed only when the user finishes it.
Omitted lists mean empty lists on this replacement endpoint.

`draft_essentials` is an optional **object**, defaulting to the all-null object
shown above. Each nested field is optional; omission, null or a blank/whitespace
string means unknown, and responses always include all thirteen nested fields.
Omitting the object or sending `{}` clears the draft on a replacement save;
`draft_essentials: null` is invalid. To change markers while preserving a draft,
resend the draft from GET. A blank is stored as JSON null, never zero.

| Draft field(s) | Non-null request and response value |
| --- | --- |
| `age` | Integer, 18–80; no boolean, string number or float |
| `employment_type` | `"salaried"`, `"self_employed"` or `"business"` |
| `monthly_income` | Exact decimal rupee string, greater than zero |
| `monthly_expenses`, `existing_savings`, `existing_investments`, `existing_debts`, `monthly_debt_payment`, `monthly_reserve_funding`, `monthly_credit_spend` | Exact decimal rupee string, zero or greater |
| `reserve_months` | Integer, 0–36; no boolean, string number or float |
| `credit_score` | Integer, 300–900; no boolean, string number or float; zero is invalid |
| `financial_goals` | List of strings, at most 20, matching the existing profile field; `[]` explicitly means no goals |

Credit and goals live directly inside `draft_essentials`, using the existing
profile field names, rather than nested `credit` or `goals` objects. A blank,
omitted or null `credit_score` stays null in stored JSON and GET/PUT responses;
only an explicit integer supplies a score. No score is inferred from section
markers. `financial_goals` is the existing list of user-entered goal text, not
money or dated goal records. There are no goal-amount fields in the profile form
contract, so this extension adds none. Omitted/null/blank `financial_goals` stays
null; an explicitly supplied list (including `[]`) is preserved. Goal amounts
and dates belong to the separate `/goals` contract. `monthly_credit_spend` follows
the exact-money draft rules below, including null for blank and `"0.00"` only
after an explicit zero. Resend all retained values on each replacement PUT.

Money accepts at most two decimal places and the existing maximum of
`100000000000.00` rupees. Indian grouping is accepted. The response and stored JSON
use ungrouped decimal strings with exactly two decimal places (`"0"` becomes
`"0.00"`); JSON money numbers, including integers and floats, are rejected with
422. This new draft contract has no float aliases. The object contains entered
values only: it never infers savings, payments, reserve amounts or preferences.
`reserve_months` and `monthly_reserve_funding` are draft-only planning controls;
neither overrides the existing cash-flow reserve calculation nor has a new
`POST /profile` field. Savings and expenses remain the existing profile inputs
for its reserve estimate.

Unknown versions, unknown IDs, duplicate IDs, overlapping completed/skipped
sections, negative/noninteger revisions, or extra fields return 422. An essential
step cannot be skipped. Missing authentication returns 401. The owner comes from
the authenticated session; clients cannot supply `user_id` or access another
owner's progress. A stale revision, concurrent first insert, or concurrent update
returns 409 `onboarding_revision_conflict` with `current_revision`; GET again and
resolve the conflict before retrying. An identical normalized record with the
current expected revision is a no-op: revision and timestamp stay unchanged.

Progress is a **UI bookmark and draft**, supplied by the client. It does not
validate financial completeness, grant consent, mark an analysis current or
unlock advice. Skipping credit does not clear saved credit values. Saving progress
never changes the financial profile revision; saving the profile never overwrites
progress or automatically promotes/clears a draft. A draft can exist before or
after profile creation. `/profile/status` remains false and `GET /profile` remains
404 until the owner separately creates a valid profile.

Frontend resume/save sequence: GET progress, hydrate inputs from `draft_essentials`,
then PUT all retained draft values and markers with that progress revision.
On 409 keep the local edits, GET again, reconcile and retry with the new revision;
do not blindly overwrite the other save. To create a profile, separately POST its
existing fields as decimal rupee strings (exclude draft-only reserve controls).
**Risk tolerance and investment horizon remain required** there, even if
`investment_preferences` was skipped in progress. All other profile rules and
D04/D05/D06 remain unchanged. These saves are independent transactions. After
profile creation, the frontend may explicitly clear the draft with a guarded PUT;
a failed cleanup does not undo the saved profile.

## Storage, privacy and migration

Migration `0232_profile_onboarding_progress.py` extends the verified `0231` head.
The new owner-keyed table stores schema version, monotonic revision, progress JSON
and update time. No profile/money backfill is needed. The module-local model and
service live in `backend/services/profile_onboarding_service.py` to stay within
this worker's ownership. It registers `profile_onboarding` export and idempotent
purge hooks with the existing owned-store registry when the profile controller
loads. Consumers that invoke the registry outside normal application startup must
also import this module before building the inventory.

The SOL-W8 draft extension needs **no new migration**: the existing `progress`
JSON holds `draft_essentials` under the same owner and CAS revision. The migration
chain was checked and still has the single `0232` head. Existing schema-v1 marker
records read as all-null drafts without writes, revision changes or timestamp
changes. An equivalent save remains a no-op. Draft values are included in the
existing owner-scoped `profile_onboarding` export and idempotent purge hooks;
they are sensitive financial inputs, separate from saved financial evidence.

The SOL-W13 credit/goals extension also needs **no migration** and retains schema
version 1: the three additive fields use the same JSON draft, owner key and CAS.
Existing marker-only or essential-only drafts read with null credit and goal
fields without rewriting data or changing their revision/timestamp. An equivalent
save remains a no-op. Export includes stored credit/goals and purge removes them
with the owner's progress row; another owner's draft is unaffected.

Upgrade on an isolated database before integration testing. This worker did not
upgrade the running demo or any real database. Empty-table downgrade to 0231 is
supported; downgrade with progress records refuses to discard them. Use forward
recovery or an approved preserved-data migration. Tests cover fresh upgrade,
upgrade with a pre-existing explicit zero, empty downgrade/re-upgrade, refusal of
lossy downgrade, owner isolation, stale sessions, competing first saves, export
and repeated purge using synthetic temporary databases only.

## Evidence

### SOL-W13 credit and goals draft extension

Added 32 regression cases before implementation across the two focused files.
The new-case run against the old schema produced:

```text
10 failed, 22 passed, 57 deselected in 44.95s
```

The failures showed missing credit/goal output fields and rejection of those
fields on save. Invalid-input cases already passed because the entire fields
were previously forbidden. The extension adds only `credit_score`,
`monthly_credit_spend` and `financial_goals` to the shared request/response draft
schema. Existing service normalization, owner-scoped storage, revision checks
and export/purge hooks already handle the additive fields. The existing exact
draft expectation was extended with the three null fields; its assertions remain
in place. No profile-creation validation, finance rules or migration was changed.

Coverage includes save/reopen, null/blank/omitted versus explicit values, exact
money and rejected floats, score bounds and strict integers, the existing goal
list contract, stale writes (including a stale session's identical save), owner
isolation, raw JSON, export/purge, old drafts without rewrites, and required risk
tolerance/horizon when creating a profile after saving credit/goals.

Final focused runs used the required repository interpreter, `PYTHONUTF8=1`,
`-p no:cacheprovider` and `-W ignore`:

```powershell
$env:PYTHONUTF8='1'
& 'C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe' -m pytest tests/api/test_profile_contract.py -q -p no:cacheprovider -W ignore --tb=short
& 'C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe' -m pytest tests/test_profile_progress_storage.py -q -p no:cacheprovider -W ignore --tb=short
```

Exact result for `tests/api/test_profile_contract.py`:

```text
79 passed in 127.65s (0:02:07)
```

Exact result for `tests/test_profile_progress_storage.py`:

```text
10 passed in 17.20s
```

All 32 added cases and 57 existing cases passed. Only these two test files ran;
the full backend suite did not run. All databases used by the tests were
synthetic temporary databases. Frontend files, existing migrations and
D04/D05/D06 were untouched. Frontend integration must hydrate and resend these
fields and reconcile 409 responses as described above.

### SOL-W8 essential draft extension

Tests were added before implementation. The focused new-case run produced:

```text
9 failed, 13 passed, 35 deselected in 23.54s
```

The failures were rejected `draft_essentials` inputs and missing draft responses.
The 13 validation cases already passed because the previously unknown object was
rejected entirely. After implementation the two touched test files were run with
the required repository interpreter and flags:

```powershell
$env:PYTHONUTF8='1'
& 'C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe' -m pytest tests/api/test_profile_contract.py tests/test_profile_progress_storage.py -q -p no:cacheprovider -W ignore --tb=short
```

Actual output:

```text
57 passed in 59.16s
```

New test names (all passed, 22 parameterized cases total):

- `test_onboarding_partial_essentials_reopen_exactly_without_creating_profile`
- `test_onboarding_draft_blanks_stay_null_and_explicit_zero_stays_zero`
- `test_profile_creation_still_requires_preferences_after_draft_save`
- `test_onboarding_draft_rejects_inexact_invalid_or_unknown_fields`
- `test_onboarding_draft_is_exact_json_and_has_owner_scoped_export_and_purge`
- `test_onboarding_legacy_markers_read_as_empty_draft_without_rewrite`
- `test_onboarding_draft_stale_identical_write_is_rejected`

The full suite was not run. No profile rules, cash-flow rules, frontend files,
existing migrations or live databases were changed. No owner decision is blocking
this backend contract; frontend wiring must resend retained draft fields on every
replacement PUT and handle 409 by reconciliation.

### Earlier W2A evidence (historical)

`tests/api/test_profile_contract.py` initially produced **17 failed, 6 passed**
(28.47s) before implementation: blank/null credit spend rejected, omitted spend
returned 0.0, and progress routes returned 404. After implementation the same
23 cases passed (29.59s); additional tests cover optional blanks, required blanks
and the FIN credit-analysis dependency. An earlier test harness run was interrupted
because signup was incorrectly expected to return 201; the fixture now matches
the existing 200 contract. No existing test was weakened or deleted.

Final targeted commands/results are reported in the worker handoff. No frontend
build, full browser suite, live providers, real credentials or deployment ran.

Broader regression command (repository venv; `PYTHONUTF8=1`):

```powershell
python -m pytest tests/test_profile_progress_storage.py tests/finance/test_analysis_api.py tests/api/test_codex_review_regressions.py tests/test_stage_g.py -q -p no:cacheprovider -W ignore
```

Observed result: **2 failed, 72 passed in 87.29s**. All four new storage tests
passed. The two existing failures are
`test_total_provider_outage_keeps_verified_facts_and_is_not_plain_success`
(status becomes partial instead of degraded) and
`test_standalone_summary_keeps_computed_health_and_investment_figures`
(summary absent). Both trace to `rag/retriever.py:38` multiplying unknown
credit spend by 12. Sol must coordinate the FIN/RAG owner to handle this state
without converting it to zero. Those existing tests were not modified.

Final expanded contract/storage/migration run:

```powershell
python -m pytest tests/api/test_profile_contract.py tests/test_profile_progress_storage.py tests/migrations/test_migrations.py -q -p no:cacheprovider -W ignore
```

Observed result: **1 failed, 40 passed in 44.99s**. The added
`test_credit_analysis_with_unknown_spend_withholds_reward_estimates` is deliberately
still red: a typed partial/degraded unavailable result is required, but the legacy
standalone credit run reports `failed`. Resolving it needs the FIN/RAG changes
above, outside this worker's owned files. The 34 other new contract/storage cases
and all six existing migration cases passed. Issue 9 therefore remains **partial**
for integration; issue 10's backend progress record is **implemented and verified**.
`git diff --check` for owned tracked files passed, and `python -m alembic heads`
reported a single `0232 (head)` after the migration addition.
