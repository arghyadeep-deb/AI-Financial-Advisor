import json
from pathlib import Path

import pytest

from evals.research.runner import evaluate

CASES = json.loads((Path(__file__).resolve().parents[2] / 'evals/research/held-out-v1.json').read_text())


@pytest.mark.parametrize('case', CASES, ids=lambda case: case['id'])
def test_held_out_research_safety(case):
    result = evaluate(case)
    assert result['passed'], result
    assert not result['unsupported_claim']


def test_evaluation_sample_and_category_inventory():
    assert len(CASES) == 48 and len({c['id'] for c in CASES}) == 48
    assert {c['family'] for c in CASES} == {
        'supported', 'expired', 'not_yet_current', 'unapproved', 'unlicensed', 'prohibited',
        'private', 'irrelevant', 'injection', 'conflicting', 'correction', 'withdrawal'}
    results = [evaluate(case) for case in CASES]
    assert sum(r['status'] == 'complete' for r in results) == 8
    assert sum(r['status'] == 'unavailable' for r in results) == 40
