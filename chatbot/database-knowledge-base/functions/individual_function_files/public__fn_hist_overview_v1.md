# `public.fn_hist_overview_v1`

> **Function ID:** `FUN-027` | **Group:** Historical season APIs (`hist` schema only) | **Safety:** **READ_ONLY**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_hist_overview_v1(_season)')`

## Signature

```sql
public.fn_hist_overview_v1(_season)
```

Returns: **`{ status, season, label, batchYear, source, headline{ placed, avgPackage, highestPackage, totalOffers, uniqueStudentsWithOffers, companiesTotal, companiesWithData, campusLikelyOffers, campusPct }, details, jobs }`.**

## Purpose

the authoritative archive headline; merges the precomputed summary with live counts from the roster so the two cannot drift silently.

## Parameters

- Documented arguments: `_season`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- `hist.stats_summary`, `hist.placed_students`.

## Writes

- none documented

## Return shape and output

`{ status, season, label, batchYear, source, headline{ placed, avgPackage, highestPackage, totalOffers, uniqueStudentsWithOffers, companiesTotal, companiesWithData, campusLikelyOffers, campusPct }, details, jobs }`.

## Logic and rules

the authoritative archive headline; merges the precomputed summary with live counts from the roster so the two cannot drift silently.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `GET /api/placements/hist/overview`.

```sql
SELECT * FROM public.fn_hist_overview_v1(<arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_hist_overview_v1(_season)')`
