# `public.fn_api_select_script_runs_v1`

> **Function ID:** `FUN-017` | **Group:** Live read APIs | **Safety:** **READ_ONLY**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_script_runs_v1(_page integer, _pagesize integer, _script text)')`

## Signature

```sql
public.fn_api_select_script_runs_v1(_page integer, _pagesize integer, _script text)
```

Returns: **`{ Items[], TotalCount, Page, PageSize, TotalPages }`.**

## Purpose

run history, newest first, optional exact `script` filter.

## Parameters

- Documented arguments: `_page integer, _pagesize integer, _script text`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- `admin_script_runs`.

## Writes

- none documented

## Return shape and output

`{ Items[], TotalCount, Page, PageSize, TotalPages }`.

## Logic and rules

run history, newest first, optional exact `script` filter. Each item carries status, counters, output and duration.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `GET /api/admin/activity`; `GET /api/admin/workers/{worker}/runs`; `AdminScriptStore`; `AdminSyncCoordinator` (status recovery after a restart).

```sql
SELECT * FROM public.fn_api_select_script_runs_v1(<arg>, <arg>, <arg>);
```

**Invocation status:** signature-derived — **NOT_EXECUTED**. Replace placeholders with authorized values.

## Safety assessment

- Read-only by documented body. Safe for public read scope if the caller is authorized and PII is minimised.
- Admin-only surface; not part of the anonymous public chatbot scope.

## Relevant questions

- What does this API return?
- Which tables does this read?

## Caveats

- Admin-only surface; do not expose to public users.

## Source references

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_script_runs_v1(_page integer, _pagesize integer, _script text)')`
