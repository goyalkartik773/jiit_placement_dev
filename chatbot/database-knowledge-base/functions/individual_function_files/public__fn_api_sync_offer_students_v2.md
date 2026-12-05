# `public.fn_api_sync_offer_students_v2`

> **Function ID:** `FUN-047` | **Group:** Derivation and synchronisation | **Safety:** **DESTRUCTIVE**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_sync_offer_students_v2()')`

## Signature

```sql
public.fn_api_sync_offer_students_v2()
```

Returns: **`{ status, message, syncVersion, jobsTotal, jobsMatched, jobsWithoutPlacements, studentsConsidered, studentsMapped, mappingsInserted, mappingsRemoved, duplicatesSkipped, candidatesScored, companiesMatched, companiesSkipped, totalMappings, lastRunAt }`.**

## Purpose

the authoritative projector.

## Parameters

- No arguments.
- No argument type ambiguity.

## Reads

- `offer_students`, `offers`, `jobs`, `companies`, `job_placed_students`.

## Writes

- `job_placed_students` (insert **and** delete).

## Return shape and output

`{ status, message, syncVersion, jobsTotal, jobsMatched, jobsWithoutPlacements, studentsConsidered, studentsMapped, mappingsInserted, mappingsRemoved, duplicatesSkipped, candidatesScored, companiesMatched, companiesSkipped, totalMappings, lastRunAt }`.

## Logic and rules

the authoritative projector. For every (company, student) it scores candidate job rows (role/profile similarity via `fn_role_job_score_v1`, company normalisation) and keeps **exactly one** mapping - the best-scoring job. It inserts missing mappings, updates changed ones, and **deletes mappings that no longer score**, which is why the table can shrink. Company matching is normalised, not string-equal. Runs every 10 minutes in the matching worker.

## Dependencies

- Calls/uses `fn_role_job_score_v1` (documented in the body/reads).

## Callers / invocation

- Callers: `MatchingWorkerHost` (interval `Workers:MatchingIntervalMinutes`, default 10); `AdminScriptRunner` (`offer_sync`); `GET /api/admin/jobs/sync-offer-students`.

```sql
-- exact invocation not documented for fn_api_sync_offer_students_v2
```

**Invocation status:** signature-derived — **NOT_EXECUTED**. Replace placeholders with authorized values.

## Safety assessment

- **Destructive.** Deletes or prunes rows. Requires explicit human approval, backup and a verified target.
- Admin-only surface; not part of the anonymous public chatbot scope.

## Relevant questions

- How are placements rebuilt?
- What changed in the sync?

## Caveats

- Destructive: requires explicit human approval and a backup; never call from an anonymous chatbot.
- Admin-only surface; do not expose to public users.
- Deletes as well as inserts; mappings can shrink. Counts are as-of the last run.

## Source references

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_sync_offer_students_v2()')`
