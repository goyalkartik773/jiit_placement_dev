# `public.fn_hist_placed_students_v1`

> **Function ID:** `FUN-032` | **Group:** Historical season APIs (`hist` schema only) | **Safety:** **READ_ONLY**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_hist_placed_students_v1(_season, _company)')`

## Signature

```sql
public.fn_hist_placed_students_v1(_season, _company)
```

Returns: **`{ status, placedCount, offerRows, students[] }`.**

## Purpose

roster reader used by the archive company endpoints.

## Parameters

- Documented arguments: `_season, _company`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- `hist.placed_students`.

## Writes

- none documented

## Return shape and output

`{ status, placedCount, offerRows, students[] }`.

## Logic and rules

roster reader used by the archive company endpoints.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: no direct controller route. ---

```sql
SELECT * FROM public.fn_hist_placed_students_v1(<arg>, <arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_hist_placed_students_v1(_season, _company)')`
