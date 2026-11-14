# Offline tax review contract

All /tax routes require existing bearer authentication and are test-only: CLOSED
in development/staging/production regardless of sandbox flag. Tests additionally
enable TAX_SANDBOX_ENABLED for writes. Reuses owner locks, immutable TaxRevision,
CAS, idempotency, quotas and registered privacy export/purge; no new store.

- POST /tax/cases/parse accepts Operation fields expected_revision:0,
  idempotency_key, reason, plus document_json (UTF-8 JSON string, 1..32000 encoded
  bytes). Content is existing TaxInputs: financial_year and assessment_year both
  SAMPLE-0001, individual/resident:true, employer_count:1, age_at_year_end:35,
  identity_ref:fictional-demo, sources:[{source_id:salary-A,
  layout:synthetic-salary-v1,identity_ref:fictional-demo,
  financial_year:SAMPLE-0001,salary_paise:2600,withholding_paise:100}].
  Unknown/duplicate JSON fields, malformed/oversize data, real forms and ambiguous
  money refuse 422. Parser sets each source evidence_sha256 from exact input bytes,
  overriding a supplied digest. Response is the existing immutable case envelope
  with data.inputs and data.preview. Raw bytes are not retained or sent to models.
  Different bytes have different hashes and conflict on the same operation key.
- POST /tax/cases and /tax/cases/{case_id}/revisions: Operation + data:TaxInputs.
  GET /tax/cases/{case_id}?revision=N returns owned original case/revision.
  Direct structured inputs remain supported in tests; legacy shapes are not
  official-document support. Originals and contradictory fields remain retained.
- POST /tax/cases/{case_id}/reviews: Operation, confirmed, optional resolutions
  [{field:identity|period|income|withholding,source_id,explanation}]. Expected
  revision is the case revision. Returns immutable fields/evidence/conflicts,
  case_revision/confirmed/status. GET /tax/reviews/{id} drills into selected
  source fields and explanation. Original case retains every conflicting source.
- POST /tax/cases/{case_id}/drafts: Operation, expected case revision. Unconfirmed,
  stale/conflicting/unsupported inputs return reasons and persisted:false; no draft
  row. Synthetic success data includes status:synthetic_sample, non_official:true,
  user_visible_results:false, tax_paise, balance_payable_paise, refund_paise,
  exact slab breakdown, evidence, pack_snapshot, pack_vector, sample_case,
  release_gate.status:closed. Regime comparison is unavailable. Label says
  SYNTHETIC DRAFT FOR REVIEW, never filing or advice.
- GET /tax/drafts/{id}: frozen data with current stale and stale_reasons:
  case_revision_changed, review_revision_changed, rule_pack_changed,
  rule_pack_unavailable, rule_pack_not_current as applicable.
- GET /tax/drafts/{id}/export: no-store private JSON attachment, format:
  tax-review-pack-v3, draft label, official_acknowledgment:false, frozen data,
  current stale state and snapshot_sha256. Hash covers canonical UTF-8 JSON data
  (sorted keys, separators comma/colon, ensure_ascii=False). Refresh changes stale
  metadata, never original data/hash. PDF is 422 for new synthetic drafts; the
  old PDF renderer is confined to legacy tests.

Errors: 401 unauthenticated; 404 closed release/missing/foreign; 409 revision/key
conflict; 422 invalid schema/parser; 429 quota. Parser errors do not include raw
payloads or exception details. No values/originals/explanations go to models/traces.

Frontend must keep real results unavailable. An eventual approved review screen
must show scope/period, layout/field sources, original and chosen values,
missing/conflicting evidence, resolution explanation and confirmation. Drafts
must show DRAFT, pack version/source/review status, assumptions/exclusions and
stale reasons. Unknown stays unknown. No filing or acknowledgment control.
Backend tests do not constitute browser or human acceptance.
