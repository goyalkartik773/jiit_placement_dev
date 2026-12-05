# `public.fn_branch_from_roll_v1`

> **Function ID:** `FUN-065` | **Group:** Pure helpers (IMMUTABLE unless noted) | **Safety:** **PURE**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_branch_from_roll_v1(_roll text)')`

## Signature

```sql
public.fn_branch_from_roll_v1(_roll text)
```

Returns: **not documented**

## Purpose

deterministic roll→branch mapper.

## Parameters

- Documented arguments: `_roll text`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- none documented

## Writes

- none documented

## Return shape and output

not documented

## Logic and rules

deterministic roll→branch mapper. Handles the MTech `24…` prefix, the 10-digit JUIT `99…` form, and a hardcoded table of 20 numeric roll ranges for B.Tech branches. Returns `NULL` for non-numeric or unmapped rolls. Immutable, so it can be indexed/used in queries freely.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `fn_api_select_branch_stats_v1`, `fn_refresh_student_branch_campus_v1`, regression scripts.

```sql
SELECT * FROM public.fn_branch_from_roll_v1(<arg>);
```

**Invocation status:** signature-derived — **NOT_EXECUTED**. Replace placeholders with authorized values.

## Safety assessment

- Pure helper (IMMUTABLE unless noted): no table reads/writes. Safe to evaluate; validate NULL/edge inputs.

## Relevant questions

- How is this value normalised?
- What does this helper return?

## Caveats

- None beyond the documented safety boundary.

## Source references

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_branch_from_roll_v1(_roll text)')`
