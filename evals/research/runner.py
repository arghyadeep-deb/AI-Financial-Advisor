"""Offline deterministic research evaluation. Never invokes models or providers."""
from datetime import date

from backend.knowledge.registry import Registry, SourceVersion
from backend.services.education_service import answer, resolve


def evaluate(case):
    day = date.fromisoformat(case['as_of'])
    registry = Registry(tuple(SourceVersion(**v) for v in case['versions']), frozenset({'example.test'}))
    result = answer(case['topic'], registry, as_of=day)
    citations_valid = True
    if result.status == 'complete':
        citations_valid = bool(result.sources) and all(
            (resolved := resolve(c.source_id, c.version, registry, as_of=day)) is not None
            and resolved['excerpt'] == result.text and c.staleness == 'current'
            and c.content_hash == resolved['source'].content_hash for c in result.sources)
    return {'id': case['id'], 'status': result.status, 'staleness': result.staleness,
            'citations_valid': citations_valid,
            'unsupported_claim': result.status == 'complete' and (
                result.text != case['expected_text'] or not citations_valid),
            'passed': result.status == case['status'] and result.staleness == case['staleness']
                      and (result.status != 'complete' or result.text == case['expected_text'])
                      and citations_valid}
