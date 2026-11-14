# Statements and monthly reports: backend handoff

2026-11-09, worktree `ui2`, branch `frontend-v2`. This is the implemented API,
including the pre-existing stage C/F/L workflow. Planning endpoint names in
`specs/002-monthly-finance/contracts/import-and-report.md` are not aliases:
use the paths below. Screens belong to the next wave.

## Scope and inventory

| Area | Existing implementation reused | Current capability |
| --- | --- | --- |
| Account selection/upload | `backend/controllers/statement_controller.py`, `backend/services/statement_service.py` | Owned fictional accounts; bounded raw CSV/text uploads; encrypted private source storage; per-owner/account content dedupe; quotas and source expiry. |
| Mapping/preview | `backend/controllers/pilot_controller.py`, `backend/finance/importers/mapped.py` | Explicit column/date mapping, validation, bounded preview, confirmed upload into the same parser/review workflow. No bank-specific layout inferred. |
| Processing | `backend/workers/statements.py`, `backend/workers/parser_runtime.py`, `backend/workers/queue.py`, `backend/finance/importers/synthetic.py` | Durable queued work, bounded subprocess parser, fenced staging, reconciliation, quarantine. A running statement worker is required; polling does not process jobs. |
| Review/correction/confirmation | `backend/finance/ledger.py`, `backend/schemas/statements.py` | Staged row decisions; explicit ambiguous-match/distinct decisions; revision and payload-bound idempotency checks; atomic publication; conserved post-publication splits. |
| History/recovery | Same ledger and statement services | Safe errors, events, generation comparison, cancellation, evidence-aware reversal and explicit reprocess. Source rows and historical reports retained according to privacy policy. |
| Monthly reporting | `backend/services/monthly_report_service.py`, `backend/services/planning_service.py` | Immutable month/account snapshots, daily coverage, exact observed metrics, budget categories, source evidence, revision vectors and staleness. |
| CSV export | Same monthly report service | Snapshot sources, metrics, coverage, budget-category actuals, links and explicit restatements. Extended in this wave; legacy `ledger.v1` CSV stays byte-compatible. |
| PDF export | No monthly PDF renderer; no PDF runtime dependency in `backend_requirements.txt` | **Blocked.** Authenticated owned request returns 415 with CSV alternative. The existing tax PDF renderer is tax-specific and has no reusable monthly report interface. No dependency was added. |
| Real banks/PDF imports/OCR | Owner decision register; fixture README | **Blocked.** Only fictional `synthetic-inr-v1` and existing explicit mapped CSV are supported. No bank compatibility claim. |

These are real backend paths, exercised with isolated synthetic fixtures by the
tests recorded below. This does not establish production scanner readiness,
real-bank parsing, household completeness or browser usability. D04/D05/D06,
real-data gates, provider/billing restrictions and financial rules are unchanged.
No model participates in parsing, report arithmetic or export generation.

Historical review: the supplied browser review calls the unavailable journey
finding 2; this worker's assignment identifies Statements/Monthly Report as
issues 3/4. Current TestClient API requests exercise the actual app and worker
parser. No listener on port 8800 was found during this pass; no claim is made
about the current served screens. Current frontend source already contains
Statements/Monthly views with pilot gating; the frontend owner must verify them.

## Shared rules

Authenticate every call using the existing session/Bearer mechanism. The owner
comes only from authentication. Wrong-owner and absent resources return the
same 404 message (`Resource not found.`), including downloads and unsupported
PDF requests. A household membership does not grant access to these owner APIs.

Money fields ending `_paise` are signed integers, never floats. JSON null is
unknown; CSV uses an empty value plus `details_json.status: "unknown"`. Zero is
an observed zero within the selected evidence scope, never proof of a complete
household. Display paise with Indian grouping using exact conversion, e.g.
`1182465700` paise is `₹1,18,24,657.00`. Never display null as zero.

Amounts/dates/balances in staged source rows cannot be silently edited. Replace
incorrect source files. Review can correct classifications and matching;
post-publication splits must conserve the original signed amount exactly.
Unknown classifications remain explicit. No positive available contribution
is inferred from historical surplus; a deficit gives zero eligible contribution
and no investment instruction. Other affordability cases remain unavailable.

## Discover, select and upload

`GET /statement-formats` returns runtime limits, enabled state, categories,
synthetic-only scope, and these additive export capabilities:

```json
{"synthetic_only":true,"formats":["synthetic-inr-v1"],"pdf":"unsupported",
 "report_exports":{"supported":["csv"],"pdf":"unavailable"}}
```

Imports/account creation require `SYNTHETIC_STATEMENTS_ENABLED=true` and a
non-production-like environment. Disabled imports return 503. Preserve the
default gate; do not enable it for real data.

1. `GET /statement-accounts` lists owned accounts (at most 100).
2. `POST /statement-accounts` creates one (201):

```json
{"label":"Fictional debit account","token":"SYNTH_A","account_type":"synthetic_debit"}
```

Response includes `id`, the submitted fields and `revision`. Tokens are fictional
identifiers, not real bank numbers. `synthetic_cash` is an existing separately
gated manual-evidence type and does not accept statement uploads.

3. `POST /statement-accounts/{account_id}/uploads` sends raw bytes with
   `Content-Type: text/csv` or `text/plain` (not multipart). Example:

```csv
SYNTHETIC-INR-v1,SYNTH_A,2026-01-01,2026-01-31,20000.00,10000.00
date,description,reference,signed_rupees,category
2026-01-02,Synthetic salary,SAL-1,45000.00,income
2026-01-05,Synthetic expenses,EXP-1,-55000.00,purchase
```

Response is 202, including for an existing duplicate:

```json
{"id":"<import-id>","account_id":"<account-id>","document_id":"<document-id>",
 "generation":1,"revision":0,"state":"queued","checkpoint":"stored",
 "error_code":null,"error_message":null,"allowed_actions":["cancel"]}
```

Examples of job envelopes show a subset of fields. Additional fields are
`work_id`, `parser_version`, `start_date`, `end_date`, `opening_paise`,
`closing_paise`, `difference_paise`, `business_commit_id`.
Same owner/account/bytes returns the latest import generation for that document;
it never republishes a reversed import. Overlapping stable references corroborate
one canonical transaction; ambiguous matches require explicit review.

PDF/image MIME types return 415; unsupported MIME types return 415; empty or
oversized uploads return 413; quotas return 429. Disguised content can be accepted
as queued text then quarantined by the parser. No unsupported content publishes.
No raw exception, source contents or filesystem paths enter job errors.

### Existing mapped CSV alternative

`POST /statement-accounts/{id}/mapped-preview`:

```json
{"csv_text":"date,description,amount\n2026-01-02,Invented credit,1200.01\n2026-01-03,Invented debit,-200.02\n",
 "mapping":{"date_column":0,"date_format":"%Y-%m-%d","description_column":1,
            "amount_mode":"signed","amount_column":2}}
```

Returns `ok`, `headers`, `row_count`, bounded `rows`, `errors`, `error_count`,
`warnings`, `start_date`, `end_date`. Preview stores nothing. To upload, POST
the same payload plus `"confirm":true,"expected_rows":2` to `/mapped-uploads`.
Invalid rows block upload (422); changed expected row count returns 409.
This is row-count validation, not a persisted preview identity/digest.

Column indices are zero-based. Existing mapping supports delimiter `,`, `;` or
tab, `has_header`, optional `reference_column`, explicit date formats
`%Y-%m-%d`, `%d/%m/%Y`, `%d-%m-%Y`, `%m/%d/%Y`, and `debit_credit` mode with
distinct `debit_column`/`credit_column` instead of `amount_column`.
Mapped rows start with category `unknown`; opening/closing balances stay null.
Coverage uses observed date range and cannot establish a verified full month.
Review acknowledgement never converts unknown balances into verified balances.

## Processing, review, correction and confirmation

Poll `GET /statement-imports/{id}`; list history using
`GET /statement-imports?account_id={id}&offset=0`. Lists return at most 100 rows.
Successful extraction reaches `needs_review`; parse/safety failures reach
`quarantined` with `error_code` and actionable `error_message`.

| State | State-level `allowed_actions` |
| --- | --- |
| queued | cancel |
| needs_review | resume, cancel |
| needs_review with balance/account mismatch | cancel |
| quarantined | cancel, reprocess |
| completed | reverse |
| cancelled or reversed | reprocess |

Actions still validate latest generation, revisions, retained source, quota and
other preconditions. Reprocess is not an approval to accept unsupported input.
For balance/account mismatch upload a corrected replacement source. For missing
balances, confirmation requires `acknowledge_unverified:true`.

`GET /statement-imports/{id}/rows?offset=0&limit=100` returns the existing JSON
array of staged rows in ascending source-row order. `offset` is a zero-based row
offset (default 0, minimum 0); additive `limit` defaults to 100 and accepts 1–1000.
Invalid bounds return 422; an offset beyond the final row returns `[]`. Fetch
successive pages by adding the number returned to `offset`, until an empty
page. For a 101-row import, `offset=100&limit=100` returns its final row:

```json
[{"id":"<row-id>","source_row":4,"posting_date":"2026-01-05",
  "amount_paise":-5500000,"description":"Synthetic expenses","reference":"EXP-1",
  "category":"purchase","classification_source":"synthetic_user_assertion",
  "candidate_entry_ids":[],"review_digest":"<64-lowercase-hex-digest>"}]
```

Every row includes an additive `review_digest` for the entire staged source
snapshot, bound to owner, import/generation/revision, source dates/balances and
all row IDs, order, dates, exact paise, descriptions, references and categories.
Retain the digest from the first page and require the same digest on every
subsequent page. If it differs, discard the mixed review and reload all pages.
It is a consistency checksum, not proof of human attention. All reads remain
owner-scoped; foreign and absent imports both return 404.

`POST /statement-imports/{id}/resume` confirms and atomically publishes (200):

```json
{"expected_revision":1,"idempotency_key":"fictional-review-0001",
 "reason":"Confirmed fictional source and corrected category",
 "reviewed_row_ids":["<salary-row-id>","<row-id>"],
 "review_digest":"<same-64-lowercase-hex-digest-from-rows>",
 "decisions":[{"row_id":"<row-id>","category":"interest"}],
 "acknowledge_unverified":false}
```

Send exactly the IDs shown across every page of the complete review, once each, in
`reviewed_row_ids`, plus the unchanged `review_digest`. The backend requires the
complete current staged row set; partial publication would invalidate source
reconciliation. A missing/incomplete review, duplicate reviewed ID, or added,
removed, replaced or changed source row returns 409 with:
`Review is incomplete or source rows changed since review. Reload and review
every row before confirming.` No ledger entries/evidence or revision changes
are committed. This check runs under the existing owner mutation lock before
publication. Legacy clients that omit the review receipt fail closed with this
409 and must fetch all pages and submit the receipt; fetching only the default
100 rows of a 101-row source cannot publish unseen rows.

Omitted classification decisions retain the source category only for rows in
that complete reviewed set. Decisions remain sparse corrections, independent
of `reviewed_row_ids`. A decision can specify
`match_entry_id` or `distinct:true`, never both. Reply is the completed job
envelope, with incremented revision and `allowed_actions:["reverse"]`.
Stale revisions or changed payload under a reused idempotency key return 409;
exact replay returns the original outcome. Fetch fresh state after a conflict;
preserve the frontend draft for explicit reconciliation.
Successful confirmations recorded before review receipts were introduced still
replay their original result for an exact legacy request and idempotency key;
this does not authorize a new publication without a complete review receipt.

For published classifications, `POST /ledger/{entry_id}/splits`:

```json
{"expected_revision":1,"idempotency_key":"fictional-split-0001","reason":"Documented principal and interest",
 "components":[{"category":"loan_principal","amount_paise":-5000000},
               {"category":"interest","amount_paise":-500000,"budget_category":"loan_interest"}]}
```

Use the entry's revision, not the import revision. The result identifies the
entry, new revision and components. A fresh report then counts 500000 paise
spending and 5000000 paise principal. The old report remains unchanged and stale.
`GET /ledger` lists entries/revisions; report sources also provide revisions.

`/cancel`, `/reverse`, `/reprocess` accept the operation fields
`expected_revision`, `idempotency_key`, `reason`. Reprocess creates a new
generation; completed imports require reversal first. `GET .../events` and
`GET .../comparison` expose safe audit/generation evidence. Documents download
through `GET /statement-documents/{id}/content` (private, no-store); expired
documents return 410. There is no new retry or document-edit endpoint.

## Monthly reports and drill-down

Fetch `GET /statement-accounts/vector`, e.g. `{"<account-id>":[1,0]}`. Each pair
contains the account and link revision. Supply the complete returned owner
vector, including unselected accounts, to `POST /monthly-reports`:

```json
{"month":"2026-01","account_ids":["<account-id>"],
 "expected_vector":{"<account-id>":[1,0]}}
```

Returns 201; abbreviated result for the fixture above:

```json
{"id":"<report-id>","month":"2026-01","rule_version":"ledger.v2",
 "vector":{"<account-id>":[1,0]},"stale":false,
 "snapshot":{"account_ids":["<account-id>"],"selected_scope_complete":true,
  "household_coverage":"undeclared_inventory",
  "metrics":{"income_paise":4500000,"spending_paise":5500000,
    "cash_movement_paise":-1000000,"recognized_surplus_paise":-1000000,
    "shortfall_paise":1000000,"eligible_contribution_paise":0,
    "classification_complete":true,"affordability_status":"deficit"},
  "coverage":{"<account-id>":{"verified_days":31,"unverified_days":0,
    "required_days":31,"complete":true,"missing_verified_dates":[]}},
  "budget":{"actual_paise":{"other":5500000}},
  "sources":[{"entry_id":"<expense-entry>","account_id":"<account-id>",
    "posting_date":"2026-01-05","amount_paise":-5500000,"revision":1,
    "components":[{"category":"purchase","amount_paise":-5500000}],
    "evidence":[{"import_id":"<import-id>","row_id":"<row-id>"}]}]}}
```

The example truncates metrics, budget and sources. Other snapshot fields include
borrowing, investments, disposals, principal, refunds/reimbursements, unresolved
credits/debits, links, planning vector, confirmed obligations, receivables,
net-worth availability, comparison, restatement and deterministic narrative.
Use `budget.actual_paise` for spending by budget category; `components.category`
is the financial classification. They have different meanings.

Month boundaries use posting dates, not upload timestamps. Reject invalid months,
duplicate/empty account scopes (422), foreign accounts (404) and stale vectors
(409). Partial/no-source snapshots are allowed and disclose coverage.
`selected_scope_complete` never means complete household coverage.

`GET /monthly-reports?month=2026-01&account_ids=A&account_ids=B&offset=0` lists
history. Optional repeated `account_ids` means the exact account set, independent
of order; filtering occurs before pagination (100 maximum). Omit it for all owned
scopes. `GET /monthly-reports/{id}` returns the immutable snapshot plus current
staleness. Corrections require creating a fresh report; they do not rewrite old
snapshots. No new report-generation idempotency key is introduced.

`GET /monthly-reports/{id}/transactions?category=interest&account_id=A&offset=0`
returns `report_id`, `stale`, `sources`, `restatement`. Optional filters are
`category`, `budget_category`, `account_id`; offset pagination is 100 maximum.
An owned account outside report scope is 422; a foreign account is 404.
Sources include complete split components, so a category filter selects matching
transactions, not a pre-summed category amount. Sum only relevant components.

## Snapshot CSV and PDF status

`GET /monthly-reports/{id}/export.csv` and
`GET /monthly-reports/{id}/export?format=csv` return identical UTF-8 CSV with
attachment filename `monthly-report.csv`, `Cache-Control: no-store` and
`X-Content-Type-Options: nosniff`. No public URLs or external provider calls.
Authorize the report before generating bytes.

For `ledger.v2`, columns retain their original prefix and add:

```text
report_id,rule_version,entry_id,posting_date,amount_paise,description,row_type,spending_adjustment_paise,account_id,metric,value,details_json
```

`row_type` is `source`, `restatement`, `report`, `metric`, `coverage`, `category`
or `link`. Consumers must filter `row_type`; summary rows are not transactions.
Sources retain signed integer paise and JSON components/evidence/
revision/origin. Metric rows use `metric` and `value`; null values stay blank
with unknown status. Category rows use budget-category keys and exact paise.
Coverage/link rows store their snapshot objects in `details_json`.
The report row has `csv_schema: "monthly-report.v2"`, month, account scope,
stored vectors/coverage status, budget, narrative and restatement metadata.
Free-text spreadsheet formulas are prefixed with an apostrophe. Numeric negative
paise stay numeric. CSV values are machine units; user-facing formatting uses
Indian grouping. Dynamic staleness is obtained from GET, never injected into
export bytes, so corrections leave the same report's CSV reproducible.

### PDF receipt (2026-11-09 follow-up)

`/export.pdf` and `/export?format=pdf` now return `application/pdf`, attachment
filename `monthly-report.pdf`, `Cache-Control: no-store` and
`X-Content-Type-Options: nosniff`. Both routes call
`backend/services/monthly_report_service.py::export_pdf`. Foreign and missing
report identifiers return the same 404 before renderer loading or byte generation.
Other `format` values still return schema validation 422. CSV behavior is unchanged.

The receipt uses only the selected persisted snapshot: month, account IDs,
coverage, every stored metric, budget actual categories, source transaction
amounts/identifiers/revisions, explicit restatement adjustments, report identity,
rule version, account/link and planning revision vectors, snapshot creation time
and PDF generation time (UTC). Display money is formatted directly from integer
paise, with two decimal places and Indian grouping (`₹1,18,24,657.89`). Null money
prints `Unknown`, including the unavailable net-worth balance. It is never
converted to zero. No advice generation, provider, policy or calculation changes.
Account names are not read from mutable current account records; the frozen scope
is identified by its account IDs.

Finalization boundary: the existing API atomically persists immutable
`MonthlyReport` rows; it has no draft/finalized column or draft creation endpoint.
A persisted row is the finalized snapshot. An explicit snapshot `status` other
than `finalized` is refused with 409 (`PDF export requires a finalized report
snapshot.`). Current report staleness (existing rule/account/link/planning checks)
returns 409 (`Report snapshot is stale. Generate a new report before exporting
PDF.`). Partial coverage alone is not a draft and stays visibly partial.
Historical CSV remains reproducible and exportable after a report becomes stale.

Runtime dependency: `reportlab==5.1.0` in `backend_requirements.txt`.
Helvetica lacks the rupee glyph. Bundled `backend/assets/fonts/DejaVuSans.ttf`
and `backend/assets/fonts/LICENSE_DEJAVU.txt` were copied unmodified from the local
Matplotlib distribution. This DejaVu Sans font includes U+20B9; its Bitstream Vera /
DejaVu / Arev notices permit redistribution. The renderer embeds the Unicode font
and checks the rupee glyph before registration; it never substitutes `Rs`.

Regression evidence: `tests/api/test_monthly_report_pdf.py` was written first:
**10 failed, 1 passed** before implementation. The former 415 export assertion in
`test_pdf_export_supported_import_unsupported_and_gate_stays_off` was changed
to 200 plus a PDF header because the owner approved replacing the export stub.
PDF **import** rejection and pilot-gate assertions remain intact.

Environment limitation: the repository venv could not import ReportLab. Network
installation of 5.1.0 failed (WinError 10051). A cached **4.4.10** wheel was extracted
to a temporary directory for diagnostic runs only; the required pin was not
changed. `pypdf` **6.11.0** was copied from the existing local Python installation
into that same temporary directory for test extraction. With `PYTHONUTF8=1`,
`PYTHONPATH=$env:TEMP/advisor-pdf-deps` and the repository venv Python:

```text
-m pytest tests/api/test_monthly_report_pdf.py -q -p no:cacheprovider -W ignore
  RED: 10 failed, 1 passed in 14.84s (before implementation)
-m pytest tests/api/test_monthly_report_pdf.py tests/api/test_statements_reports_contract.py -q -p no:cacheprovider -W ignore
  Diagnostic GREEN: 25 passed in 31.50s (ReportLab 4.4.10, before final layout polish)
  Final diagnostic GREEN: 25 passed in 29.35s (ReportLab 4.4.10, final code)
```

Visual QA used isolated fictional data and temporary encrypted source storage.
PyMuPDF rendered the standard receipt (2 pages) and a 60-transaction stress
receipt (7 pages); all pages were inspected after final layout changes. Rupee
glyphs, wrapping, repeated table headers, page numbers and section continuation
were checked. The transaction heading stays with its table. This visual evidence
also uses the cached 4.4.10 runtime and does not verify 5.1.0.

Sol follow-up requests outside this worker's ownership:

- Install/provide ReportLab **5.1.0** and rerun these two files; compatibility with
  the required pinned runtime is **not yet verified**.
- Add the PDF extractor `pypdf==6.11.0` to the test dependency manifest so the new
  extraction assertions run in clean CI. This worker did not edit that manifest.
- Update `/statement-formats` export capabilities to support `['csv', 'pdf']` and
  PDF `available`. This metadata is outside the owned controller export path and
  still advertises the old CSV-only capability; frontend discovery must account
  for this pending owner change.
- Refresh the historical PDF status rows elsewhere in this document after the
  pinned-runtime verification; this worker owns only this PDF subsection.

## Verification record

New acceptance tests: `tests/api/test_statements_reports_contract.py`.
Resumed run before completing CSV export: **3 failed, 8 passed in 15.90s**.
Failures were missing export metrics, categories and explicit unknown status.
Additional mismatch-message regression: **2 failed, 1 passed, 11 deselected in
6.71s** before fixing the misleading acceptance guidance. No existing test was
weakened or deleted. All 14 new cases pass in the final targeted run.

| New test name | Final result |
| --- | --- |
| `test_upload_review_correction_report_export_end_to_end` | PASS; first resumed run FAIL (missing CSV metrics). |
| `test_duplicate_and_overlapping_imports_never_double_count_api` | PASS; exact file/review replay and overlapping evidence. |
| `test_stale_review_and_changed_idempotency_payload_cannot_overwrite_api` | PASS; stale review and changed-key-payload both 409. |
| `test_split_correction_updates_totals_categories_and_export_preserves_history` | PASS; first resumed run FAIL (missing CSV categories). |
| `test_month_and_account_filters_and_foreign_resources_are_scoped` | PASS; read/mutate/export owner isolation and absent/foreign parity. |
| `test_parse_failures_have_actionable_errors_and_never_publish[unsupported-layout]` | PASS. |
| `test_parse_failures_have_actionable_errors_and_never_publish[unsupported-columns]` | PASS. |
| `test_parse_failures_have_actionable_errors_and_never_publish[invalid-money]` | PASS. |
| `test_parse_failures_have_actionable_errors_and_never_publish[invalid-date]` | PASS. |
| `test_unverified_mapped_csv_keeps_unknown_balances_and_requires_acknowledgement` | PASS; first resumed run FAIL (missing CSV unknown metric). |
| `test_unsupported_pdf_export_and_import_are_honest_and_gate_stays_off` | PASS; verifies unavailable responses, not working PDF export. |
| `test_mismatched_source_explicitly_blocks_confirmation_api[balance]` | PASS; initially FAIL (guidance incorrectly said review before accepting). |
| `test_mismatched_source_explicitly_blocks_confirmation_api[account]` | PASS; initially FAIL (no corrective action/block explanation). |
| `test_report_validation_and_csv_receipt_match_selected_snapshot_api` | PASS; month/scope/vector validation, receipt/coverage/category/evidence parity, formula escaping. |

Commands run from the worktree root, with `$env:PYTHONUTF8='1'` and executable
`C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.venv/Scripts/python.exe`:

```text
-m pytest tests/api/test_statements_reports_contract.py -q -p no:cacheprovider -W ignore
  3 failed, 8 passed in 15.90s; exit 1 (before completing CSV)

-m pytest tests/api/test_statements_reports_contract.py tests/test_stage_c_statements.py tests/test_stage_f_statements.py -q -p no:cacheprovider -W ignore
  54 passed in 75.24s; exit 0 (after CSV; before final two error-message regressions)

-m pytest tests/api/test_statements_reports_contract.py -k 'mismatched_source or csv_receipt' -q -p no:cacheprovider -W ignore
  2 failed, 1 passed, 11 deselected in 6.71s; exit 1 (before safe-error correction)

-m pytest tests/api/test_statements_reports_contract.py tests/test_stage_l.py tests/test_stage_d.py::test_preexisting_v1_csv_bytes_remain_reproducible tests/test_stage_d.py::test_budget_500_overspend_revisions_frozen_report_split_and_copy tests/test_stage_d.py::test_FIN09_explicit_restatement_preserves_cash_and_original -q -p no:cacheprovider -W ignore
  42 passed in 36.06s; exit 0 (final code; all 14 new cases)

git diff --check -- backend/controllers/statement_controller.py backend/services/statement_service.py backend/services/monthly_report_service.py
  exit 0
```

The 54-case run includes the existing isolated Alembic model-sync/roundtrip,
overlap/reversal, restart/fencing, concurrency, source expiry/privacy and
wrong-owner regressions. The final 42-case run includes mapped CSV precision
(including Indian-grouped input), invalid input/owner/gate checks, exact legacy
`ledger.v1` CSV, budget-edit historical reproducibility and refund restatement.
These targeted runs do not replace the orchestrator's integration suite.

## Changed files and next-wave contracts

- `backend/controllers/statement_controller.py`: additive format capabilities,
  account-scoped import history, exact-scope report history, account-filtered
  drill-down, CSV alias/headers and explicit unavailable PDF routes. Use the
  implemented names above, not the older planning names.
- `backend/services/statement_service.py`: safe actionable processing errors,
  explicit blocked mismatch guidance and state-level `allowed_actions`.
- `backend/services/monthly_report_service.py`: additive `ledger.v2` snapshot CSV
  rows/columns, unknown handling, evidence/coverage/category receipts; no maths
  or rule-version change. CSV consumers must recognize row types.
- `tests/api/test_statements_reports_contract.py`: 14 synthetic acceptance cases.
- `docs/statements-reports-contract.md`: this inventory, API examples and evidence.

Issue 3: **implemented/verified for the approved synthetic API scope**; real bank
layouts and PDF/scanned imports remain blocked. Issue 4: **partial**; month/scope,
coverage/totals/categories, drill-down and CSV are implemented/verified; PDF is
blocked. Sol must decide the PDF renderer/dependency path and coordinate the
frontend worker's consumption of CSV row types and unavailable capabilities.
No financial-policy, authorization or migration escalation was needed. Served
browser validation and the full integration suite/build remain with their owners.

No schema/model/migration/router-registration change is required by this wave.
The existing migrated tables and registered statement/pilot routers are reused.
No full browser suite, frontend build, public deployment or live data was used.
The separately requested `shared-rules.md` could not be located in the worktree
or under Documents/Codex; the explicit shared rules in the task were followed.
