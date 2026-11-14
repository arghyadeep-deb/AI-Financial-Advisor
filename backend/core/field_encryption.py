"""Field envelope encryption, using the existing authenticated owner/purpose ring.

Keys are supplied locally by the caller. Rotation keeps old keys for read/recovery;
retire them only after all retained envelopes and backups have been migrated.
"""
from backend.finance.storage import LocalEncryptedStorage


class FieldCipher:
    def __init__(self, keys, active):
        self.ring = LocalEncryptedStorage('.', keys, active)

    def seal(self, owner, field, value):
        self._binding(owner, field)
        if value is None:
            return None
        return self.ring.seal(owner, field, value)

    def unseal(self, owner, field, envelope):
        self._binding(owner, field)
        if envelope is None:
            return None
        return self.ring.unseal(owner, field, envelope)

    def rotate(self, owner, field, envelope):
        return self.seal(owner, field, self.unseal(owner, field, envelope))

    @staticmethod
    def _binding(owner, field):
        if type(owner) is not int or owner <= 0 or not isinstance(field, str) or not field or len(field) > 120:
            raise ValueError('Owner and field binding required')
