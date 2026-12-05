# `public.fn_api_select_jobdetail_v1`

> **Function ID:** `FUN-005` | **Group:** Live read APIs | **Safety:** **READ_ONLY**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_jobdetail_v1(_jobid text)')`

## Signature

```sql
public.fn_api_select_jobdetail_v1(_jobid text)
```

Returns: **a single JSON object (or a not-found envelope) with the job plus `courses`, `genders`, `hiringflow`/`stages`, eligibility marks and document metadata.**

## Purpose

resolves the job by `id`, then aggregates the child catalogue with `json_agg`/`DISTINCT`; returns an empty/negative result rather than throwing for an unknown id.

## Parameters

- Documented arguments: `_jobid text`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- `jobs`, `jobeligibilitycourses`, `jobgenders`, `jobhiringflows` (eligibility is folded into the detail).

## Writes

- none documented

## Return shape and output

a single JSON object (or a not-found envelope) with the job plus `courses`, `genders`, `hiringflow`/`stages`, eligibility marks and document metadata.

## Logic and rules

resolves the job by `id`, then aggregates the child catalogue with `json_agg`/`DISTINCT`; returns an empty/negative result rather than throwing for an unknown id.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `GET /api/jobs/{id}`, `GET /api/jobs/{jobId}/documents/{documentId}` (existence check); chatbot job-facts intent.

```sql
SELECT * FROM public.fn_api_select_jobdetail_v1(<arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_jobdetail_v1(_jobid text)')`
