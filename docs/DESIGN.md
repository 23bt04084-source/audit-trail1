# Design Note: Audit Trail Library

## Goal
A reusable library for a property rental and resale agency that records
field-level changes on any record (listing, tenant, owner, deal) and can
detect if the history was tampered with.

## Data Model

**FieldChange**: one changed field
- `path`: dotted field path, e.g. `address.city`
- `type`: `added`, `removed` or `changed`
- `old`, `new`: the values before and after

**AuditEntry**: one log entry
- `index`: position in the chain (0, 1, 2, ...)
- `record_id`: which record changed (e.g. `prop-101`)
- `actor`: who made the change
- `timestamp`: ISO 8601 UTC time
- `changes`: list of FieldChange
- `prev_hash`: hash of the previous entry (64 zeros for the first one)
- `hash`: SHA-256 of all the fields above

**AuditLog**: append-only list of AuditEntry with `append`, `history`,
`verify`, `to_json`, `from_json`.

## Key Algorithms

### 1. Field-level diff
1. Flatten both records into dotted paths (`{"address": {"city": "A"}}`
   becomes `address.city`).
2. Compare the two flat maps:
   - path only in new: ADDED
   - path only in old: REMOVED
   - path in both with a different value or type: CHANGED
3. Results are sorted by path so output is deterministic.

### 2. Hash chain
- `hash = SHA-256(canonical JSON of [index, record_id, actor, timestamp, changes, prev_hash])`
- Canonical JSON means sorted keys and no extra spaces, so the same data
  always gives the same hash.
- Each entry contains the previous entry's hash, so changing any old entry
  changes its hash and breaks every link after it.

### 3. Verification
Walk the chain from the start. For every entry check:
1. `index` matches its position, otherwise `INDEX_GAP`
2. `prev_hash` equals the previous entry's hash, otherwise `BROKEN_LINK`
3. Recomputed hash equals the stored hash, otherwise `HASH_MISMATCH`

Problems are reported as **codes + index**, never as text.

## Edge Cases
- `None` vs missing key: treated as different (REMOVED, not unchanged).
- `1` vs `True` vs `"1"`: treated as changes (type is compared too).
- Lists are compared as whole values.
- No changes: no entry is written.
- Non-serialisable values (e.g. `object()`): raise `SerializationError`.
- Missing `record_id` or `actor`: raise `InvalidEntryError`.
- Non-dict input: raises `InvalidRecordError`.
- Empty nested dict is treated as a normal value.
- **Tail truncation**: deleting the last entries leaves a valid chain.
  Mitigation: store `head_hash` in an external place (another database,
  email, etc.) and compare later.
- **Full rewrite**: someone who changes an entry and recomputes all later
  hashes cannot be caught from inside the chain. Same mitigation: an external
  anchor.

## Localisation (English / Hindi / Gujarati)
- The library code contains **no user-facing text**. Errors and verification
  results carry codes and parameters only.
- `Translator` turns codes into sentences using `locales/en.json`,
  `hi.json`, `gu.json`.
- Missing key in a non-English locale: falls back to English.
- Unknown locale: raises `UnsupportedLocaleError`.
- A test checks all three JSON files have the same keys.
- Adding a language: add `xx.json` and register it in `SUPPORTED_LOCALES`.

## Testing Strategy
- Diff: no change, add/remove/change, nested paths, type changes, bad input.
- Chain: valid chain, modified entry, deleted entry, reordered entries,
  JSON round trip, error handling.
- i18n: key parity across locales, rendering in all locales, fallback,
  unsupported locale.