# `public.fn_norm_role_v1`

> **Function ID:** `FUN-070` | **Group:** Pure helpers (IMMUTABLE unless noted) | **Safety:** **PURE**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_norm_role_v1(_role text)')`

## Signature

```sql
public.fn_norm_role_v1(_role text)
```

Returns: **not documented**

## Purpose

canonical role key (lowercase, punctuation/whitespace normalisation, seniority/level noise removal) used to compare extracted roles with posting profiles.

## Parameters

- Documented arguments: `_role text`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- none documented

## Writes

- none documented

## Return shape and output

not documented

## Logic and rules

canonical role key (lowercase, punctuation/whitespace normalisation, seniority/level noise removal) used to compare extracted roles with posting profiles.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `fn_role_job_score_v1`, `fn_api_sync_offer_students_v2`, pipeline SQL.

```sql
SELECT * FROM public.fn_norm_role_v1(<arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_norm_role_v1(_role text)')`
