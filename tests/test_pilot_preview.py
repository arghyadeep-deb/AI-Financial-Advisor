"""Owner testing switch (PILOT_PREVIEW_FEATURES): on only while sign-up is invite-only with an invite list."""
import pytest
from sqlalchemy.orm import Session

from backend.core.config import config
from backend.core.feature_flags import allocation_public_eligible
from backend.services import household_service
from backend.services.output_guard import named_products_enabled
from tests.test_stage_c_statements import setup, synthetic_config  # noqa: F401


@pytest.fixture
def production(monkeypatch):
    monkeypatch.setattr(type(config), 'is_production_like', property(lambda self: True))
    monkeypatch.setattr(config, 'SYNTHETIC_HOUSEHOLDS_ENABLED', False)


def _pilot(monkeypatch, *, preview=True, invite_only=True, emails=frozenset({'owner@example.com'})):
    monkeypatch.setattr(config, 'PILOT_PREVIEW_FEATURES', preview)
    monkeypatch.setattr(config, 'SIGNUP_INVITE_ONLY', invite_only)
    monkeypatch.setattr(config, 'SIGNUP_ALLOWED_EMAILS', emails)


def test_off_by_default(production):
    assert config.PILOT_PREVIEW_FEATURES is False
    assert not config.pilot_preview_active
    assert not config.households_active
    assert not named_products_enabled()


def test_on_for_invite_only_pilot(production, monkeypatch):
    _pilot(monkeypatch)
    assert config.pilot_preview_active
    assert config.households_active
    assert named_products_enabled()
    # The public release gate itself stays closed.
    assert allocation_public_eligible() is False


@pytest.mark.parametrize('invite_only,emails', [(False, frozenset({'owner@example.com'})), (True, frozenset())])
def test_open_sign_up_switches_preview_off(production, monkeypatch, invite_only, emails):
    _pilot(monkeypatch, invite_only=invite_only, emails=emails)
    assert not config.pilot_preview_active
    assert not config.households_active
    assert not named_products_enabled()


def test_household_capability_follows_preview(monkeypatch, db_engine, synthetic_config):  # noqa: F811
    with Session(db_engine) as db:
        user, _ = setup(db)
        monkeypatch.setattr(config, 'SYNTHETIC_HOUSEHOLDS_ENABLED', False)
        monkeypatch.setattr(type(config), 'is_production_like', property(lambda self: True))
        assert household_service.capability(db, user.id)['state'] == 'disabled'
        _pilot(monkeypatch)
        assert household_service.capability(db, user.id)['state'] == 'empty'
        assert household_service.capability(db, user.id, 'protection')['state'] == 'empty'


@pytest.mark.parametrize('invite_only,emails', [(False, frozenset()), (False, frozenset({'owner@example.com'})), (True, frozenset({'owner@example.com'}))])
def test_goal_tracking_pdf_statements_and_amfi_ignore_sign_up_mode(production, monkeypatch, invite_only, emails):
    """These three are not part of the owner-only preview: open sign-up must not switch them off."""
    _pilot(monkeypatch, invite_only=invite_only, emails=emails)
    monkeypatch.setattr(config, 'AMFI_NAV_ENABLED', True)
    assert config.goal_tracking_active and config.pdf_statements_active and config.amfi_nav_active


def test_open_sign_up_keeps_the_six_owner_preview_features_off_but_the_three_on(production, monkeypatch):
    _pilot(monkeypatch, invite_only=False, emails=frozenset())
    assert not config.pilot_preview_active and not config.households_active and not named_products_enabled()
    assert config.goal_tracking_active and config.pdf_statements_active


def test_the_three_follow_the_preview_switch_and_their_own_overrides(production, monkeypatch):
    _pilot(monkeypatch, preview=False, invite_only=False, emails=frozenset())
    monkeypatch.setattr(config, 'AMFI_NAV_ENABLED', True)
    monkeypatch.setattr(config, 'GOAL_TRACKING_ENABLED', None)
    monkeypatch.setattr(config, 'STATEMENT_PDF_ENABLED', None)
    assert not (config.goal_tracking_active or config.pdf_statements_active or config.amfi_nav_active)
    monkeypatch.setattr(config, 'GOAL_TRACKING_ENABLED', True)
    monkeypatch.setattr(config, 'STATEMENT_PDF_ENABLED', True)
    assert config.goal_tracking_active and config.pdf_statements_active
    _pilot(monkeypatch, preview=True, invite_only=False, emails=frozenset())
    monkeypatch.setattr(config, 'GOAL_TRACKING_ENABLED', False)
    assert not config.goal_tracking_active and config.pdf_statements_active


def test_current_values_follow_preview_switch_but_holding_edits_follow_it_too(production, monkeypatch):
    """Open sign-up: fund values come back; adding/removing a holding follows the same switch."""
    from fastapi import HTTPException
    from backend.services import current_values_service as cv
    _pilot(monkeypatch, invite_only=False, emails=frozenset())
    monkeypatch.setattr(config, 'AMFI_NAV_ENABLED', True)
    assert config.current_values_active and config.amfi_nav_active and not config.pilot_preview_active
    cv.enabled()                                    # values and fund matching are on
    cap = cv.capability()
    assert cap['state'] == 'enabled' and cap['holdings_edit'] is True
    cv.edit_enabled()                               # add / remove a holding too
    _pilot(monkeypatch)                             # invite-only with an invite list: everything on
    assert cv.capability()['holdings_edit'] is True
    cv.edit_enabled()
    _pilot(monkeypatch, preview=False, invite_only=False, emails=frozenset())
    assert cv.capability()['state'] == 'disabled'
    with pytest.raises(HTTPException) as exc:
        cv.edit_enabled()
    assert exc.value.status_code == 404
