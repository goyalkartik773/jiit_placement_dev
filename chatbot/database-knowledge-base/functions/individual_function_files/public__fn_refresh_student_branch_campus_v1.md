# `public.fn_refresh_student_branch_campus_v1`

> **Function ID:** `FUN-049` | **Group:** Derivation and synchronisation | **Safety:** **WRITE**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_refresh_student_branch_campus_v1()')`

## Signature

```sql
public.fn_refresh_student_branch_campus_v1()
```

Returns: **`{ status, message, rowsChanged, rowsTotal, lastRunAt }`.**

## Purpose

rebuilds the roll→branch/campus/batch lookup from every roll observed in the pipeline plus the deterministic roll mapper; records `batch_year` and `updated_at`.

## Parameters

- No arguments.
- No argument type ambiguity.

## Reads

- `job_placed_students`, `offer_students`, `shortlist_students`.

## Writes

- `student_branch_campus` (upsert on `roll_no`).

## Return shape and output

`{ status, message, rowsChanged, rowsTotal, lastRunAt }`.

## Logic and rules

rebuilds the roll→branch/campus/batch lookup from every roll observed in the pipeline plus the deterministic roll mapper; records `batch_year` and `updated_at`. Idempotent and safe to re-run.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `AdminScriptRunner` / maintenance tooling; no HTTP route of its own. ---

```sql
-- exact invocation not documented for fn_refresh_student_branch_campus_v1
```

**Invocation status:** signature-derived — **NOT_EXECUTED**. Replace placeholders with authorized values.

## Safety assessment

- Writes data. Requires admin authorization, explicit intent and a transaction/backup policy.
- Admin-only surface; not part of the anonymous public chatbot scope.

## Relevant questions

- How are placements rebuilt?
- What changed in the sync?

## Caveats

- Admin-only surface; do not expose to public users.

## Source references

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_refresh_student_branch_campus_v1()')`
