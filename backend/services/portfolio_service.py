"""Single owned observation boundary. No price feed, inference or orders."""
import csv
import io
import json
from datetime import date, datetime
from decimal import Decimal
from uuid import uuid4
from zoneinfo import ZoneInfo
from fastapi import HTTPException
from pydantic import ValidationError
from backend.finance.ledger import atomic, lock_owner
from backend.core.money import check_paise
from backend.core.telemetry import traceable
from backend.models.models import PortfolioRevision, User
from backend.schemas.portfolio import Holdings, Observation
from engines.portfolio import Position, metrics, shock


def today():
    return datetime.now(ZoneInfo('Asia/Kolkata')).date()


def get(db, owner, kind, revision=None):
    q = db.query(PortfolioRevision).filter_by(user_id=owner, kind=kind)
    if revision is not None:
        q = q.filter_by(revision=revision)
    row = q.order_by(PortfolioRevision.revision.desc()).first()
    if row is None:
        raise HTTPException(404, 'Portfolio resource not found.')
    return row


def describe(row):
    result = {'id': row.id, 'kind': row.kind, 'revision': row.revision,
              'data': row.data, 'created_at': row.created_at.isoformat()}
    if row.kind == 'suitability':
        from backend.finance.suitability import Suitability
        result['assessment'] = row.request.get('suitability_assessment') or Suitability.model_validate_json(json.dumps(row.data)).assessment()
    return result


@atomic
@traceable(name='portfolio_revision')
def write(db, owner, kind, payload):
    lock_owner(db, owner, bump=False)
    request = {'kind': kind, **payload.model_dump(mode='json')}
    prior = db.query(PortfolioRevision).filter_by(user_id=owner, operation_key=payload.idempotency_key).first()
    if prior:
        if {k: v for k, v in prior.request.items() if k != 'suitability_assessment'} != request:
            raise HTTPException(409, 'Idempotency key reused with different input.')
        db.rollback()
        return describe(prior)
    before = db.query(PortfolioRevision).filter_by(user_id=owner, kind=kind).order_by(PortfolioRevision.revision.desc()).first()
    revision = before.revision if before else 0
    if revision != payload.expected_revision:
        raise HTTPException(409, 'Revision changed; reload before retrying.')
    data = payload.data.model_dump(mode='json')
    if kind == 'holdings':
        if payload.data.as_of > today():
            raise HTTPException(422, 'Future holdings require review; cannot confirm as observed.')
        # Validate aggregate arithmetic before storing. Missing quotes remain missing.
        valuation_data(data, today())
    elif kind == 'suitability':
        if data['revision'] != revision + 1:
            raise HTTPException(422, 'Answer revision must equal the next stored revision.')
        request['suitability_assessment'] = payload.data.assessment()
    else:
        raise ValueError('Unsupported portfolio document')
    row = PortfolioRevision(id=str(uuid4()), user_id=owner, kind=kind, revision=revision+1,
        operation_key=payload.idempotency_key, request=request, data=data)
    db.add(row)
    db.commit()
    return describe(row)


def valuation_data(data, as_of):
    book = Holdings.model_validate(data)
    positions = tuple(Position(observation_id=str(i), account_ref=p.account_ref, instrument_id=p.instrument_id,
        issuer_id=p.issuer_id, asset_class=p.asset_class, currency=p.currency, units=Decimal(p.units),
        price_paise=p.price_paise, price_date=p.price_date, source_id=p.price_source,
        source_version=p.price_version, expires=p.price_expires, cost_basis_paise=p.cost_basis_paise,
        corporate_actions_supported=p.corporate_actions_supported)
        for i, p in enumerate(book.observations) if not p.closed)
    result = metrics(positions, as_of=as_of)
    if not positions and book.inventory_complete:
        # Explicitly confirmed empty/closed inventory is distinct from a missing price.
        result.update(status='complete', total_value_paise=0, known_subtotal_paise=0)
    stale = book.as_of != as_of
    dated = metrics(positions, as_of=book.as_of) if stale else result
    if stale and not positions and book.inventory_complete:
        dated = {**dated, 'total_value_paise': 0}
    # User confirmation is a declaration, never independent price/ownership verification.
    return {**result, 'dated_total_value_paise': dated['total_value_paise'],
        'total_value_paise': None if stale or not book.inventory_complete else result['total_value_paise'],
        'status': 'partial' if stale or (not book.inventory_complete and result['status'] != 'unavailable') else result['status'],
        'absolute_gain_paise': None if stale or not book.inventory_complete else result['absolute_gain_paise'],
        'issuer_hhi': None if stale or not book.inventory_complete else result['issuer_hhi'],
        'observation_date': book.as_of.isoformat(), 'stale': stale,
        'verification': 'owner_confirmed_unverified', 'inventory_complete_declared': book.inventory_complete,
        'coverage': ['owner_confirmed_unverified'] + (['stale_observations'] if stale else []) +
                    ([] if book.inventory_complete else ['inventory_incomplete']),
        'verified_net_worth_eligible': False,
        'concentration_method': 'Issuer HHI=sum((issuer value/priced value)^2); unknown issuer separately labelled.',
        'observations': data['observations']}


def valuation(db, owner, as_of=None, revision=None, *, details=False):
    day = as_of or today()
    if day > today():
        raise HTTPException(422, 'Future valuation date unsupported.')
    try:
        row = get(db, owner, 'holdings', revision)
    except HTTPException as exc:
        if exc.status_code != 404 or revision is not None or db.get(User, owner) is None:
            raise
        # No declared book is unknown, distinct from confirmed empty inventory.
        return {'status': 'unavailable', 'total_positions': 0,
                'observations': [], 'total_value_paise': None}
    if date.fromisoformat(row.data['as_of']) > day:
        raise HTTPException(422, 'Observation postdates requested valuation.')
    result = {'holdings_revision': row.revision, **valuation_data(row.data, day)}
    if details:
        current = get(db, owner, 'holdings')
        result.update(holdings_snapshot_id=row.id, superseded=row.revision != current.revision)
    return result


def consumer_snapshot(db, owner, *, consumer, as_of=None):
    """Owned 007/011 handoff, observed only; never an additive balance.

    Consumers retain this token and recheck it before publishing. Immutable
    holdings revisions include quote corrections, so no separate quote store
    or second invalidation mechanism is required.
    """
    if consumer not in {'007', '011'}:
        raise ValueError('Unsupported portfolio consumer')
    view = valuation(db, owner, as_of)
    return {'schema_version': 'portfolio-consumer.v1', 'consumer': consumer,
        'owner_id': owner, 'status': view['status'], 'as_of': view.get('as_of'),
        'observation_date': view.get('observation_date'), 'coverage': view.get('coverage', ['holdings_missing']),
        'source_revision_vector': {'holdings_revision': view.get('holdings_revision'),
            'quotes': view.get('source_revision_vector', {})},
        'value_paise': view['total_value_paise'], 'observations': view['observations'],
        'verification': 'owner_confirmed_unverified', 'projected': False,
        'returns_method': 'unavailable_without_dated_performance_evidence',
        'merge_policy': 'reconcile_account_instrument_identity_before_inclusion',
        'verified_net_worth_eligible': False, 'public_eligible': False}


def consumer_stale(db, owner, snapshot):
    if snapshot['owner_id'] != owner:
        raise HTTPException(404, 'Portfolio resource not found.')
    current = consumer_snapshot(db, owner, consumer=snapshot['consumer'])
    return (current['source_revision_vector'] != snapshot['source_revision_vector']
            or current['as_of'] != snapshot['as_of'] or current['status'] != snapshot['status'])


def position_key(item):
    return f"{item['account_ref']}/{item['instrument_id']}"


def networth_reconciliation(snapshot, declared_references, identity_map=None):
    """Identity gate before any 011 net-worth use of a portfolio handoff.

    Pure check; it never adds a value. ``identity_map`` is the owner's explicit
    ``{'account/instrument': declared_reference | None}``: a reference means the
    declared net-worth book already holds that asset (counted there only); None
    means the owner confirmed it is distinct. Unmapped positions, ambiguous
    mappings, and partial/unavailable snapshots stay blocked. The result never
    carries an addition amount, so the same asset cannot be counted twice.
    """
    identity_map = identity_map or {}
    declared = set(declared_references)
    keys = [position_key(o) for o in snapshot['observations']]
    for key, ref in identity_map.items():
        if key not in keys or (ref is not None and ref not in declared):
            raise HTTPException(422, 'Identity map names an unknown portfolio position or declared reference.')
    targets = [r for r in identity_map.values() if r is not None]
    ambiguous = {r for r in targets if targets.count(r) > 1}
    positions = {}
    for key in keys:
        if key not in identity_map:
            state = 'identity_unreconciled'
        elif identity_map[key] is None:
            state = 'owner_confirmed_distinct'
        elif identity_map[key] in ambiguous:
            state = 'ambiguous_identity'
        else:
            state = 'duplicate_of_declared'
        positions[key] = state
    blocked = []
    if snapshot['status'] != 'complete':
        blocked.append('portfolio_coverage_' + snapshot['status'])
    blocked += sorted({'identity_unreconciled' for s in positions.values() if s in
                       ('identity_unreconciled', 'ambiguous_identity')})
    return {'positions': positions, 'blocked_reasons': blocked,
            'net_worth_addition_paise': None, 'source_revision_vector': snapshot['source_revision_vector'],
            'notice': 'Portfolio value is observed and unverified; it is never added automatically.'}


def scenario(db, owner, payload):
    current = get(db, owner, 'holdings')
    if current.revision != payload.expected_revision:
        raise HTTPException(409, 'Holdings changed; reload before retrying.')
    observed = valuation(db, owner, payload.as_of, revision=current.revision)
    from backend.services.finance_snapshot_service import current_snapshot
    finance = current_snapshot(db, owner)
    cap = None if finance is None else finance.available_contribution_paise
    value = observed['total_value_paise']
    return {'status': 'hypothetical', 'persisted': False, 'holdings_revision': current.revision,
        'observed': observed, 'shock_bps': payload.shock_bps,
        'shock': None if value is None else shock(value, payload.shock_bps),
        'chosen_contribution_paise': payload.contribution_paise,
        'scenario_value_with_contribution_paise': None if value is None else
            check_paise(
                shock(value, payload.shock_bps)['scenario_value_paise'] + payload.contribution_paise),
        'verified_affordable_contribution_paise': 0 if finance and finance.shortfall_paise else None,
        'declared_contribution_cap_paise': cap,
        'affordability': 'unavailable: observations/profile do not verify forward capacity',
        'public_eligible': False, 'named_products_eligible': False}


# Text-only import preview, no file storage or parser/worker bypass. Confirmation uses write().
CSV_COLUMNS = ('account_ref', 'instrument_id', 'units', 'observation_date', 'asset_class', 'issuer_id',
               'price_paise', 'price_date', 'price_source', 'price_version', 'price_expires', 'cost_basis_paise')


@traceable(name='portfolio_csv_preview')
def csv_preview(payload):
    reader = csv.DictReader(io.StringIO(payload.csv_text), strict=True)
    try:
        header = tuple(reader.fieldnames or ())
    except csv.Error as exc:
        raise HTTPException(422, 'Unsupported holdings CSV header.') from exc
    if header != CSV_COLUMNS:
        raise HTTPException(422, 'Unsupported holdings CSV header.')
    rows = []
    try:
        for row in reader:
            if len(rows) >= 500 or None in row or any(v is None for v in row.values()):
                raise ValueError('CSV row limit or width invalid')
            data = {k: v for k, v in row.items() if v != ''}
            for k in ('price_paise', 'price_version', 'cost_basis_paise'):
                if k in data:
                    data[k] = int(data[k])
            rows.append(Observation.model_validate(data))
        book = Holdings(confirmed=True, source='csv', as_of=payload.as_of, observations=rows)
    except (ValueError, ValidationError, csv.Error) as exc:
        raise HTTPException(422, 'CSV requires review: invalid or overlapping observations.') from exc
    preview = book.model_dump(mode='json')
    preview.pop('confirmed')  # A preview cannot grant its own owner confirmation.
    return {'status': 'requires_owner_confirmation', 'persisted': False, 'preview': preview}
