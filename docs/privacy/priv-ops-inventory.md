# Privacy inventory and local lifecycle contract

Recorded 2026-11-14. Synthetic data only. This supplements the historical Stage B
contract; it does not approve real-data processing, notice text or retention.

`backend.core.owned_stores.inventory(db)` supplies the current field-level DB
catalog: every registered table's column name, type, nullable/unknown semantics,
purpose, processor, location, access and retention. The real-store drill compares
it with the migrated database, seeds every owner table for two fictional owners,
executes every real export/purge hook and checks survivor equality. Do not invent
a new store outside this registry. A future store must register hooks and join the
drill before any release advertises it. `private_object_storage` is a virtual
surface identifier in the registry, not a SQL table.

Reflection includes rollback-only legacy columns such as
`financial_state.legacy_projected_value`. These are exported verbatim as historical
data, never promoted to current financial facts. `inventory()` without a session
only describes ORM fields; use the DB-backed form for release evidence.

| Surface | Fields / purpose | Location and processor | Access / lifecycle |
|---|---|---|---|
| Account | User ID, email, name, password scheme/hash, activity and credential timestamps | Business DB; local auth | Owner data exported explicitly; hashes excluded; deletion anonymizes account, disables access and purges sessions |
| Security | Session/reset/MFA/mail/grant fields in catalog | Business DB; local auth, fake mail | Secret/hash and encrypted MFA/mail credentials excluded from exports; purge hooks remove them |
| Finance and planning | Profile fields, revisions, analysis/snapshot JSON, holdings, suitability, tax, budgets, household and manual credit data | Business DB; deterministic application services | Owner only; no unknown-as-zero conversion during export; purge all owned rows |
| Statements and reports | Account/document/import/row/ledger/report fields including checkpoint/revision JSON | Business DB; deterministic workers | Source metadata and paise preserved; purge in FK order |
| Original source bytes | Retained document bytes, base64 in `stores.private_objects.sources` | Encrypted `PRIVATE_STORAGE_ROOT`; local storage | Owner reauthenticated export; expiry/unavailable explicit, corrupt ciphertext fails closed; deletion removes uncommitted and temporary objects too |
| Export delivery | Request metadata and encrypted JSON copies | Business DB and private objects | Owner authenticated download; `Cache-Control: no-store`; TTL; second owner receives 404; copies not recursively exported |
| Chat/prompts | Thread/message content, receipt metadata; prompt built in memory from authorized facts | Business DB and request memory; local service | Legacy null-owner messages scoped by owned thread; no persistent graph/chat side store |
| Graph state | Work IDs/fences and statement checkpoints | Registered queue/import tables; local graph | Business DB is durable checkpoint; no separate graph saver |
| Integrations/consent | Purpose, notice version, grant/revoke history, fake provider operation metadata | Business DB; fake adapters | Optional inference and tracing distinct; latest choice checked at fetch/commit; no real provider approval |
| Notifications and UI progress | Preferences, attempts, versioned onboarding draft JSON | Business DB; local services | Owner scoped; registered hooks; drafts are not consent |
| Suppression/receipt/holds | Deleted numeric account IDs, event states/time, digest-only receipt lookup, bounded hold codes/expiry | Independent journal, outside ALL DB/object restore sets | Restricted privacy operator; replay before serving restored DB; status never claims backup erasure |
| Login abuse buckets | Digested normalized address key, counters/window/lock time | Business DB `login_throttle`; local auth | No raw address; necessary security exception to owner purge, expiry decision pending D03 |
| Metrics/request lookup/analytics | Fixed allowlisted event names, route templates, status/duration, random request IDs | Bounded process buffers; local only | No raw bodies, queries, financial data or owner IDs; lost on process exit; tracing/exporter optional |
| Global operations | Fixed worker heartbeats and daily aggregate reservation counters | Business DB | Nonpersonal; owner export/purge intentionally empty, so deletion cannot reset global caps |
| Logs/exceptions | Intended metadata allowlist; legacy thread helper still prints title/display name | Local runtime log sink; retention/location require operator choice | No remote collector authorized; legacy diagnostic review required before real-data release |
| Public knowledge/cache | Public educational source registry and source-only retrieval indexes | Local knowledge/cache directories | No customer embeddings/index writes supported; future private indexes require separate hooks |
| Backups | Isolated DB copies and encrypted object copies; schema/source versions | Operator-chosen offline path; local restore helper | Independent current journal mandatory; owner and total comparisons before reopening; no scheduled production encrypted backup claim |

Local configuration is in `backend.core.config.Config`: source bytes 30 days,
backup proposal 30 days, exports at most 3600 seconds, cleanup every 3600 seconds.
These are synthetic defaults, **not approved retention periods**. The source
storage cap is 100 MiB, excluding exports, DB, backups and encryption overhead.
Expired sources leave immutable financial metadata until account deletion.
Holds skip expiry/purge but never reopen account access. Normal cleanup excludes
orphan sweeping; stop/drain uploads before explicit quiesced orphan cleanup.

D03 still requires approved periods for each row/JSON field group, source,
derivative, log, abuse bucket, support audit, journal/receipt and backup, including
legal basis, exceptions, location and verified expiry. D12 requires notice and
age/rights applicability review. No model training is authorized by default.
External inference/tracing processors, transfer locations and pricing need an
approved provider-specific contract before keys are configured.

Known legacy diagnostic gap outside this lane's files:
`memory/conversation_memory.py::ConversationMemory.create_thread` prints the
thread title and display name. Its callers/retirement and log sink retention must
be reviewed and sanitized by the owning lane before claiming payload-free logs
for all application paths. The bounded metrics/exporter tests cover their own
allowlists; they do not certify every legacy diagnostic path.
