# `public.fn_norm_company_v1`

> **Function ID:** `FUN-069` | **Group:** Pure helpers (IMMUTABLE unless noted) | **Safety:** **PURE**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_norm_company_v1(_name text)')`

## Signature

```sql
public.fn_norm_company_v1(_name text)
```

Returns: **not documented**

## Purpose

canonical company key: lowercases, strips punctuation/legal suffixes (`pvt`, `ltd`, `inc`, `technologies`, …), collapses whitespace, then sorts the surviving tokens alphabetically so word order can never split a company (`Oracle Financial Software Services Ltd` == `Oracle Financial Services Software Limited (OFSS)`).

## Parameters

- Documented arguments: `_name text`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- none documented

## Writes

- none documented

## Return shape and output

not documented

## Logic and rules

canonical company key: lowercases, strips punctuation/legal suffixes (`pvt`, `ltd`, `inc`, `technologies`, …), collapses whitespace, then sorts the surviving tokens alphabetically (word order does not matter). This is the join key used across `jobs`, `offers`, `offer_students`, `hist.companies.company_key`.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `fn_api_select_company_placements_v1`, `fn_api_sync_offer_students_*`, `fn_hist_*`, chatbot, regression scripts.

```sql
SELECT * FROM public.fn_norm_company_v1(<arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_norm_company_v1(_name text)')`
