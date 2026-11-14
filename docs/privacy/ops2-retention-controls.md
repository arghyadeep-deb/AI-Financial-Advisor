# Versioned inventory and local encryption

2026-11-15. `data-inventory.json` is the machine-readable review artifact for
every ORM table and non-DB store. Each entry has an accountable component owner,
purpose, local processor/location, retention trigger/duration and purge hook.
Component owners are not appointed human privacy/security officers.
Source objects and privacy export copies have separate catalog entries (30-day
and 300-second local defaults respectively), even though they share the same
encrypted store. Request lookup buffers and transient prompt context are also
explicit; their locations and access boundaries are recorded rather than
silently grouped with persistent financial tables. Disabled external processors
have unknown provider/location, not an invented local processing guarantee.

`backend.core.data_inventory.load()` validates completeness and uniqueness;
`retention(surface)` rejects missing entries rather than inventing a policy.
The integration test deliberately adds a hypothetical model and verifies that
coverage fails. A new model requires both an explicit inventory entry and the
existing real export/purge registration and drill. Model coverage never
automatically creates an entry. DB reflection in `owned_stores.inventory(db)`
continues to inventory legacy columns not represented by ORM fields.

All periods are labelled `proposed_local_default`. Account deletion invokes
the existing registered hooks; source expiry still uses Config's 30-day
default, export delivery has its existing TTL and legal holds still win over
expiry. The JSON is a review/configuration catalog, not a second scheduler.
Changing a catalog period alone does not change an existing runtime scheduler:
change the corresponding Config setting and test its real hook as well.
Backups and suppression retention require operator review; no invented
automatic journal purge is introduced. Logs, caches and disabled external
processors are explicit. There is no approved real-data retention policy.

`FieldCipher` reuses the existing Fernet owner/purpose-bound envelope scheme,
accepts only locally supplied key rings and supports read-old/write-new
rotation. `None` remains unknown, not an encrypted numeric zero. Missing keys,
tampering and owner/field rebinding fail closed. Rotation returns a new
envelope for the caller's transaction; it does not silently rewrite database
history. Existing encrypted MFA/mail fields retain their existing helpers.
Do not retire old keys while retained data/backups still depend on them.

Access/audit controls reuse existing support grants, MFA and owner checks.
Tests require successful, refused, expired and revoked privileged reads to
have metadata-only audit events visible to the owner. No new privilege or
operator HTTP route was introduced. Real managed-key custody, IAM/TLS,
backup encryption and human review remain external release requirements.
