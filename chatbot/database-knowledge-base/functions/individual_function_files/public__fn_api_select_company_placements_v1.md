# `public.fn_api_select_company_placements_v1`

> **Function ID:** `FUN-006` | **Group:** Live read APIs | **Safety:** **READ_ONLY**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_company_placements_v1(_page integer, _pagesize integer, _search text)')`

## Signature

```sql
public.fn_api_select_company_placements_v1(_page integer, _pagesize integer, _search text)
```

Returns: **paginated `Items` with `id`, `company`, `jobcount`, `activejobs`, `placedstudents`, `firstplacedat`, `lastplacedat`, `jobs[]`, `roles[]`, `branches[]`, `campuses[]`, plus `TotalCount`, `Page`, `PageSize`, `TotalPages`.**

## Purpose

builds a per-company rollup.

## Parameters

- Documented arguments: `_page integer, _pagesize integer, _search text`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- `companies`, `jobs`, `job_placed_students`, `offer_students`, `offers`.

## Writes

- none documented

## Return shape and output

paginated `Items` with `id`, `company`, `jobcount`, `activejobs`, `placedstudents`, `firstplacedat`, `lastplacedat`, `jobs[]`, `roles[]`, `branches[]`, `campuses[]`, plus `TotalCount`, `Page`, `PageSize`, `TotalPages`.

## Logic and rules

builds a per-company rollup. Company identity is normalised (`fn_norm_company_v1`), so display-name variants collapse. The placed count comes from `job_placed_students`; roles/branches/campuses are `DISTINCT` aggregates; the first/last placement dates come from the mapping timestamps. Empty companies are still listed when they have jobs.

## Dependencies

- Calls/uses `fn_norm_company_v1` (documented in the body/reads).

## Callers / invocation

- Callers: `GET /api/placements/company-wise` (live season); chatbot company rollups.

```sql
SELECT * FROM public.fn_api_select_company_placements_v1(<arg>, <arg>, <arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_company_placements_v1(_page integer, _pagesize integer, _search text)')`
