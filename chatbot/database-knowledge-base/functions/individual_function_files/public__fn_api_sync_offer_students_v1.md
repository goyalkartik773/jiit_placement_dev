# `public.fn_api_sync_offer_students_v1`

> **Function ID:** `FUN-046` | **Group:** Derivation and synchronisation | **Safety:** **WRITE**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_sync_offer_students_v1()')`

## Signature

```sql
public.fn_api_sync_offer_students_v1()
```

Returns: **`{ status, message, jobsTotal, jobsMatched, jobsWithoutPlacements, studentsConsidered, studentsMapped, mappingsInserted, duplicatesSkipped, companiesMatched, companiesSkipped, totalMappings, lastRunAt }`.**

## Purpose

the original projector: for each (company, student) it selects the **earliest** offer (`ORDER BY offers.created_at`) as the winner and inserts one mapping; `ON CONFLICT DO NOTHING` makes it **insert-only** - it never removes or re-attributes an existing row.

## Parameters

- No arguments.
- No argument type ambiguity.

## Reads

- `offer_students`, `offers`, `companies`, `job_placed_students`.

## Writes

- `job_placed_students`.

## Return shape and output

`{ status, message, jobsTotal, jobsMatched, jobsWithoutPlacements, studentsConsidered, studentsMapped, mappingsInserted, duplicatesSkipped, companiesMatched, companiesSkipped, totalMappings, lastRunAt }`.

## Logic and rules

the original projector: for each (company, student) it selects the **earliest** offer (`ORDER BY offers.created_at`) as the winner and inserts one mapping; `ON CONFLICT DO NOTHING` makes it **insert-only** - it never removes or re-attributes an existing row. Consequently a rebuild cannot correct a stale mapping.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `scripts/phase1_regression.py` (regression); superseded by v2 in production.

```sql
-- exact invocation not documented for fn_api_sync_offer_students_v1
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_sync_offer_students_v1()')`
