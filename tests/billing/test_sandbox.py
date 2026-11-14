"""Synthetic offline contract tests, without a real payment provider."""
import pytest
from backend.integrations.billing.sandbox import FakeProvider, Sandbox
from backend.services import entitlements


def started(timeout=False):
    provider = FakeProvider(b'fictional-test-signature')
    sandbox = Sandbox(provider)
    sandbox.prepare(1, 'op-1', 12345)
    sandbox.confirm(1, 'op-1')
    sandbox.submit(1, 'op-1', timeout=timeout)
    return provider, sandbox


def event(provider, **changes):
    return provider.signed(dict(event_id='event-1', operation_id='op-1', owner_id=1,
        sequence=2, state='cancelled', amount_paise=12345, **changes))


def test_signature_replay_order_refund_and_restore():
    p, s = started()
    raw, sig = event(p)
    with pytest.raises(PermissionError):
        s.receive(raw + b' ', sig)
    assert s.owned(1, 'op-1')['state'] == 'active'
    assert s.receive(raw, sig) == 'applied'
    restored = Sandbox.restore(p, s.checkpoint())
    assert restored.receive(raw, sig) == 'replayed'
    old = dict(event_id='older', operation_id='op-1', owner_id=1, sequence=1, state='active', amount_paise=12345)
    assert restored.receive(*p.signed(old)) == 'out_of_order'
    refund = {**old, 'event_id': 'refund', 'sequence': 3, 'state': 'refunded'}
    assert restored.receive(*p.signed(refund)) == 'applied'
    assert restored.owned(1, 'op-1')['state'] == 'refunded'
    with pytest.raises(ValueError, match='transition'):
        restored.receive(*p.signed({**old, 'event_id': 'resurrect', 'sequence': 4}))
    assert entitlements.describe()['billing'] == 'disabled'


def test_unknown_submission_reconciles_without_second_submit():
    p, s = started(timeout=True)
    assert s.owned(1, 'op-1')['state'] == 'outcome_unknown'
    with pytest.raises(ValueError):
        s.submit(1, 'op-1')
    restored = Sandbox.restore(p, s.checkpoint())
    assert restored.reconcile(1, 'op-1')['state'] == 'active'
    assert p.submit_count == 1


@pytest.mark.parametrize('changes', [dict(owner_id=2), dict(amount_paise=1), dict(operation_id='foreign'),
    dict(amount_paise=True), dict(sequence=0), dict(amount_paise=1.1)])
def test_signed_event_still_requires_owner_amount_and_schema(changes):
    p, s = started()
    raw = dict(event_id='bad', operation_id='op-1', owner_id=1, sequence=1, state='active', amount_paise=12345)
    with pytest.raises((ValueError, PermissionError)):
        s.receive(*p.signed({**raw, **changes}))
    assert not s.events


def test_key_conflicts_confirmation_and_terminal_events():
    p, s = started()
    with pytest.raises(ValueError):
        s.prepare(2, 'op-1', 12345)
    assert s.prepare(1, 'op-1', 12345)['state'] == 'active'
    raw, sig = event(p)
    s.receive(raw, sig)
    conflict = dict(event_id='event-1', operation_id='op-1', owner_id=1, sequence=3, state='refunded', amount_paise=12345)
    with pytest.raises(ValueError, match='identity conflict'):
        s.receive(*p.signed(conflict))
    s.prepare(1, 'op-2', 1)
    with pytest.raises(ValueError):
        s.submit(1, 'op-2')
    with pytest.raises(PermissionError):
        s.confirm(2, 'op-2')
