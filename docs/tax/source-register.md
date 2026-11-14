# Tax source register — pending qualified verification

2026-11-15: no official data entered/verified, no reviewer appointed, no release
authorized. No official website was accessed. Earlier links and source-check
claims are archival context only and require new qualified verification.

## Fixture v1

tests/fixtures/tax/synthetic-rule-pack-v1.json explicitly has non_official:true,
synthetic_only:true, production_approved:false and review_status:unreviewed.
Every parameter cites synthetic:docs/tax/source-register.md#fixture-v1. All values
are invented test constants, not Indian tax rules. Dates are fixture validity;
reviewed_on is inherited harness metadata, not human tax approval.

Independent example: salary 2600 paise minus invented deduction 100 gives taxable
2500; first 1000 free, next 1000 at 10%, remaining 500 at 20% gives 200; supplement
25% gives 250. Withholding 100 gives payable 150. Salary 2102 yields
(100 + 0.4) × 1.25 = 125.5 rounded half up to 126 paise. Tests use independent
literals around each boundary; none validates an official tax outcome.

## Required official records — all BLOCKED

| Record | Qualified human must establish | Evidence required |
|---|---|---|
| Scope/period | Owner-chosen year/regime/taxpayer/residency/age/income/documents; transition applicability | Signed D04 choice, legal nomenclature, exclusions |
| Authority | Applicable enacted law/amendments/notifications and official departmental guidance | Official publisher URL/document ID, exact provision/page locator, retrieved copy hash and effective/publication dates |
| Salary/adjustments | Components, exemptions/deductions, eligibility/limits | Parameter-by-parameter official references and independently calculated boundaries |
| Rates | Every applicable threshold/rate/rebate/relief/surcharge/supplement and interaction | Exact locators and below/at/above fixtures; no memory-derived values |
| Rounding/settlement | Intermediate/final rounding, withholding/payment credits, refund/payable, fees/interest if supported | Verified provisions and independent paise-level examples |
| Evidence layouts | Exact official version/period, identity and income/withholding semantics | Authorized layout documentation, approved sanitized/synthetic fixtures and parser acceptance |
| Refresh | Replacement applicability, withdrawn packs and affected drafts | New immutable version/hash/replacement_of, rationale and revision tests |
| Review/release | Named qualified reviewer and scope owner; privacy/legal/operational disposition | Reviewer qualification, signed review date and approved digest, independent goldens and separate G4 decision |

A future official contract must bind every statutory parameter to its official
record, verification date and reviewer attestation for the exact digest. Empty
citations, client-supplied approval booleans and synthetic passes cannot open the
gate. Current RulePack accepts no official pack; entry/enablement need review.
