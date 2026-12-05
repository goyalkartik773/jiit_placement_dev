# `public.fn_campus_from_roll_v1`

> **Function ID:** `FUN-067` | **Group:** Pure helpers (IMMUTABLE unless noted) | **Safety:** **PURE**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_campus_from_roll_v1(_roll text)')`

## Signature

```sql
public.fn_campus_from_roll_v1(_roll text)
```

Returns: **not documented**

## Purpose

maps roll prefixes to JIIT campuses (Sector 62 vs Sector 128); 10-digit `99…` rolls resolve to Sector 128; non-numeric rolls return `NULL`.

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

maps roll prefixes to JIIT campuses (Sector 62 vs Sector 128); 10-digit `99…` rolls resolve to Sector 128; non-numeric rolls return `NULL`.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `fn_campus_resolved_v1`, stats.

```sql
SELECT * FROM public.fn_campus_from_roll_v1(<arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_campus_from_roll_v1(_roll text)')`
