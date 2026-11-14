"""Read-only education entry point. No free-text routing, tools or mutations.

An explicit topic allowlist makes requests for securities, trades, personal
advice and guarantees unavailable regardless of profile or feature flags.
"""
from datetime import date

from backend.knowledge.education import GLOSSARY, educate
from backend.knowledge.registry import Registry


def respond(topic: str, registry: Registry, *, owner_id: int, as_of: date):
    if topic not in GLOSSARY:
        return {'status': 'refused', 'text': '', 'citations': [],
                'reason': 'Only generic education topics are supported',
                'personalized_advice_enabled': False}
    return dict(educate(topic, registry, owner_id=owner_id, as_of=as_of),
                personalized_advice_enabled=False)
