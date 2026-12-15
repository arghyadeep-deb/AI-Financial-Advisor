"""Owner-scoped memory fake. Never use for real data or durable storage."""
from uuid import UUID


class MemoryStorage:
    def __init__(self):
        self.objects = {}

    def identity(self, owner, key):
        if type(owner) is not int or owner <= 0 or str(UUID(key)) != key:
            raise ValueError('Invalid private object identity')
        return owner, key

    def put(self, owner, key, content):
        self.objects[self.identity(owner, key)] = bytes(content)

    def get(self, owner, key):
        try:
            return self.objects[self.identity(owner, key)]
        except KeyError as exc:
            raise FileNotFoundError('Private object unavailable') from exc

    def exists(self, owner, key):
        return self.identity(owner, key) in self.objects

    def delete(self, owner, key):
        self.objects.pop(self.identity(owner, key), None)

    def purge_owner(self, owner):
        self.identity(owner, '00000000-0000-0000-0000-000000000000')
        self.objects = {k: v for k, v in self.objects.items() if k[0] != owner}
