# Tax framework scope — 2026-11-15

Supersedes earlier Stage H/H2 scope claims. No official period, regime or taxpayer
scope is selected or approved (D04/T401). Every tax API route, including old draft
reads/downloads, refuses access outside the isolated test environment, regardless
of TAX_SANDBOX_ENABLED. The pure publication gate is always CLOSED, including for
fabricated approval metadata. Official enablement needs a reviewed code change.

| Dimension | Offline synthetic fixture v1 | Required real-user decision |
|---|---|---|
| Period | Exact SAMPLE-0001 in both period fields | Year and legal period nomenclature; no adjacent-year substitution |
| Regime | Exact sample; no comparison | Explicit regime; each comparison requires separately verified packs |
| Taxpayer | Fictional adult resident individual, one employer | Residency, age, person and income scope |
| Income | Explicit salary integer paise | Supported components; no bank-inflow inference |
| Evidence | synthetic-salary-v1 JSON; fictional identities | Official form/layout/version and authorized fixtures |
| Deductions | Invented pack deduction; other claims refused | Official eligibility/limits and independent boundaries |
| Withholding | Explicit paise; missing blocks persisted draft | Source/payment completeness and settlement rules |
| Arithmetic | Invented slabs/supplement; rational intermediates, aggregate half-up paise | Official rounding and applicable adjustments |
| Ceiling | Final synthetic slab bound; excess refused | Approved boundaries and interactions |
| Source | Synthetic citation per parameter | Official locator, period and qualified review |
| Output | SYNTHETIC DRAFT FOR REVIEW, never filing or advice | Closed; no acknowledgment, certification or filing |

Form 16, AIS, 26AS, Form 168, PDF, OCR, protected files, bank statements, additional
income, multiple employers, nonresidents, other taxpayers, deductions/allowances
and real periods are unsupported. Document names here are exclusions, not claims
about legal applicability. No network, portal or external sharing occurs.

Identity/period/income/withholding disagreement pauses review. Resolution selects
a retained source field with explanation; the income/withholding source itself
must match the case identity and period. Originals remain immutable. Corrections
require fresh review; missing evidence never becomes zero.

The new synthetic pack is a SHA256-pinned test fixture. Drafts capture its version,
replacement link, citations, time window, scope, rounding, parameters and digest.
Case/review revision, changed/missing pack and expiry mark drafts stale without
changing their frozen amounts/hash. No annual auto-selection occurs.

H2 files moved from knowledge_base/tax to tests/fixtures/tax/legacy-unverified;
their loader and the old salary estimator refuse non-test execution. Existing
arithmetic regression expectations are preserved, not official validation or an
available pack in the new framework. Archived source-check claims are unapproved.
The legacy estimator constants also are not adopted into the new pack framework.

Existing immutable TaxRevision storage and registered privacy export/purge suffice;
no migration needed, range 0280–0289 unused. No frontend changes.
