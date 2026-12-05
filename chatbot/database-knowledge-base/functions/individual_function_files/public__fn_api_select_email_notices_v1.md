# `public.fn_api_select_email_notices_v1`

> **Function ID:** `FUN-011` | **Group:** Live read APIs | **Safety:** **READ_ONLY**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_email_notices_v1(_page integer, _pagesize integer, _search text, _type text)')`

## Signature

```sql
public.fn_api_select_email_notices_v1(_page integer, _pagesize integer, _search text, _type text)
```

Returns: **`{ Items[], TotalCount, Page, PageSize, TotalPages, Facets[] }`.**

## Purpose

the email-notice browser.

## Parameters

- Documented arguments: `_page integer, _pagesize integer, _search text, _type text`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- `emails`, `funnel_counts`, `shortlist_students`.

## Writes

- none documented

## Return shape and output

`{ Items[], TotalCount, Page, PageSize, TotalPages, Facets[] }`.

## Logic and rules

the email-notice browser. Restricts to **canonical** emails (the deduplicated representative), applies the optional classification `type` filter, searches subject/sender/company, and computes a `Facets` array of classification → count (search applied, type filter deliberately not applied, so the facet list does not collapse to one entry).

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `GET /api/notices/email`; chatbot notices intent.

```sql
SELECT * FROM public.fn_api_select_email_notices_v1(<arg>, <arg>, <arg>, <arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_email_notices_v1(_page integer, _pagesize integer, _search text, _type text)')`
