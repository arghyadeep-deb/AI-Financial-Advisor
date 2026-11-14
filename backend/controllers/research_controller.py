"""Read-only, stateless hypothetical arithmetic. Public research stays gated."""
from decimal import Decimal

from fastapi import APIRouter, Depends, Response

from backend.core.dependencies import get_current_user
from backend.models.models import User
from backend.schemas.research import ResearchScenario
from engines.research import ratio, discounted_cashflows, bond_scenario

router = APIRouter(prefix='/research', tags=['Hypothetical research calculations'])


def exact_json(value):
    if isinstance(value, Decimal):
        return format(value, 'f')
    if isinstance(value, dict):
        return {key: exact_json(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [exact_json(item) for item in value]
    return value


@router.post('/scenarios')
def scenario(payload: ResearchScenario, response: Response, user: User = Depends(get_current_user)):
    response.headers['Cache-Control'] = 'no-store'
    if payload.kind == 'ratio':
        value = ratio(payload.numerator_paise, payload.denominator_paise)
        result = {'status': 'complete' if value is not None else 'unavailable', 'ratio': value,
                  'definition': 'numerator_paise / denominator_paise'}
    elif payload.kind == 'dcf':
        result = discounted_cashflows(payload.cashflows_paise, Decimal(payload.discount))
    else:
        result = bond_scenario(payload.face_paise, payload.coupon_paise, payload.years, Decimal(payload.yield_rate))
    return exact_json(dict(result, inputs=payload.model_dump(mode='json'),
        kind='assumption_scenario', source='user_assumptions', as_of=payload.as_of,
        rule_version='research.v2', personalized_advice_enabled=False,
        research_publication_enabled=False, reason=None if result['status'] == 'complete' else 'undefined_or_missing_inputs'))


@router.get('/reports')
def reports(response: Response, user: User = Depends(get_current_user)):
    response.headers['Cache-Control'] = 'no-store'
    return {'status': 'gated', 'research_publication_enabled': False,
            'personalized_advice_enabled': False,
            'reason': 'Licensed sources and human research release review required'}
