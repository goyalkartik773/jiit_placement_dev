# `public.fn_api_post_jobhiringflow_v001`

> **Function ID:** `FUN-044` | **Group:** Ingestion write functions | **Safety:** **WRITE**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_post_jobhiringflow_v001(_sysjobuuid, _sequence, _stagename)')`

## Signature

```sql
public.fn_api_post_jobhiringflow_v001(_sysjobuuid, _sequence, _stagename)
```

Returns: **not documented**

## Purpose

Definition documented; purpose not separately described.

## Parameters

- Documented arguments: `_sysjobuuid, _sequence, _stagename`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- none documented

## Writes

- `jobhiringflows`. Per (job, sequence) upsert; preserves stage order.

## Return shape and output

not documented

## Logic and rules

not documented

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `SuperSetSyncService`.

```sql
SELECT * FROM public.fn_api_post_jobhiringflow_v001(<arg>, <arg>, <arg>);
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

## Source references

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_post_jobhiringflow_v001(_sysjobuuid, _sequence, _stagename)')`
