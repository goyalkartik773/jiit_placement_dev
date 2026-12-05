# `public.fn_api_hist_jobdetail_v1`

> **Function ID:** `FUN-026` | **Group:** Historical season APIs (`hist` schema only) | **Safety:** **READ_ONLY**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_hist_jobdetail_v1(_jobid, _season)')`

## Signature

```sql
public.fn_api_hist_jobdetail_v1(_jobid, _season)
```

Returns: **`{ status, data{...} }` with the job + eligibility marks + courses; `documents` is always empty (archive has no files).**

## Purpose

lookup by archived `job_id`; deliberately returns no download links.

## Parameters

- Documented arguments: `_jobid, _season`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- `hist.jobs`, `hist.job_eligibility`, `hist.job_eligibility_courses`.

## Writes

- none documented

## Return shape and output

`{ status, data{...} }` with the job + eligibility marks + courses; `documents` is always empty (archive has no files).

## Logic and rules

lookup by archived `job_id`; deliberately returns no download links.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `GET /api/jobs/{id}?season=202526`.

```sql
SELECT * FROM public.fn_api_hist_jobdetail_v1(<arg>, <arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_hist_jobdetail_v1(_jobid, _season)')`
