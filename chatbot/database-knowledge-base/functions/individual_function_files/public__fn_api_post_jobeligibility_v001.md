# `public.fn_api_post_jobeligibility_v001`

> **Function ID:** `FUN-041` | **Group:** Ingestion write functions | **Safety:** **WRITE**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_post_jobeligibility_v001(_sysjobuuid, _level, _criteria text)')`

## Signature

```sql
public.fn_api_post_jobeligibility_v001(_sysjobuuid, _level, _criteria text)
```

Returns: **not documented**

## Purpose

stores one eligibility mark per (job, level); `_criteria` arrives as text and is cast to numeric.

## Parameters

- Documented arguments: `_sysjobuuid, _level, _criteria text`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- none documented

## Writes

- `jobeligibilities`.

## Return shape and output

not documented

## Logic and rules

stores one eligibility mark per (job, level); `_criteria` arrives as text and is cast to numeric. Updates an existing row for the same job/level rather than duplicating.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `SuperSetSyncService`.

```sql
SELECT * FROM public.fn_api_post_jobeligibility_v001(<arg>, <arg>, <arg>);
```

**Invocation status:** signature-derived — **NOT_EXECUTED**. Replace placeholders with authorized values.

## Safety assessment

- Writes data. Requires admin authorization, explicit intent and a transaction/backup policy.
- Admin-only surface; not part of the anonymous public chatbot scope.

## Relevant questions

- How does a mail get stored?
- What does this ingest?

## Caveats

- Admin-only surface; do not expose to public users.
- Criteria is cast from text to numeric; a non-numeric value can fail/abort the sync.

## Source references

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_post_jobeligibility_v001(_sysjobuuid, _level, _criteria text)')`
