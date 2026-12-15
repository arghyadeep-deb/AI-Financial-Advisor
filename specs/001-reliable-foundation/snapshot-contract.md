# Finance snapshot money and source-precedence contract (T114)

Contract version: `finance-snapshot.v1` (envelope), snapshot `schema_version: 1`.
Implementation: `backend/services/finance_snapshot_service.py` (single builder), `engines/cashflow.py`
(`FinanceSnapshot`, `cashflow.v1`), `engines/precedence.py` (`precedence.v1`), `backend/core/money.py`.
There is no second money implementation; every consumer reads `current_snapshot()`.

## Money semantics
- All amounts are integer paise (`*_paise`). Rupee values exist only at display boundaries.
- `null` means unknown/unavailable. A missing value is never treated as zero. With no profile, `savings_paise`,
  `investments_paise`, `debt_balance_paise`, `emergency_gap_paise`, `reserve_funding_paise`,
  `monthly_debt_payment_paise` and `credit_score` are `null` and `missing_inputs` lists them.
- `available_contribution_paise` is `null` when unavailable and `0` only when evidence shows none; the reason is in
  `contribution_status` and `contribution_reason`.

## Envelope (`GET /finance-snapshot`)
`{contract_version, found, snapshot_id, snapshot}`. `GET /analysis/state` `.snapshot`, `POST /analysis` `.snapshot`
and the chat context carry the same snapshot (only `created_at`, generation wall-clock, may differ).

## Identity, period, sources, versions
| Field | Meaning |
|---|---|
| `snapshot_id` | `fs1-` plus SHA-256 prefix of every fact, the source vector and rule versions. Excludes `created_at` and `as_of`, so it changes only when facts, sources or rules change. |
| `as_of` | Period: `YYYY-MM` for an observed ledger month, otherwise the calendar date of a profile snapshot. |
| `coverage` | Labels such as `observed_ledger;historical_month;stale_sources;partial_or_unverified`. |
| `metric_provenance` | Source type per metric (`user_declared`, `observed_ledger`, `derived`, `unavailable`, ...). |
| `source_revision_vector` | `profile_revision`; with a ledger also `ledger_report_id` (source ID), `accounts` (account revision vector) and `planning`. |
| `rule_versions` | `cashflow`, `precedence` and, with a ledger, `ledger_report` (the report's rule version). |
| `schema_version` | Snapshot schema version (1). |

## Source precedence and conflicts
Order: verified_statement, ledger, user_confirmed, user_declared, derived_estimate, projected. A fact comes from
one source; sources are never summed. When a ledger month exists, `income_paise` and `expenses_paise` are the
ledger values, and `source_conflicts` lists one row per metric (`income_paise`, `expenses_paise`):

`{metric, period, ledger_paise, ledger_source_type, ledger_source_id, profile_paise, profile_source_type,
profile_source_id, used_paise, used_source, conflict, combined: false, status}`

`status` is `agree`, `conflict` (differs by more than Rs 1) or `profile_unknown` (profile value null; not a
conflict, not zero). The UI must show both values when `conflict` is true.

## Stale revisions
`POST /analysis`, `POST /chat` and `POST /chat/stream` accept optional `expected_snapshot_id`. If it differs from
the current snapshot the server answers `409` with `detail = {code: 'stale_snapshot', expected_snapshot_id,
current_snapshot_id, message}`, before any limit is consumed or provider called. Existing profile-revision and
report-vector staleness (`stale`, `superseded`, `sources_changed`) is unchanged.

## Export
Monthly report CSV (`monthly-report.v2`) carries `report_id` (= `ledger_report_id`), the account `vector`,
`rule_version` and the metric rows that equal the snapshot's income/spending/surplus/shortfall.
PDF is refused (409) when the report is stale.

## Tests
`tests/contracts/test_snapshot_contract.py`, plus existing `tests/contracts/test_contracts.py` (precedence) and
`tests/test_stage_d.py::test_dashboard_chat_ledger_deficit_even_if_profile_positive`.

## Not covered here (UI scope)
The browser must show the same `snapshot_id`, display `source_conflicts`, send `expected_snapshot_id` and handle
`409 stale_snapshot`, and discard late asynchronous responses whose `snapshot_id` is not current.
