# `public.fn_api_select_branch_stats_v1`

> **Function ID:** `FUN-008` | **Group:** Live read APIs | **Safety:** **READ_ONLY**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_branch_stats_v1()')`

## Signature

```sql
public.fn_api_select_branch_stats_v1()
```

Returns: **`{ batch, graduatingbatch, generatedat, currency, branches[], totals{...}, distribution[], finedistribution[], timeline[], finedistribution totals }`.**

## Purpose

the analytics engine.

## Parameters

- No arguments.
- No argument type ambiguity.

## Reads

- `job_placed_students`, `offer_students`, `offers`, `emails`, `student_branch_campus`.

## Writes

- none documented

## Return shape and output

`{ batch, graduatingbatch, generatedat, currency, branches[], totals{...}, distribution[], finedistribution[], timeline[], finedistribution totals }`.

## Logic and rules

the analytics engine. It builds `student_rows` (one row per student, with branch resolved from `student_branch_campus` and falling back to `fn_branch_from_roll_v1`), attaches a **single** CTC per student (best offer), and then computes per-branch and total `studentswithpackage`, `averagepackage`, `medianpackage` (`percentile_cont(0.5)`), `highestpackage`, placement percentage against a cohort denominator, four/finer package bands (spine-cross-joined so empty bands return 0), and a cumulative daily/monthly timeline. Comments in the body state the key invariant: averages/medians run over one value per head, never over offer rows.

## Dependencies

- Calls/uses `fn_branch_from_roll_v1` (documented in the body/reads).

## Callers / invocation

- Callers: `GET /api/placements/branch-stats`; chatbot stats intent; `Analytics` page.

```sql
-- exact invocation not documented for fn_api_select_branch_stats_v1
```

**Invocation status:** signature-derived — **NOT_EXECUTED**. Replace placeholders with authorized values.

## Safety assessment

- Read-only by documented body. Safe for public read scope if the caller is authorized and PII is minimised.

## Relevant questions

- What does this API return?
- Which tables does this read?

## Caveats

- None beyond the documented safety boundary.

## Source references

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_branch_stats_v1()')`
