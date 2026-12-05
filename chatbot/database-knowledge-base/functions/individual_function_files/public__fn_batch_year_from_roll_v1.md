# `public.fn_batch_year_from_roll_v1`

> **Function ID:** `FUN-066` | **Group:** Pure helpers (IMMUTABLE unless noted) | **Safety:** **PURE**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_batch_year_from_roll_v1(_roll text)')`

## Signature

```sql
public.fn_batch_year_from_roll_v1(_roll text)
```

Returns: **not documented**

## Purpose

strips non-digits; rejects alphabetic rolls; MTech `24…` wins over the JUIT 9-digit rule; `99…` prefix is stripped only when a real roll remains; year = `2000 + first two digits`, accepted only in **2015-2035**; otherwise `NULL`.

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

strips non-digits; rejects alphabetic rolls; MTech `24…` wins over the JUIT 9-digit rule; `99…` prefix is stripped only when a real roll remains; year = `2000 + first two digits`, accepted only in **2015-2035**; otherwise `NULL`.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `fn_refresh_student_branch_campus_v1`, stats.

```sql
SELECT * FROM public.fn_batch_year_from_roll_v1(<arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_batch_year_from_roll_v1(_roll text)')`
