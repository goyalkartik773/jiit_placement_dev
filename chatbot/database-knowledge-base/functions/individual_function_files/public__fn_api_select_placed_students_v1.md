# `public.fn_api_select_placed_students_v1`

> **Function ID:** `FUN-009` | **Group:** Live read APIs | **Safety:** **READ_ONLY**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_placed_students_v1(_jobid text)')`

## Signature

```sql
public.fn_api_select_placed_students_v1(_jobid text)
```

Returns: **`{ status, message, job{...}, placedCount, students[] }`; each student: roll, name, company, package, placed date, job profile, offer email id, role, CTC fields, branch/program.**

## Purpose

resolves the job then returns its roster from the mapping table; falls back to the offer row for fields the mapping does not carry; an unknown job returns `status` + empty list rather than an error.

## Parameters

- Documented arguments: `_jobid text`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- `jobs`, `job_placed_students`, `offer_students`, `offers`, `companies`.

## Writes

- none documented

## Return shape and output

`{ status, message, job{...}, placedCount, students[] }`; each student: roll, name, company, package, placed date, job profile, offer email id, role, CTC fields, branch/program.

## Logic and rules

resolves the job then returns its roster from the mapping table; falls back to the offer row for fields the mapping does not carry; an unknown job returns `status` + empty list rather than an error.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `GET /api/placements/jobs/{jobId}/placed-students`; `GET /api/admin/jobs/{jobId}/placed-students`; chatbot per-job selection counts.

```sql
SELECT * FROM public.fn_api_select_placed_students_v1(<arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_placed_students_v1(_jobid text)')`
