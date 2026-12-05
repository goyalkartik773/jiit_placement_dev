# `public.fn_api_count_jobs_v001`

> **Function ID:** `FUN-002` | **Group:** Live read APIs | **Safety:** **READ_ONLY**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_count_jobs_v001()')`

## Signature

```sql
public.fn_api_count_jobs_v001()
```

Returns: **JSON object containing the job count (the admin sync precondition).**

## Purpose

trivial `COUNT(*)`; no parameters, no filters.

## Parameters

- No arguments.
- No argument type ambiguity.

## Reads

- `jobs`.

## Writes

- none documented

## Return shape and output

JSON object containing the job count (the admin sync precondition).

## Logic and rules

trivial `COUNT(*)`; no parameters, no filters.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `AdminSyncCoordinator` (decides whether the first Superset sync is needed).

```sql
-- exact invocation not documented for fn_api_count_jobs_v001
```

**Invocation status:** signature-derived — **NOT_EXECUTED**. Replace placeholders with authorized values.

## Safety assessment

- Read-only by documented body. Safe for public read scope if the caller is authorized and PII is minimised.

## Relevant questions

- What does this API return?
- Which tables does this read?

## Caveats

- None beyond the documented safety boundary.

## Source references

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_count_jobs_v001()')`
