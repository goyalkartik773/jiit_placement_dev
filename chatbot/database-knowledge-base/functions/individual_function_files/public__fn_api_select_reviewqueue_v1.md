# `public.fn_api_select_reviewqueue_v1`

> **Function ID:** `FUN-016` | **Group:** Live read APIs | **Safety:** **READ_ONLY**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_reviewqueue_v1(_page integer, _pagesize integer)')`

## Signature

```sql
public.fn_api_select_reviewqueue_v1(_page integer, _pagesize integer)
```

Returns: **`{ Items[], TotalCount, ... }` of extractions awaiting human review.**

## Purpose

filters on the extraction's processing/validation state; paginated.

## Parameters

- Documented arguments: `_page integer, _pagesize integer`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- `emailextractions`.

## Writes

- none documented

## Return shape and output

`{ Items[], TotalCount, ... }` of extractions awaiting human review.

## Logic and rules

filters on the extraction's processing/validation state; paginated.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: no controller route in the deployed build.

```sql
SELECT * FROM public.fn_api_select_reviewqueue_v1(<arg>, <arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_reviewqueue_v1(_page integer, _pagesize integer)')`
