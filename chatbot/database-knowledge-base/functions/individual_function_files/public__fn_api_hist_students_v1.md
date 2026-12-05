# `public.fn_api_hist_students_v1`

> **Function ID:** `FUN-022` | **Group:** Historical season APIs (`hist` schema only) | **Safety:** **READ_ONLY**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_hist_students_v1(_season, _page, _pagesize, _search)')`

## Signature

```sql
public.fn_api_hist_students_v1(_season, _page, _pagesize, _search)
```

Returns: **`{ Items[], TotalCount, Page, PageSize }`; per student: `rollno`, `studentname`, `email`, `branch`, `program`, `college`, `offercount`, `bestpackage`, `offers[]`.**

## Purpose

archived student directory; builds offers per student from the roster rows, deduped and aggregated.

## Parameters

- Documented arguments: `_season, _page, _pagesize, _search`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- `hist.placed_students` (+ derived CTEs).

## Writes

- none documented

## Return shape and output

`{ Items[], TotalCount, Page, PageSize }`; per student: `rollno`, `studentname`, `email`, `branch`, `program`, `college`, `offercount`, `bestpackage`, `offers[]`.

## Logic and rules

archived student directory; builds offers per student from the roster rows, deduped and aggregated.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `GET /api/placements/students?season=202526`.

```sql
SELECT * FROM public.fn_api_hist_students_v1(<arg>, <arg>, <arg>, <arg>);
```

**Invocation status:** signature-derived — **NOT_EXECUTED**. Replace placeholders with authorized values.

## Safety assessment

- Read-only by documented body. Safe for public read scope if the caller is authorized and PII is minimised.

## Relevant questions

- What happened in 2025-26?
- Show the archive view.

## Caveats

- Archive only: qualify hist tables and require season 202526.

## Source references

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_hist_students_v1(_season, _page, _pagesize, _search)')`
