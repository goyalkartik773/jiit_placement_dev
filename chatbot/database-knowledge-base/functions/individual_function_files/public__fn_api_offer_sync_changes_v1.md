# `public.fn_api_offer_sync_changes_v1`

> **Function ID:** `FUN-048` | **Group:** Derivation and synchronisation | **Safety:** **READ_ONLY**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_offer_sync_changes_v1(_since timestamptz)')`

## Signature

```sql
public.fn_api_offer_sync_changes_v1(_since timestamptz)
```

Returns: **`{ mappingsInserted, studentsAdded, companiesTouched, changes[] }`.**

## Purpose

reports what the sync changed during a run, so the admin UI can show a delta rather than re-reading the whole table.

## Parameters

- Documented arguments: `_since timestamptz`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- `job_placed_students` (diff against a snapshot taken at run start).

## Writes

- none documented

## Return shape and output

`{ mappingsInserted, studentsAdded, companiesTouched, changes[] }`.

## Logic and rules

reports what the sync changed during a run, so the admin UI can show a delta rather than re-reading the whole table.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `AdminScriptRunner` (post-run summary).

```sql
SELECT * FROM public.fn_api_offer_sync_changes_v1(<arg>);
```

**Invocation status:** signature-derived — **NOT_EXECUTED**. Replace placeholders with authorized values.

## Safety assessment

- Read-only by documented body. Safe for public read scope if the caller is authorized and PII is minimised.

## Relevant questions

- How are placements rebuilt?
- What changed in the sync?

## Caveats

- None beyond the documented safety boundary.

## Source references

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_offer_sync_changes_v1(_since timestamptz)')`
