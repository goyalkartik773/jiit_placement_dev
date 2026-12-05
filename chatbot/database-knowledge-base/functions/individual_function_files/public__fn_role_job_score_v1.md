# `public.fn_role_job_score_v1`

> **Function ID:** `FUN-071` | **Group:** Pure helpers (IMMUTABLE unless noted) | **Safety:** **PURE**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_role_job_score_v1(_role text, _profile text)')`

## Signature

```sql
public.fn_role_job_score_v1(_role text, _profile text)
```

Returns: **not documented**

## Purpose

token-overlap score between a normalised offer role and a job profile (unnests both into words, counts matches, weights position).

## Parameters

- Documented arguments: `_role text, _profile text`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- none documented

## Writes

- none documented

## Return shape and output

not documented

## Logic and rules

token-overlap score between a normalised offer role and a job profile (unnests both into words, counts matches, weights position). Higher = better match; `0` = unrelated. Used to choose the single job a student's offer is attributed to.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `fn_api_sync_offer_students_v2`.

```sql
SELECT * FROM public.fn_role_job_score_v1(<arg>, <arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_role_job_score_v1(_role text, _profile text)')`
