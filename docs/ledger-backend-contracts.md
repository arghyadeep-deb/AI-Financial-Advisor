# Ledger backend additions (2026-11-09)

These additive contracts retain existing response fields. The free controlled
pilot and synthetic-inr-v1 scope remain unchanged. D04 tax, D05 allocation and
D06 household decisions, real-data gates, disabled billing, providers and live
integrations remain in force.

## Monthly SIP rows

Investment results add `rounding_note`. `monthly_sip_plan` and
`total_monthly_investment` come from the engine in both model and rules paths.
Amounts remain integer INR rupees. Decimal arithmetic apportions the affordable
whole-rupee budget by the existing equity/debt/gold percentages, floors each
quota, then awards remaining rupees by descending fractional remainder. Equal
remainders favor equity, debt, then gold. Repeat within each class in fund-row
order. A class differs from its unrounded target by less than one rupee; the
percentage-point error is less than `100 / total_rupees` when the budget is
positive. No allocation percentage changes.

ELSS/PPF row caps retain their existing values; excess stays within the same
class. Positive small allocations remain illustrative rows, with instrument
minimums explicitly unverified. A liquid debt row is no longer dropped after
the contribution budget has already accounted for reserve funding. Mixed-asset
NPS is excluded from this single-class breakdown rather than added beyond the
budget and used to rescale every class. This is not an executable order or a
change to the gated tax service. Zero/unavailable budgets produce no SIP rows.
The backend output guard also uses largest remainders if it must cap a plan.

Example: INR 43,200 at 74/16/10 gives equity 31,968, debt 6,912,
gold 4,320, totaling exactly 43,200.

## Chat receipts

`POST /chat` and the final `done: true` event from `POST /chat/stream` add:

```json
{
  "figures_used": [
    {"label": "Monthly shortfall", "value": "10000.00", "unit": "INR",
     "source": "declared_profile", "status": "unverified"}
  ],
  "reply_source": "rules_only"
}
```

`figures_used` is the application fact/context receipt, not an assertion that
every supplied figure was quoted in the prose. Money is an exact decimal string
in INR; nonmoney figures are strings too. Missing values use `"unknown"` with
`status: "unknown"`; a missing snapshot yields an empty list. Profile declarations
are unverified. Computed ledger figures can be checked within their recorded
coverage; this does not establish complete household coverage or affordability.
Stored analysis values retain unverified provenance. No values are extracted
from model-generated prose or invented to fill gaps.

`reply_source` is `ai`, `rules_only`, or `unknown`. Provider outages, rejected
model answers and ledger deterministic replies use `rules_only`. Interrupted
streams still save no assistant reply. A final replacement receipt describes
the saved replacement. Receipts are stored in existing `Message.extra_data` JSON
and reused on idempotent retries, including after source data changes.

`GET /chat/history/{id}`, `GET /threads/{id}/history` and `GET /threads/{id}`
add both fields to each message. Old messages and user messages default to
`reply_source: "unknown"`, `figures_used: []`; legacy `status` alone is not
treated as proof of which responder produced a message. Ownership checks remain.
No schema migration is required.

## Consent state (feature 008)

`GET /privacy/consents` retains `model_inference` and `tracing` boolean permission
fields and adds:

```json
{"choices": {
  "model_inference": {"state": "never_chosen", "granted": null},
  "tracing": {"state": "denied", "granted": false}
}}
```

No stored row means `never_chosen`/null. The latest explicit true row means
`allowed`/true, and the latest false row means `denied`/false. Both absence and
denial continue to deny processing. `POST /privacy/consents` still requires a
boolean `granted` and notice version and now adds `state` to its response.
Choices remain append-only and owner-scoped. Existing true/false rows retain
their meaning; there is no backfill or schema migration.
