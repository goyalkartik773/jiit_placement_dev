# `public.fn_api_hist_branchstats_v1`

> **Function ID:** `FUN-023` | **Group:** Historical season APIs (`hist` schema only) | **Safety:** **READ_ONLY**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_hist_branchstats_v1(_season)')`

## Signature

```sql
public.fn_api_hist_branchstats_v1(_season)
```

Returns: **the **same** branch-stats contract as the live function (`batch`, `branches[]`, `totals`, `distribution`, `finedistribution`, `timeline`).**

## Purpose

reads the precomputed archive statistics rather than recomputing; re-shapes `stats_summary` + `stats_branches` + `stats_timeline` into the live JSON contract.

## Parameters

- Documented arguments: `_season`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- `hist.stats_branches`, `hist.stats_summary`, `hist.stats_timeline`.

## Writes

- none documented

## Return shape and output

the **same** branch-stats contract as the live function (`batch`, `branches[]`, `totals`, `distribution`, `finedistribution`, `timeline`).

## Logic and rules

reads the precomputed archive statistics rather than recomputing; re-shapes `stats_summary` + `stats_branches` + `stats_timeline` into the live JSON contract.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `GET /api/placements/branch-stats?season=202526`.

```sql
SELECT * FROM public.fn_api_hist_branchstats_v1(<arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_hist_branchstats_v1(_season)')`
