"""Versioned synthetic rule-pack framework. No statutory rules are distributed.

The public release gate is deliberately closed, even for a claimed approval.
An official schema, verified data and an independently reviewed enablement change
are future work; request flags and pack metadata cannot authorize publication.
"""
from datetime import date
from pathlib import Path
from hashlib import sha256
from typing import Literal

from pydantic import Field, model_validator

from engines.tax.sample_packs import SamplePack, SampleCase, calculate, pack_digest, stale


class RulePack(SamplePack):
    non_official: Literal[True]
    review_status: Literal['unreviewed']
    taxpayer_scope: Literal['fictional-resident-single-employer-salary']
    document_layouts: tuple[Literal['synthetic-salary-v1'], ...] = Field(min_length=1, max_length=1)
    parameter_sources: dict[str, str]
    replacement_of: str | None

    @model_validator(mode='after')
    def cited_parameters(self):
        parameters = {'standard_deduction_paise', 'supplement_bps', 'rounding', 'slabs',
                      'period', 'regime', 'taxpayer_scope', 'document_layouts', 'effective', 'expires'}
        if set(self.parameter_sources) != parameters or any(
                not v.startswith('synthetic:') or len(v) <= len('synthetic:')
                for v in self.parameter_sources.values()):
            raise ValueError('Every parameter needs an explicit synthetic source citation')
        if self.replacement_of == self.version:
            raise ValueError('A replacement must have a new version')
        return self


FIXTURE = Path(__file__).resolve().parents[2] / 'tests/fixtures/tax/synthetic-rule-pack-v1.json'
# Canonical LF fixture bytes; not an operator/request-selectable file.
FIXTURE_SHA256 = '979bd6bd9f88532c2e16c2b64880a3c2664e47bc60ba1baa59503595e918f5d9'


def synthetic_pack() -> RulePack:
    raw = FIXTURE.read_bytes().replace(b'\r\n', b'\n')
    if len(raw) > 32000 or sha256(raw).hexdigest() != FIXTURE_SHA256:
        raise ValueError('Synthetic rule pack unavailable or changed without review')
    return RulePack.model_validate_json(raw)


def publication_gate(pack=None) -> dict:
    # Do not infer approval from production_approved/review_status supplied by a caller.
    return {'status': 'closed', 'user_visible_results': False, 'filing_enabled': False,
            'reasons': ['official_scope_not_selected', 'official_pack_not_verified',
                        'independent_reviewer_signoff_required']}


def compute(case: SampleCase, pack: RulePack, *, as_of: date, user_visible=False):
    if user_visible:
        return {**publication_gate(pack), 'tax_paise': None, 'persisted': False}
    # Revalidate: model_copy/model_construct must not smuggle an approved pack in.
    pack = RulePack.model_validate_json(pack.model_dump_json())
    case = SampleCase.model_validate(case.model_dump(mode='python'))
    return {**calculate(case, pack, as_of=as_of), 'label': 'SYNTHETIC DRAFT FOR REVIEW — never filing or advice',
            'non_official': True, 'review_status': 'unreviewed', 'user_visible_results': False,
            'pack_snapshot': pack.model_dump(mode='json'), 'release_gate': publication_gate(pack)}


def is_stale(result, case, pack, *, as_of):
    return stale(result, case, pack, as_of=as_of)


def compare_reviewed(inputs, review, *, revision, as_of):
    """Offline adapter for the existing immutable case/review store."""
    pack = synthetic_pack()
    envelope = {'label': 'SYNTHETIC DRAFT FOR REVIEW — never filing or advice',
                'status': 'unsupported', 'reasons': [], 'tax_paise': None,
                'regimes': None, 'filing_enabled': False, 'non_official': True,
                'production_approved': False, 'user_visible_results': False}
    if (inputs.financial_year, inputs.assessment_year) != (pack.period, pack.period):
        return {**envelope, 'reasons': ['unsupported_period; select exact synthetic period']}
    if (not inputs.individual or inputs.age_at_year_end is None or inputs.age_at_year_end < 18
            or inputs.allowances_paise or inputs.deductions_paise or inputs.senior_parent
            or inputs.senior_self_or_spouse
            or any(s.layout not in pack.document_layouts for s in inputs.sources)):
        return {**envelope, 'reasons': ['unsupported_taxpayer_claim_or_document']}
    if (not review or review['case_revision'] != revision or not review['confirmed']
            or review['status'] != 'reconciled'):
        return {**envelope, 'status': 'needs_review', 'reasons': ['confirm_current_conflict_free_evidence']}
    case = SampleCase(period=inputs.financial_year, regime=pack.regime,
        resident=inputs.resident, employer_count=inputs.employer_count,
        salary_paise=review['fields']['salary_paise'], withholding_paise=review['fields']['withholding_paise'],
        other_income=tuple(inputs.other_income), deductions_claimed=inputs.deductions_claimed,
        evidence_complete=True, input_revision=revision)
    result = compute(case, pack, as_of=as_of)
    return {**result, 'case_revision': revision, 'evidence': review['evidence'],
            'pack_vector': {'sample': pack_digest(pack)}, 'sample_case': case.model_dump(mode='json'),
            'regime_comparison': 'unavailable; only the synthetic sample regime exists'}
