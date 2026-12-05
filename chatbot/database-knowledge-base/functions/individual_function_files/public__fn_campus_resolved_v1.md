# `public.fn_campus_resolved_v1`

> **Function ID:** `FUN-068` | **Group:** Pure helpers (IMMUTABLE unless noted) | **Safety:** **PURE**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_campus_resolved_v1(_roll text, _cell text)')`

## Signature

```sql
public.fn_campus_resolved_v1(_roll text, _cell text)
```

Returns: **not documented**

## Purpose

when the pipeline recorded a campus/“cell” string (e.g.

## Parameters

- Documented arguments: `_roll text, _cell text`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- none documented

## Writes

- none documented

## Return shape and output

not documented

## Logic and rules

when the pipeline recorded a campus/“cell” string (e.g. a university name in the mail), that evidence wins; otherwise falls back to `fn_campus_from_roll_v1`.

## Dependencies

- Calls/uses `fn_campus_from_roll_v1` (documented in the body/reads).

## Callers / invocation

- Callers: branch/campus statistics and regression scripts.

```sql
SELECT * FROM public.fn_campus_resolved_v1(<arg>, <arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_campus_resolved_v1(_roll text, _cell text)')`
