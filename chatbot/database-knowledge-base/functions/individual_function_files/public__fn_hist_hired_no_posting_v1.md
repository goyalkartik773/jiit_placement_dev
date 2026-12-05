# `public.fn_hist_hired_no_posting_v1`

> **Function ID:** `FUN-028` | **Group:** Historical season APIs (`hist` schema only) | **Safety:** **READ_ONLY**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_hist_hired_no_posting_v1(_season)')`

## Signature

```sql
public.fn_hist_hired_no_posting_v1(_season)
```

Returns: **companies that hired students but have no recorded posting, with `studentsplaced`, `avgpackage`, `roles`, `rolecount`.**

## Purpose

anti-join between the roster and the company posting list.

## Parameters

- Documented arguments: `_season`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- `hist.companies`, `hist.placed_students`.

## Writes

- none documented

## Return shape and output

companies that hired students but have no recorded posting, with `studentsplaced`, `avgpackage`, `roles`, `rolecount`.

## Logic and rules

anti-join between the roster and the company posting list.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `GET /api/placements/hist/hired-no-posting`.

```sql
SELECT * FROM public.fn_hist_hired_no_posting_v1(<arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_hist_hired_no_posting_v1(_season)')`
