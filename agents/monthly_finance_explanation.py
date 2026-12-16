"""Read-only explanations: models select references, application renders facts.

No provider is configured here. The optional callable receives only metric IDs
and coverage booleans, never descriptions, identities, source rows or amounts.
"""
from backend.core.money import check_paise

METRICS = {
    'income_paise': 'Recognized income',
    'spending_paise': 'Net spending',
    'debt_payment_paise': 'Debt payments (EMIs)',
    'cash_remaining_paise': 'Cash remaining',
    'recognized_surplus_paise': 'Recognized surplus before debt payments',
    'shortfall_paise': 'Shortfall',
}


def explain(snapshot, *, selector=None):
    facts = snapshot['metrics']
    keys = [key for key in METRICS if key in facts]
    selected = keys
    status = 'deterministic'
    if selector is not None:
        try:
            proposal = selector({'metric_ids': keys,
                'selected_scope_complete': bool(snapshot['selected_scope_complete'])})
            if (type(proposal) is not dict or set(proposal) != {'metric_ids'}
                or type(proposal['metric_ids']) is not list
                or not proposal['metric_ids'] or len(proposal['metric_ids']) > len(keys)
                or any(type(k) is not str or k not in keys for k in proposal['metric_ids'])
                or len(set(proposal['metric_ids'])) != len(proposal['metric_ids'])):
                raise ValueError('Invalid narrative references')
            # All core facts remain visible even when a model selects the order.
            selected = proposal['metric_ids'] + [k for k in keys if k not in proposal['metric_ids']]
            status = 'model_ordered_facts'
        except Exception:
            status = 'fallback'
    segments = []
    for key in selected:
        amount = facts[key]
        if amount is not None:
            check_paise(amount)
        segments.append({'metric_id': key, 'value_paise': amount,
            'text': f"{METRICS[key]}: " + ('unavailable' if amount is None else
                ('-' if amount < 0 else '') + f'INR {abs(amount)//100}.{abs(amount)%100:02d}') + '.'})
    warning = ('Selected account coverage is complete.' if snapshot['selected_scope_complete'] else
               'Selected account coverage is incomplete or unverified.')
    return {'narrative_status': status, 'narrative_segments': segments,
        'narrative': ' '.join(s['text'] for s in segments) + ' ' + warning +
            ' Household inventory is unconfirmed. Historical surplus does not establish investment capacity.'}
