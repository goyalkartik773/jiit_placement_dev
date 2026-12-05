# `public.fn_api_post_job_v001`

> **Function ID:** `FUN-038` | **Group:** Ingestion write functions | **Safety:** **WRITE**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_post_job_v001(14 args)')`

## Signature

```sql
public.fn_api_post_job_v001(_sysjobuuid, _supersetjobidentifier, _company, _jobprofile, _placementcategory, _placementcategorycode, _content, _createdat, _deadline, _location, _package numeric, _packageinfo, _jobdescription, _placementtype.)
```

Returns: **`{ id }`.**

## Purpose

the Superset catalogue upsert.

## Parameters

- Documented arguments: `_sysjobuuid, _supersetjobidentifier, _company, _jobprofile, _placementcategory, _placementcategorycode, _content, _createdat, _deadline, _location, _package numeric, _packageinfo, _jobdescription, _placementtype.`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- none documented

## Writes

- `jobs` (upsert on `supersetjobidentifier`).

## Return shape and output

`{ id }`.

## Logic and rules

the Superset catalogue upsert. `id` is the Superset UUID; the natural key is `supersetjobidentifier`. Re-syncing a posting updates its text/deadline/package in place instead of duplicating it. Dates are parsed from text with fallbacks.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `SuperSetSyncService` (jobs sync).

```sql
SELECT * FROM public.fn_api_post_job_v001(<arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>);
```

**Invocation status:** signature-derived — **NOT_EXECUTED**. Replace placeholders with authorized values.

## Safety assessment

- Writes data. Requires admin authorization, explicit intent and a transaction/backup policy.
- Admin-only surface; not part of the anonymous public chatbot scope.

## Relevant questions

- How does a mail get stored?
- What does this ingest?

## Caveats

- Admin-only surface; do not expose to public users.

## Source references

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_post_job_v001(14 args)')`
