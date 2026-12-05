# `public.fn_api_select_notices_v1`

> **Function ID:** `FUN-010` | **Group:** Live read APIs | **Safety:** **READ_ONLY**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_notices_v1(_page integer, _pagesize integer, _search text)')`

## Signature

```sql
public.fn_api_select_notices_v1(_page integer, _pagesize integer, _search text)
```

Returns: **`{ Items[], TotalCount, Page, PageSize, TotalPages }`.**

## Purpose

paginated notice feed, optional free-text search over title/content, newest first.

## Parameters

- Documented arguments: `_page integer, _pagesize integer, _search text`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- `notices`.

## Writes

- none documented

## Return shape and output

`{ Items[], TotalCount, Page, PageSize, TotalPages }`.

## Logic and rules

paginated notice feed, optional free-text search over title/content, newest first.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `GET /api/notices`; chatbot notices intent.

```sql
SELECT * FROM public.fn_api_select_notices_v1(<arg>, <arg>, <arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_notices_v1(_page integer, _pagesize integer, _search text)')`
