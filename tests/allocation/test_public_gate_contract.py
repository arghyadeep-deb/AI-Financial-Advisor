"""A sandbox/entitlement/environment setting cannot supply public eligibility."""
import pytest
from backend.core.feature_flags import allocation_public_eligible
from backend.main import app
from backend.services.output_guard import named_products_enabled


@pytest.mark.parametrize('environment', ['test', 'development', 'production', 'staging'])
def test_public_gate_is_independent_of_every_environment_switch(monkeypatch, environment):
    monkeypatch.setenv('APP_ENV', environment)
    for name in ('NAMED_PRODUCT_RECOMMENDATIONS', 'ALLOCATION_SANDBOX_ENABLED', 'PUBLIC_ADVICE_ENABLED'):
        monkeypatch.setenv(name, 'true')
    assert allocation_public_eligible() is False
    assert named_products_enabled() is False
    # There is no registered HTTP execution surface for these financial actions.
    paths = {route.path for route in app.routes if hasattr(route, 'path')}
    assert not paths & {'/orders', '/trades', '/execute', '/allocation-plans/{identity}/execute'}
