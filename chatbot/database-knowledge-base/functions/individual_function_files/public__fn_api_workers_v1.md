# `public.fn_api_workers_v1`

> **Function ID:** `FUN-064` | **Group:** Admin, delete and worker functions | **Safety:** **READ_ONLY**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_workers_v1(_worker text)')`

## Signature

```sql
public.fn_api_workers_v1(_worker text)
```

Returns: **`{ Items[] }` (all workers, or one when `_worker` is supplied) with state, desired state, metrics, counters and timestamps.**

## Purpose

Definition documented; purpose not separately described.

## Parameters

- Documented arguments: `_worker text`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- `admin_workers`.

## Writes

- none documented

## Return shape and output

`{ Items[] }` (all workers, or one when `_worker` is supplied) with state, desired state, metrics, counters and timestamps.

## Logic and rules

not documented

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `GET /api/admin/workers`. ---

```sql
SELECT * FROM public.fn_api_workers_v1(<arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_workers_v1(_worker text)')`
