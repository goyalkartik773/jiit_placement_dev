# `public.fn_api_delete_all_placed_students_v001`

> **Function ID:** `FUN-052` | **Group:** Admin, delete and worker functions | **Safety:** **DESTRUCTIVE**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_delete_all_placed_students_v001()')`

## Signature

```sql
public.fn_api_delete_all_placed_students_v001()
```

Returns: **`{ status, message, mappingsBefore, mappingsDeleted, studentsCleared, companiesCleared, durationMs }`.**

## Purpose

clears the dashboard mapping only; source offers/extractions remain.

## Parameters

- No arguments.
- No argument type ambiguity.

## Reads

- none documented

## Writes

- deletes all `job_placed_students`.

## Return shape and output

`{ status, message, mappingsBefore, mappingsDeleted, studentsCleared, companiesCleared, durationMs }`.

## Logic and rules

clears the dashboard mapping only; source offers/extractions remain. The next v2 sync repopulates it.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `DELETE /api/admin/jobs/placed-students`.

```sql
-- exact invocation not documented for fn_api_delete_all_placed_students_v001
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_delete_all_placed_students_v001()')`
