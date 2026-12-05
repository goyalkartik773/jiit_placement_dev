# `public.fn_api_hist_jobs_v1`

> **Function ID:** `FUN-025` | **Group:** Historical season APIs (`hist` schema only) | **Safety:** **READ_ONLY**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_hist_jobs_v1(_season, _page, _pagesize, _company, _search)')`

## Signature

```sql
public.fn_api_hist_jobs_v1(_season, _page, _pagesize, _company, _search)
```

Returns: **`{ Items[], TotalCount, ... }` with the live job-feed field names.**

## Purpose

archived job feed, same pagination/search contract as live.

## Parameters

- Documented arguments: `_season, _page, _pagesize, _company, _search`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- `hist.jobs`, `hist.job_eligibility`.

## Writes

- none documented

## Return shape and output

`{ Items[], TotalCount, ... }` with the live job-feed field names.

## Logic and rules

archived job feed, same pagination/search contract as live.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `GET /api/jobs?season=202526`.

```sql
SELECT * FROM public.fn_api_hist_jobs_v1(<arg>, <arg>, <arg>, <arg>, <arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_hist_jobs_v1(_season, _page, _pagesize, _company, _search)')`
