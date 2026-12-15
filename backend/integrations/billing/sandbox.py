"""Deterministic fake provider and signed event reducer; never grants entitlements.

State is deliberately in-memory, exportable for offline recovery tests only.
No production durability or payment-provider compatibility is claimed.
"""
from copy import deepcopy
from hashlib import sha256
import hmac
import json
from pydantic import BaseModel, ConfigDict, Field, StrictInt
from typing import Literal


class Event(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    event_id: str = Field(min_length=1, max_length=80)
    operation_id: str = Field(min_length=1, max_length=80)
    owner_id: StrictInt = Field(gt=0)
    sequence: StrictInt = Field(gt=0)
    state: Literal['active', 'cancelled', 'refunded', 'failed']
    amount_paise: StrictInt = Field(ge=0, le=10**13)


class FakeProvider:
    def __init__(self, signing_key: bytes):
        self.key = signing_key
        self.states = {}
        self.submit_count = 0

    def submit(self, operation, *, timeout=False):
        self.submit_count += 1
        self.states[operation['id']] = 'active'
        if timeout:
            raise TimeoutError('synthetic unknown outcome')
        return 'active'

    def status(self, operation_id):
        return self.states.get(operation_id)

    def signed(self, event):
        raw = json.dumps(event, sort_keys=True, separators=(',', ':')).encode()
        return raw, hmac.new(self.key, raw, sha256).hexdigest()


class Sandbox:
    def __init__(self, provider):
        if type(provider) is not FakeProvider:
            raise TypeError('Only the offline fake provider is supported')
        self.provider = provider
        self.operations = {}
        self.events = {}

    def prepare(self, owner, identity, amount_paise):
        if type(owner) is not int or owner <= 0 or type(amount_paise) is not int or not 0 < amount_paise <= 10**13:
            raise ValueError('Owner and exact positive paise required')
        proposed = {'id': identity, 'owner': owner, 'amount_paise': amount_paise,
                    'state': 'prepared', 'sequence': 0}
        if identity in self.operations:
            old = self.operations[identity]
            if (old['owner'], old['amount_paise']) != (owner, amount_paise):
                raise ValueError('Operation key conflict')
            return deepcopy(old)
        self.operations[identity] = proposed
        return deepcopy(proposed)

    def owned(self, owner, identity):
        row = self.operations.get(identity)
        if row is None or row['owner'] != owner:
            raise PermissionError('Operation not found')
        return row

    def confirm(self, owner, identity):
        row = self.owned(owner, identity)
        if row['state'] != 'prepared':
            raise ValueError('Only prepared operations can be confirmed')
        row['state'] = 'confirmed'

    def submit(self, owner, identity, *, timeout=False):
        row = self.owned(owner, identity)
        if row['state'] != 'confirmed':
            raise ValueError('Submission requires confirmation; reconcile unknown outcomes')
        row['state'] = 'submitted'
        try:
            row['state'] = self.provider.submit(deepcopy(row), timeout=timeout)
        except TimeoutError:
            row['state'] = 'outcome_unknown'
        return deepcopy(row)

    def reconcile(self, owner, identity):
        row = self.owned(owner, identity)
        if row['state'] != 'outcome_unknown':
            raise ValueError('Only unknown outcomes require reconciliation')
        state = self.provider.status(identity)
        if state in {'active', 'cancelled', 'refunded', 'failed'}:
            row['state'] = state
        return deepcopy(row)

    def receive(self, raw, signature):
        expected = hmac.new(self.provider.key, raw, sha256).hexdigest()
        if not hmac.compare_digest(expected, signature):
            raise PermissionError('Invalid signature')
        event = Event.model_validate_json(raw)
        digest = sha256(raw).hexdigest()
        if event.event_id in self.events:
            if self.events[event.event_id] != digest:
                raise ValueError('Event identity conflict')
            return 'replayed'
        row = self.owned(event.owner_id, event.operation_id)
        if event.amount_paise != row['amount_paise']:
            raise ValueError('Amount does not match the intended operation')
        if row['state'] in {'prepared', 'confirmed'}:
            raise ValueError('Operation has not been submitted')
        if event.sequence <= row['sequence']:
            self.events[event.event_id] = digest
            return 'out_of_order'
        allowed = {
            'submitted': {'active', 'failed', 'cancelled', 'refunded'},
            'outcome_unknown': {'active', 'failed', 'cancelled', 'refunded'},
            'active': {'active', 'cancelled', 'refunded'},
            'cancelled': {'cancelled', 'refunded'},
            'refunded': {'refunded'}, 'failed': {'failed'},
        }
        if event.state not in allowed[row['state']]:
            raise ValueError('Invalid state transition')
        row['state'], row['sequence'] = event.state, event.sequence
        self.events[event.event_id] = digest
        return 'applied'

    def checkpoint(self):
        return deepcopy({'operations': self.operations, 'events': self.events})

    @classmethod
    def restore(cls, provider, checkpoint):
        result = cls(provider)
        result.operations = deepcopy(checkpoint['operations'])
        result.events = deepcopy(checkpoint['events'])
        return result
