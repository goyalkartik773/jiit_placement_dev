# `public.fn_api_hist_roster_v1`

> **Function ID:** `FUN-024` | **Group:** Historical season APIs (`hist` schema only) | **Safety:** **READ_ONLY**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_hist_roster_v1(_company, _season)')`

## Signature

```sql
public.fn_api_hist_roster_v1(_company, _season)
```

Returns: **`{ status, job, placedCount, students[] }` with roll, name, branch, program, email, package, `placedat`, `offeremailid`.**

## Purpose

company roster for the archive; company matched on the normalised key.

## Parameters

- Documented arguments: `_company, _season`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- `hist.placed_students`.

## Writes

- none documented

## Return shape and output

`{ status, job, placedCount, students[] }` with roll, name, branch, program, email, package, `placedat`, `offeremailid`.

## Logic and rules

company roster for the archive; company matched on the normalised key.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `GET /api/placements/companies/{company}/placed-students?season=202526`.

```sql
SELECT * FROM public.fn_api_hist_roster_v1(<arg>, <arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_hist_roster_v1(_company, _season)')`
