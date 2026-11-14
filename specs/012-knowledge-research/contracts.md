# Research backend contract (2026-11-15)

Scope is synthetic education and explicit hypothetical arithmetic. No live
market provider, named-security recommendation, trade, target price, issuer
rating, public research publication or personalized buy/sell recommendation is
enabled. This contract does not confer editorial or licensed distribution approval.

## Source ingestion and retrieval

Reuse `backend/knowledge/registry.py` and `rag/grounded.py`. Registry construction
is a trusted application/editorial boundary, with no ingestion HTTP endpoint,
crawler, arbitrary filesystem path, vector-store fallback or network fetch.
`SourceVersion` requires source ID/version, title, HTTPS allowlisted URL,
jurisdiction IN, licence description, reviewer, approval boolean, published,
fetched, effective and exclusive expiry dates, topic, text and SHA-256. The
separate `licence_status` is unreviewed (also the legacy default), permitted or
prohibited. Only permitted AND approved versions may be retrieved. A nonempty
licence description never establishes permission. New real material needs human
licence and editorial review; do not mark it permitted automatically.

The highest version per source controls all retrieval, including withdrawal;
an older approved version never returns after a newer denied/expired version.
An ownership change or duplicate version is rejected. Private sources retain a
positive owner; the public catalog excludes them even for their owner. Scoped
retrieval requires an authenticated positive integer owner, exact topic and
current dates. Corrections, licence withdrawal and expiry invalidate resolution
of existing references. Re-resolve against the current registry at display time;
do not cache an old registry across a catalog deployment. A trusted registry is
an immutable snapshot; deployment swaps it atomically. No new persistent store,
customer corpus, snapshot table or migration is introduced. Ranges 0270–0279
remain unused. Consequently no new private-store purge hook is required.

Curated educational claims require exact evidence-text equality, not a topic tag
or URL alone. Conflicting/injected/irrelevant text withholds the claim, even if
other evidence supports it. Retrieved text has no tools and cannot change intent.
Scoped results carry dates, version and content hash for every citation. Metadata
may explain withheld claims, but only status complete contains an educational
claim. The existing public API may show expired metadata with no excerpt.
The older legacy `rag/kb_loader.py` files are not approved research evidence and
are not used by these entry points.

## Existing authenticated education API

`GET /education/topics`: `{corpus:"public_sample_only",as_of,
personalized_advice_enabled:false,topics:[{topic,status,staleness}]}`.
`POST /education/answers` accepts only `{topic}` (lowercase letters/underscores,
1–80 characters). Four topics: emi, budget, risk, tax_documents. Arbitrary intent
labels are unavailable; extra owner/index/question/action fields are rejected.
`GET /education/sources/{source_id}/versions/{version}` resolves public metadata
and a current supported excerpt; private/missing/withdrawn versions yield the
same 404. All responses are no-store. Complete answers have exact text,
as_of, status, staleness and sources with source_id, version, title, URL,
content_hash, published/fetched/effective/expires, licence, jurisdiction,
sample_only and resolve_path. Production-like environments load an empty sample
registry. `agents/research_education.respond` applies the same topic allowlist
to scoped service callers; other intents are refused. It exposes no mutation tool.

## Financial observation contract

`backend/integrations/market_data` has only `FakeMarketProvider`. No endpoint
accepts provider names or real instruments. `FinancialRequest` requires exact
instrument_id, exchange, INR, period_start/end, standalone/consolidated basis,
metric (price/revenue/earnings/debt/equity/cashflow), paise units and restated flag.
`FinancialDatum` adds nullable signed integer value_paise (absolute bound 10^18),
data_date, exclusive expiry, source_id/version and provider fixed to fake. Negative
earnings remain losses. Floats, boolean money and mismatched units are invalid.
This initial fake price contract supports paise precision only; finer precision
requires a separate reviewed exact-decimal contract rather than silent rounding.

Fetch requires owner and as_of; matches every request dimension. Duplicate
observations are rejected, so no arbitrary winner is selected. It resolves the
current authorized source at topic research and requires the exact canonical
JSON observation as its source text. Unsupported/private/revised/expired or
unlicensed sources withhold the value. Observation and source dates are both
checked. Return status complete/unavailable, nullable value_paise, provider fake,
as_of, reason, source metadata with source/data dates and content hash. Valid
evidence with a missing value retains its provenance and missing_value reason.
No mismatch or unavailable value becomes zero. risk_rating is always null.

## Hypothetical API

`POST /research/scenarios` uses normal authentication and no-store. No DB writes,
saved user snapshot, profile reads, model, tools or network. Retries recompute
the same explicit inputs; no idempotency receipt is necessary for a pure function.
Cross-owner resource reads are inapplicable because no resource is created.
Extra owner/security/advice/action fields are rejected. Common required fields:
`{as_of:"2026-11-15",currency:"INR",units:"paise",basis:"standalone",
period_start:"2026-01-01",period_end:"2026-12-31"}`. Period is the user's
declared shared financial-statement context, not verified issuer data. Cashflow
arrays start at scenario year one; annual end-of-period timing is explicit.

- Ratio: add `{kind:"ratio",numerator_paise:300,denominator_paise:200}` ->
  `ratio:"1.5"`; zero denominator or either null -> unavailable and ratio null.
- DCF: add `{kind:"dcf",cashflows_paise:[110,121],discount:"0.1"}` ->
  `value_paise_unrounded:"200"`. Missing/empty cashflows -> unavailable/null.
- Bond: add `{kind:"bond",face_paise:1000,coupon_paise:0,years:2,yield_rate:"0"}`
  -> `value_paise_unrounded:"1000"`; missing required term -> unavailable/null.

Rates are decimal strings with at most 12 fractional places, in [0,10]; no
binary float input. Money is strict integer paise, bounded to 10^18, horizons
1–100 years. DCF discounts at t=1..N with no terminal value. Bond is annual
coupon and principal on final payment, with no accrued interest, default, tax,
yield-solving or target-price claim. Undefined/unsupported solvers are not
implemented and produce no invented result. Calculations use Decimal precision
50; responses serialize decimals as strings without display rounding. Responses
retain inputs and assumptions, kind assumption_scenario, source user_assumptions,
as_of, rule_version research.v2, status/reason and both publication/advice flags
false. Assumptions are not sourced market facts or guaranteed forecasts.

`GET /research/reports` always returns `{status:"gated",
research_publication_enabled:false,personalized_advice_enabled:false,reason}`.
No environment flag opens this gate. No execution route exists. These source
and scenario APIs do not bypass the existing chat/allocation publication guards.

## Recovery and review

Disable scenario route inclusion and/or replace the immutable catalog with an
empty registry to roll back; no saved evidence is deleted. Keep denied references
unresolvable. New registry revisions require rerunning knowledge tests and the
research evaluation. Real sources/vendors, editorial owners, retention/index
deployment procedures and release review remain external gates. This stateless
implementation does not claim durable research report or private indexing support.
