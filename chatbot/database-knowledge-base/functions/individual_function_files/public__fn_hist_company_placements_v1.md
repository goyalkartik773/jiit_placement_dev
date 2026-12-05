# `public.fn_hist_company_placements_v1`

> **Function ID:** `FUN-031` | **Group:** Historical season APIs (`hist` schema only) | **Safety:** **READ_ONLY**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_hist_company_placements_v1(_season, _page, _pagesize, _search)')`

## Signature

```sql
public.fn_hist_company_placements_v1(_season, _page, _pagesize, _search)
```

Returns: **`{ Items[], Page, TotalPages }`.**

## Purpose

alternate company rollup used by the archive helpers.

## Parameters

- Documented arguments: `_season, _page, _pagesize, _search`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- `hist.companies`, `hist.offers`, `hist.placed_students`.

## Writes

- none documented

## Return shape and output

`{ Items[], Page, TotalPages }`.

## Logic and rules

alternate company rollup used by the archive helpers.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: no direct controller route.

```sql
SELECT * FROM public.fn_hist_company_placements_v1(<arg>, <arg>, <arg>, <arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_hist_company_placements_v1(_season, _page, _pagesize, _search)')`
