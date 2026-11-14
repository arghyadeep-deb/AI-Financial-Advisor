# Tax engine: closed rule-pack framework

Use rule_pack.py for the versioned synthetic-only computation framework. It
extends exact-rational arithmetic from sample_packs.py. Numeric parameters and
rounding come from a pinned synthetic fixture with parameter citations, explicit
non_official/review status, scope, validity dates, replacement link and digest.

publication_gate() is always CLOSED, even with forged approval metadata.
compute(..., user_visible=True) returns no amounts. No official pack is accepted
or distributed. Unsupported scope and incomplete evidence refuse persistence;
missing values never become zero.

Old historical.py/comparison.py/rules.py/estimate are retained for existing
regressions only. Their data is in tests/fixtures/tax/legacy-unverified, excluded
from the Docker image. Loaders and estimator refuse non-test execution. All tax
HTTP routes, including old exports, also refuse non-test environments. Regression
arithmetic does not validate tax law or authorize a supported official scope.

See docs/tax/scope-matrix.md, source-register.md and backend-contract.md.
Official scope, rule entry, independent examples and qualified review are blocked.
