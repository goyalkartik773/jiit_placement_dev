# `public.fn_api_select_jobs_v1`

> **Function ID:** `FUN-004` | **Group:** Live read APIs | **Safety:** **READ_ONLY**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_jobs_v1(_page integer, _pagesize integer, _company text, _search text)')`

## Signature

```sql
public.fn_api_select_jobs_v1(_page integer, _pagesize integer, _company text, _search text)
```

Returns: **`{ Items: [...], TotalCount, Page, PageSize, TotalPages }`; each item carries the job columns including `id`, `supersetjobidentifier`, `company`, `jobprofile`, `placementcategory`, `placementcategorycode`, `content`, `createdat`, `deadline`, `location`, `package`, `packageinfo`, `jobdescription`, `placementtype`, `status`, `posteddatetime`.**

## Purpose

page/pageSize normalisation, optional company filter and free-text search, total count computed with the same predicate, ordered for a stable feed.

## Parameters

- Documented arguments: `_page integer, _pagesize integer, _company text, _search text`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- `jobs`.

## Writes

- none documented

## Return shape and output

`{ Items: [...], TotalCount, Page, PageSize, TotalPages }`; each item carries the job columns including `id`, `supersetjobidentifier`, `company`, `jobprofile`, `placementcategory`, `placementcategorycode`, `content`, `createdat`, `deadline`, `location`, `package`, `packageinfo`, `jobdescription`, `placementtype`, `status`, `posteddatetime`.

## Logic and rules

page/pageSize normalisation, optional company filter and free-text search, total count computed with the same predicate, ordered for a stable feed.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `GET /api/jobs`; `ChatbotDataAccess` (job snapshot).

```sql
SELECT * FROM public.fn_api_select_jobs_v1(<arg>, <arg>, <arg>, <arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_jobs_v1(_page integer, _pagesize integer, _company text, _search text)')`
