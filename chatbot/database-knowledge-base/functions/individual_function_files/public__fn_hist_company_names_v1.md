# `public.fn_hist_company_names_v1`

> **Function ID:** `FUN-029` | **Group:** Historical season APIs (`hist` schema only) | **Safety:** **READ_ONLY**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_hist_company_names_v1(_season)')`

## Signature

```sql
public.fn_hist_company_names_v1(_season)
```

Returns: **a list of company names for the archive filter UI.**

## Purpose

Definition documented; purpose not separately described.

## Parameters

- Documented arguments: `_season`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- `hist.companies`.

## Writes

- none documented

## Return shape and output

a list of company names for the archive filter UI.

## Logic and rules

not documented

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `GET /api/placements/hist/company-names`.

```sql
SELECT * FROM public.fn_hist_company_names_v1(<arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_hist_company_names_v1(_season)')`
