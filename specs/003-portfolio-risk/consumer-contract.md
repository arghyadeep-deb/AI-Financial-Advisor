# Observed portfolio handoff v1

This contract adds no live quote provider and grants no household sharing permission. Money is integer paise; units are exact decimal strings; individual displayed positions round half-even, while totals sum exact fractions before rounding. No consumer may sum position display roundings as an alternative total.

`portfolio_service.consumer_snapshot(db, authenticated_owner, consumer='007'|'011', as_of=None)` authorizes the owner's current holdings revision and returns:

- `schema_version='portfolio-consumer.v1'`, `consumer`, `owner_id`, `as_of`, `observation_date`.
- `source_revision_vector={holdings_revision, quotes}`; quote keys refer to observation ordinals and contain source ID, version and price date. The holdings revision freezes the complete source payload, including prices/units/expiry/cost basis.
- `status=complete|partial|unavailable`, `coverage`, nullable `value_paise`, raw owned `observations`.
- `projected=false`, `verification='owner_confirmed_unverified'`, `verified_net_worth_eligible=false`, `public_eligible=false`.
- `returns_method='unavailable_without_dated_performance_evidence'`, `merge_policy='reconcile_account_instrument_identity_before_inclusion'`.

Call `consumer_stale(db, authenticated_owner, retained_snapshot)` immediately before using a saved handoff as current. Owner mismatch is uniform 404. A changed holding/quote revision, date or coverage status invalidates it. Historical revisions remain inspectable via `valuation(..., revision=..., details=True)` with `superseded=true`; that does not make them current. Metadata lookup is opt-in so scenario arithmetic retains its revision/data-only service contract.

007 already retains the full holdings revision and checks corrections, rule changes and valuation date in `allocation_service.read_owned_plan`. Contract tests exercise the actual service. 011's existing independently declared net-worth book deliberately does not automatically add the portfolio total: the same asset could already appear there. This handoff is ready for its owner to integrate after identity/share reconciliation; it must retain this source token and recheck it. Until then, there is no automatic portfolio-backed household net-worth snapshot to invalidate. No change was made in another lane's household service, and T310 remains open for this integration and UI evidence.

Concentration uses only the priced subset; unknown issuer/class amounts are separate. Currency mismatch, missing price/date/source/version/expiry, future price and expiry are explicit position-level missing-input codes. Incomplete inventory, stale observations or missing quotes withhold a complete portfolio total and absolute gain. No low-risk conclusion follows from missing coverage.

`engines.portfolio.returns.compare_benchmark` supports conventional ACT/365 XIRR comparisons only. Both schedules need identical dates and external flows, with explicit final terminal values, INR currency, versioned benchmark source and corporate-action support. A conventional one-outflow schedule is the supported subset. Nonconventional/multiple-root schedules, missing evidence, no root in the bounded domain, mismatched dates/flows/currency or unsupported actions return `status=unavailable`, `excess_annual_rate=null`, and a reason. It never retrieves data or constructs a benchmark investment. TWR remains an independently supplied end-flow valuation calculation; no TWR benchmark comparison is claimed.

## 011 identity reconciliation gate and deferred ingestion (2026-11-15)

`portfolio_service.networth_reconciliation(snapshot, declared_references, identity_map=None)` is a pure check, not ingestion. Position key is `account_ref/instrument_id`. `identity_map` is the owner's explicit map to a declared net-worth `reference` (the asset is already counted in the declared book, so it is `duplicate_of_declared` and excluded) or to `null` (`owner_confirmed_distinct`). Unmapped positions are `identity_unreconciled`; two positions mapped to one declared reference are `ambiguous_identity`; unknown keys or references return 422. A non-complete snapshot adds `portfolio_coverage_<status>` to `blocked_reasons`. The result always has `net_worth_addition_paise=null` and echoes the source revision vector, so no total is produced and nothing is counted twice.

Deferred (intentionally absent): no automatic portfolio-to-household ingestion, no persisted portfolio-backed net-worth snapshot, no share/ownership percentage for portfolio holdings (shares must be declared in the household book per existing `consolidate` rules). Before enabling, the 011 owner must: persist the owner identity map and the source token, call `consumer_stale` before each use, apply the household ownership share, and never use portfolio value as verified net worth (`verified_net_worth_eligible=false`). Public advice and sharing gates remain closed.
