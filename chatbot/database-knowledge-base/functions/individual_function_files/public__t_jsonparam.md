# `public.t_jsonparam`

> **Function ID:** `FUN-072` | **Group:** Pure helpers (IMMUTABLE unless noted) | **Safety:** **PURE**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 't_jsonparam(x json)')`

## Signature

```sql
public.t_jsonparam(x json)
```

Returns: **not documented**

## Purpose

returns the JSON argument as text - a shim that lets ADO.NET pass a JSON payload through a table function boundary without a cast ambiguity.

## Parameters

- Documented arguments: `x json`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- none documented

## Writes

- none documented

## Return shape and output

not documented

## Logic and rules

returns the JSON argument as text - a shim that lets ADO.NET pass a JSON payload through a table function boundary without a cast ambiguity.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: used by functions that accept JSON parameters (e.g. the legacy extraction/stats paths). ---

```sql
SELECT * FROM public.t_jsonparam(<arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 't_jsonparam(x json)')`
