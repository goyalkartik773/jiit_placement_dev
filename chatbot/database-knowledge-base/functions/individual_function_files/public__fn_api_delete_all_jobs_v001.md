# `public.fn_api_delete_all_jobs_v001`

> **Function ID:** `FUN-051` | **Group:** Admin, delete and worker functions | **Safety:** **DESTRUCTIVE**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_delete_all_jobs_v001()')`

## Signature

```sql
public.fn_api_delete_all_jobs_v001()
```

Returns: **`{ jobsDeleted, documentRowsDeleted, documentPaths[] }`.**

## Purpose

returns the on-disk paths so the API can delete the files after the transaction; `job_placed_students` rows disappear via the cascading FK.

## Parameters

- No arguments.
- No argument type ambiguity.

## Reads

- none documented

## Writes

- deletes `jobdocuments` (collecting `documentpath` first), `jobeligibilities`, `jobeligibilitycourses`, `jobgenders`, `jobhiringflows`, `jobskills`, then `jobs`.

## Return shape and output

`{ jobsDeleted, documentRowsDeleted, documentPaths[] }`.

## Logic and rules

returns the on-disk paths so the API can delete the files after the transaction; `job_placed_students` rows disappear via the cascading FK.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `DELETE /api/admin/jobs` (via `JobCleanupService`).

```sql
-- exact invocation not documented for fn_api_delete_all_jobs_v001
```

**Invocation status:** signature-derived — **NOT_EXECUTED**. Replace placeholders with authorized values.

## Safety assessment

- **Destructive.** Deletes or prunes rows. Requires explicit human approval, backup and a verified target.
- Admin-only surface; not part of the anonymous public chatbot scope.

## Relevant questions

- What is the admin/worker state?
- Is this operation destructive?

## Caveats

- Destructive: requires explicit human approval and a backup; never call from an anonymous chatbot.
- Admin-only surface; do not expose to public users.

## Source references

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_delete_all_jobs_v001()')`
