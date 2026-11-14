# Tax lane progress — 2026-11-15

Branch codex/tax. Backend/engine/tests/docs/specs only. No frontend, network,
provider, real personal/bank data, migration, deployment or git metadata writes.
No git add/commit attempted per Round 2 instructions; owner commits the working
tree. Range 0280–0289 unused: existing immutable TaxRevision and privacy registry
are reused. No other lane's files or implementation-progress.md edited.

Starting revision: d16a7b111ce2320d54cbeae07d071d0c0e7034f5. No commit produced.

Read implementation order, financial rules, release gates, review checklist, all
004 feature files and prior priv-ops/finance/planning-alloc evidence. Existing
case/review revisions, source reconciliation, CAS/replay, privacy hooks and PDF
regressions already worked; no duplicate infrastructure was created.

## Per-task disposition

| Task | Status and changed/reused files | Executed tests (2026-11-15) |
|---|---|---|
| T401 | BLOCKED official scope; synthetic-only contract added in engines/tax/rule_pack.py and tests/fixtures/tax/synthetic-rule-pack-v1.json | test_rule_pack_framework.py independent_synthetic_boundaries (12), synthetic_unsupported_has_reason_and_no_amount (7), pack_schema_refuses_approval_and_missing_provenance (6), within R1/R2 234 passed; not official examples |
| T403 | Backend complete for synthetic JSON; official layouts and UI pending. backend/finance/tax/parser.py, backend/schemas/tax.py, backend/controllers/tax_controller.py; reused reconcile | test_rule_pack_framework.py parser preservation (1), malformed/oversize/duplicate/injection refusal (8), layout/period/money refusal (5), owned lifecycle (1); test_stage_h.py owned_review_replay_conflicts_and_originals and four conflicts_pause_until_explicit_evidence_review cases; R1/R2 |
| T404 | Versioned SYNTHETIC framework complete; no statutory calculator. engines/tax/rule_pack.py; reuses sample_packs exact Fraction computation | 12 independent invented boundary cases, 7 unsupported cases, unknown withholding/expiry, provenance/approval validation and tampered pin/model-copy refusal; R1/R2 |
| T405 | Backend complete; UI pending. backend/services/tax_service.py, controller; reused case/review/evidence and export storage | test_rule_pack_framework.py::test_owned_parser_review_export_refresh_and_revision; test_stage_h.py::test_draft_export_consistency_stale_and_private_evidence; ::test_pack_changes_unavailable_and_quota_refusals; R1/R2 |
| T406 | Backend regression/review evidence complete; release limits documented | tests/tax plus tests/test_stage_e.py R0/R1/R2; exact conflicts, wrong owner, raw trace exclusion, privacy deletion/restore, quota, two-session CAS/replay, PDF consistency; no human/official validation claimed |
| T407 | Scope matrix/source register written, task BLOCKED on exact official scope/data/review. docs/tax/scope-matrix.md and source-register.md; README/archival notices refreshed | Contract reviewed against schema/engine; no official source fetched, no fabricated statutory data or sign-off. Synthetic provenance validated in 6 schema cases within R1/R2 |
| T408 | Conflict review reused; closed release gate implemented. rule_pack.py, tax_service.py, tax_controller.py; historical.py and legacy estimator quarantined | test_rule_pack_framework.py::test_publication_gate_cannot_be_opened_by_flags_or_approval (4 environments); ::test_all_tax_reads_writes_and_exports_closed_outside_tests (3 environments); existing identity/period/income/withholding conflict and cross-source mixing tests; R1/R2 |
| T409 | Backend complete for synthetic boundaries/refresh; frontend/official goldens pending | 12 independent synthetic boundaries; test_owned_parser_review_export_refresh_and_revision proves replacement/digest staleness, source correction, re-review requirement and byte-stable data/hash; pin test and existing pack unavailable/change regressions; R1/R2 |

Exact test names are in 004/tasks.md and the acceptance evidence section. Task
checkboxes remain open for T401/T407 and UI-dependent T403/T405/T409. Checked
backend subparts do not represent full feature or official-tax acceptance.

## Changes and review findings

New framework accepts only non_official:true, synthetic_only:true,
production_approved:false, review_status:unreviewed. Every parameter has a source
citation; bounded schemas, digest pins, explicit period/regime/scope, immutable
pack snapshot and replacement version prevent silent substitutions. No official
schema exists. Public computation always returns CLOSED with no amounts even
when caller metadata claims approval; source fields never reach an LLM.

Finding: prior historical-looking packs could produce sandbox output in
development and downloads did not recheck release status. Fixed by closing every
tax route and direct case/evidence reads outside test, regardless of flag.
H2 JSON data moved unchanged from knowledge_base/tax to the Docker-excluded
tests/fixtures/tax/legacy-unverified directory. Old salary constants likewise moved
to a labelled retired regression fixture; rules.py contains only the old contract
and a test-only loader. Historical pack loader/estimator refuse non-test execution.
Existing tests were neither deleted nor weakened. These tests preserve regression
behavior, not a claim that prior rates are official or independently approved.
Archived docs now explicitly defer to the new scope/source register.

Parser accepts bounded UTF-8 synthetic JSON only, rejects duplicate keys, unknown
fields, real layouts, malformed data and ambiguous money. It records input byte
SHA256 on each source while retaining all source field values. Income/withholding
chosen from another identity/period still pauses. Missing withholding blocks a
persisted draft; the pure arithmetic harness retains nullable settlement.

Drafts and exports retain frozen input/review/pack evidence, explicit SYNTHETIC
DRAFT label, non-official/unreviewed flags, no acknowledgment/filing/advice, and
current stale reasons. New pack/case/review revisions never mutate old amounts.
New synthetic export is JSON only; no misleading real-year filename. Existing
PDF remains test-only; no PDF/official document parsing claim.

## Tests and evidence

All commands from this worktree use the mandated venv, synthetic data and isolated
SQLite databases created through real migrations. External providers/traces are
disabled/faked by tests/conftest.py. tests/web never run.

R0 (existing baseline before changes):
`..\..\.venv\Scripts\python.exe -m pytest tests/tax tests/test_stage_e.py -q -p no:warnings -p no:cacheprovider`
— **185 passed in 30.58s**, exit 0.

R1 (new framework/parser/gates): same command — **234 passed in 42.74s**, exit 0.
R2 (after retiring legacy constants/pack files and refreshing documents): same
command — **234 passed in 45.21s**, exit 0. Includes 49 new test instances. Counts
overlap by task; do not add them as separate independent acceptance datasets.

Fixture v1 canonical LF SHA256:
`979bd6bd9f88532c2e16c2b64880a3c2664e47bc60ba1baa59503595e918f5d9`.
This is regression evidence only; no blind/official golden evaluation claimed.

Required full backend command:
`..\..\.venv\Scripts\python.exe -m pytest tests --ignore=tests/web -q -p no:warnings -p no:cacheprovider`

Result: RUNNING; full output in evals/results/tax-2026-11-15/full-backend.txt.
Final result and any unrelated failures will be recorded before handoff.

### Resume review

Resumed on 2026-11-15; retained the existing lane work and documented fixture
relocations. No additional files deleted or migrations introduced. Reviewed the
required specs and prior lane evidence again. Corrected the stale parser module
description in backend/schemas/tax.py.

Added tests for model-copy money validation and malformed Unicode request
rejection. The initial resume focused run was **236 passed, 2 failed in 89.85s**
(evals/results/tax-2026-11-15/targeted-resume.txt): JSON serialization converted
copied boolean money to an integer before validation, and the new Unicode test
expected a controller message instead of the existing request validator message.
The engine now validates Python values before arithmetic; the Unicode assertion
checks the actual safe 422 contract and absence of input echo. No pre-existing
test was changed or weakened. New test names:
`test_compute_revalidates_copied_case_money` (three cases) and
`test_parser_route_refuses_invalid_unicode_without_echo`.

An early full-suite attempt (full-backend-resume.txt) was interrupted before
completion to run these additional checks; it is not a passing result. The
previous run's full-backend.txt also has only partial output. Final focused and
full results will supersede these incomplete attempts below.

R3 final focused resume command (same focused command as R0): **238 passed in
93.91s (0:01:33)**, output in
`evals/results/tax-2026-11-15/targeted-resume-final.txt`. Includes all previously
recorded task evidence plus four new instances (53 new instances total compared
with R0). This is regression evidence, not independent statutory acceptance.

## Frontend needed

No frontend edits. The entire tax API is CLOSED outside tests; do not display a
user calculator or enable the synthetic results. Detailed API schema, errors and
examples are in docs/tax/backend-contract.md. Eventual approved UI must show:

- T403: POST /tax/cases/parse Operation + document_json; response case envelope
  with original data.inputs, per-source evidence_sha256, data.preview.conflicts.
  GET /tax/cases/{case_id}?revision=N retains all originals. POST
  /tax/cases/{case_id}/reviews Operation + confirmed + resolutions
  [{field,source_id,explanation}], expected case revision. GET /tax/reviews/{id}
  exposes selected fields/evidence/explanation. Show conflicting/missing identity,
  period, income, withholding, original versus selected values and confirmation.
- T405: POST /tax/cases/{case_id}/drafts Operation; persisted:false with reasons
  is not success. GET /tax/drafts/{id} gives frozen data plus stale/stale_reasons;
  GET /tax/drafts/{id}/export private no-store JSON provides snapshot_sha256,
  official_acknowledgment:false and DRAFT label. Show source field drill-down,
  pack snapshot/version/citations, non_official/unreviewed status, scope/assumptions,
  nullable settlement and exclusions. Never show unknown as zero or a filing action.
- T409: edits require new case revision/review; pack replacement/correction marks
  old draft stale, without changing frozen numbers. Show stale reasons and rebuild
  action; unsupported regime comparison is unavailable, never approximated.
  New synthetic PDF is 422. Closed surface is 404 with release-gate reason;
  401 auth, 409 revision/key conflict, 422 bad input, 429 quota remain distinct.

## Blocked

- **T401 / D04:** owner must choose the exact supported period (including applicable
  legal period naming/transition), regime, taxpayer/residency/age, salary scope,
  documents/layout versions and exclusions. SAMPLE-0001 is not that decision.
- **T401/T407 official data:** qualified human must enter all applicable official
  parameters/eligibility/rounding/settlement rules with exact source locators,
  effective dates and retrieved source hashes, and independent official boundary
  examples. No slabs/limits/sections invented from memory or fetched on network.
- **Reviewer sign-off / G4:** named qualified reviewer must verify exact pack
  digest, parameter provenance and independent goldens; owner/legal/privacy/ops
  disposition and separately reviewed gate enablement required. No official pack
  exists and the gate stays closed. Synthetic tests cannot supply this approval.
- **T403 official parser:** approved period-specific form documentation, authorized
  layouts/fixtures and scanner/runtime/storage decision required; JSON parsing is
  not Form16/AIS/26AS/Form168/PDF/OCR support.
- **T403/T405/T409 UI:** other worker must implement/review approved frontend
  states and browser/accessibility behavior; no browser evidence claimed here.
- **Commits:** Round 2 prohibits attempts because shared worktree metadata is
  outside this sandbox. All edits remain uncommitted for the owner's worker.

No migration/new-store recovery claim, PostgreSQL execution, production retention,
real-law accuracy, statutory completeness, human approval or public release is
implied by the backend fixture results.
