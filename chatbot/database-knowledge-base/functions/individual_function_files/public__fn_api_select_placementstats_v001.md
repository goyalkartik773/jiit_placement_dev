# `public.fn_api_select_placementstats_v001`

> **Function ID:** `FUN-019` | **Group:** Live read APIs | **Safety:** **READ_ONLY**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_studentplacements_v001(...)')`

## Signature

```sql
public.fn_api_select_placementstats_v001(UNKNOWN (elided in source))
```

Returns: **legacy list/statistics/summary shapes (`items`, `totalCompanies`, `bySourceGroup`, `topCompanies`, …).**

## Purpose

Legacy pre-rewrite statistics/summary over studentplacements.

## Parameters

- Documented arguments: `UNKNOWN (elided in source)`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- `studentplacements` (legacy camelCase table; **currently 0 rows**).

## Writes

- none documented

## Return shape and output

legacy list/statistics/summary shapes (`items`, `totalCompanies`, `bySourceGroup`, `topCompanies`, …).

## Logic and rules

Legacy pre-rewrite statistics/summary over studentplacements. The table is empty, so aggregates are empty. No production writer exists.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: no controller route in the deployed build (kept for historical compatibility). ---

```sql
-- exact invocation not documented for fn_api_select_placementstats_v001
```

**Invocation status:** signature-derived — **NOT_EXECUTED**. Replace placeholders with authorized values.

## Safety assessment

- Read-only by documented body. Safe for public read scope if the caller is authorized and PII is minimised.

## Relevant questions

- What does this API return?
- Which tables does this read?

## Caveats

- Legacy and empty; not a source of truth.

## Source references

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_studentplacements_v001(...)')`
