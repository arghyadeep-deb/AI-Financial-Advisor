# Tasks — Financial education, evidence retrieval and research agents

**Backend/synthetic implementation evidence recorded; public research remains gated.** Build prerequisites and pilot subsets follow [implementation order](../implementation-order.md). Read [spec](spec.md) and [plan](plan.md). Use dependency stages, not numerical task order. A task may cover several requirements; the implementation handoff must complete the requirement-to-test matrix for all requirements.

Resume evidence: 2026-11-15, all six tasks' focused tests rerun with
`tests/knowledge tests/allocation tests/portfolio/test_stage_i_advice_gate.py`:
**283 passed in 60.99s**. Exact command, log, full backend result and external
release blockers are recorded in [research progress](../progress-research.md).

- [x] **T1201** Create source registry and ingestion policy. Location: `knowledge_base/ and backend/knowledge/`. Requirements: F012-FR01, F012-FR06.
  - Done when: License/effective-date/expiry required; unapproved source cannot enter production index.
  - Evidence: 2026-11-15, `tests/knowledge/test_registry.py`, `tests/knowledge/test_public_education.py::test_ingestion_contract_invalid`, `tests/knowledge/test_research_contract.py::test_licence_status_denies_both_indexes_and_legacy_metadata` passed within the 177-test focused run. Authorized backend/synthetic scope only; contract in `contracts.md`, full evidence, frontend handoff and external release blockers in `../progress-research.md`.

- [x] **T1202** Implement scoped retrieval and citations. Location: `rag/ and backend/services/`. Requirements: F012-FR02.
  - Done when: Wrong-tenant and stale-source tests fail closed; citations resolve to relevant authorized evidence.
  - Evidence: 2026-11-15, `tests/knowledge/test_research_contract.py::test_scoped_claim_requires_entailment_and_rechecks_correction`, `tests/knowledge/test_public_education.py::test_correction_withdrawal_and_expiry_revalidate_citation`, `::test_api_private_source_same_404_as_missing_even_for_owner` passed within the 177-test focused run. Authorized backend/synthetic scope only; contract in `contracts.md`, full evidence, frontend handoff and external release blockers in `../progress-research.md`.

- [x] **T1203** Implement education and intent boundaries. Location: `agents/ and frontend/`. Requirements: F012-FR03.
  - Done when: Generic question cannot trigger mutations or bypass personalized-advice gate.
  - Evidence: 2026-11-15, `tests/knowledge/test_research_contract.py::test_education_agent_refuses_non_allowlisted_intents` (8 cases), `tests/knowledge/test_public_education.py::test_api_source_resolution_no_mutations_network_or_payload_telemetry`, `tests/knowledge/test_research_api.py::test_scenario_api_exact_read_only_retry_and_publication_gate`, `tests/portfolio/test_stage_i_advice_gate.py` passed within the 177-test focused run. Authorized backend/synthetic scope only; contract in `contracts.md`, full evidence, frontend handoff and external release blockers in `../progress-research.md`.

- [x] **T1204** Implement instrument/financial data contract. Location: `backend/integrations/market_data/`. Requirements: F012-FR04.
  - Done when: Exchange/currency/period mismatches and missing values are rejected or shown unavailable.
  - Evidence: 2026-11-15, `tests/knowledge/test_research_contract.py::test_fake_provider_signed_exact_money_source_dates_and_missing`, `::test_fake_provider_mismatch_never_matches_or_rates_low`, `::test_invalid_provider_contract`, `::test_fake_provider_source_authorization_and_entailment`, `::test_fake_provider_freshness_and_withdrawal` passed within the 177-test focused run. Authorized backend/synthetic scope only; contract in `contracts.md`, full evidence, frontend handoff and external release blockers in `../progress-research.md`.

- [x] **T1205** Implement optional research calculations. Location: `engines/research/`. Requirements: F012-FR05.
  - Done when: Independent ratio/DCF/bond fixtures pass; all forecasts labeled assumptions.
  - Evidence: 2026-11-15, `tests/knowledge/test_research_contract.py::test_independent_ratio_dcf_and_bond_goldens`, `::test_invalid_calculation_rates`, `::test_invalid_or_oversized_calculation_inputs`, `::test_legacy_ratio_rejects_incompatible_context`, `tests/knowledge/test_research_api.py::test_scenario_api_independent_values_and_undefined` passed within the 177-test focused run. Authorized backend/synthetic scope only; contract in `contracts.md`, full evidence, frontend handoff and external release blockers in `../progress-research.md`.

- [x] **T1206** Run held-out research evaluations. Location: `evals/research/`. Requirements: F012-FR02, F012-FR06.
  - Done when: No unsupported numerical claims in release suite; expiry and document injection tested; record research release decision.
  - Evidence: 2026-11-15, `tests/knowledge/test_research_evaluation.py` (49 tests: 48 frozen offline cases plus inventory); 8 supported answers and 40 abstentions, zero unsupported published claims in these cases. Research release decision CLOSED in `../../evals/research/README.md` passed within the 177-test focused run. Authorized backend/synthetic scope only; contract in `contracts.md`, full evidence, frontend handoff and external release blockers in `../progress-research.md`.

See [requirement-to-task acceptance mapping](acceptance.md) for complete planned coverage and evidence requirements.
