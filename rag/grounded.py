"""Exact curated-claim entailment over the governed registry, without a model.

No legacy JSON loaders, arbitrary document prose or tool execution are used.
Resolve again at display time: stored citations are references, not permissions.
"""
from datetime import date

from backend.knowledge.registry import Registry


def grounded_claim(topic: str, text: str, registry: Registry, *, owner_id: int, as_of: date):
    evidence = registry.retrieve(topic, owner_id=owner_id, as_of=as_of)
    supported = bool(evidence) and all(v.text == text for v in evidence)
    return {
        'status': 'complete' if supported else 'unavailable',
        'text': text if supported else '',
        'as_of': as_of,
        # Metadata may explain a withheld answer; it never establishes entailment.
        'citations': [{
            'source_id': v.source_id, 'version': v.version, 'hash': v.content_hash,
            'url': str(v.url), 'published': v.published, 'fetched': v.fetched,
            'effective': v.effective, 'expires': v.expires,
        } for v in evidence],
    }
