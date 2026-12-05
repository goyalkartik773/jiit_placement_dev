# `public.fn_api_worker_logs_since_v1`

> **Function ID:** `FUN-062` | **Group:** Admin, delete and worker functions | **Safety:** **READ_ONLY**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_worker_logs_since_v1(_worker, _after_id, _limit)')`

## Signature

```sql
public.fn_api_worker_logs_since_v1(_worker, _after_id, _limit)
```

Returns: **`{ Items[], Count, Cursor }` - keyset pagination by `id > _after_id`.**

## Purpose

powers the SSE stream's catch-up; never offsets, so log growth cannot cause duplicates/skips.

## Parameters

- Documented arguments: `_worker, _after_id, _limit`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- `admin_worker_logs`.

## Writes

- none documented

## Return shape and output

`{ Items[], Count, Cursor }` - keyset pagination by `id > _after_id`.

## Logic and rules

powers the SSE stream's catch-up; never offsets, so log growth cannot cause duplicates/skips.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `AdminWorkersController` (stream + `/{worker}/logs`).

```sql
SELECT * FROM public.fn_api_worker_logs_since_v1(<arg>, <arg>, <arg>);
```

**Invocation status:** signature-derived — **NOT_EXECUTED**. Replace placeholders with authorized values.

## Safety assessment

- Read-only by documented body. Safe for public read scope if the caller is authorized and PII is minimised.
- Admin-only surface; not part of the anonymous public chatbot scope.

## Relevant questions

- What is the admin/worker state?
- Is this operation destructive?

## Caveats

- Admin-only surface; do not expose to public users.

## Source references

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_worker_logs_since_v1(_worker, _after_id, _limit)')`
