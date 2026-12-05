# `public.fn_api_worker_log_prune_v1`

> **Function ID:** `FUN-063` | **Group:** Admin, delete and worker functions | **Safety:** **DESTRUCTIVE**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_worker_log_prune_v1(_worker, _keep)')`

## Signature

```sql
public.fn_api_worker_log_prune_v1(_worker, _keep)
```

Returns: **not documented**

## Purpose

Definition documented; purpose not separately described.

## Parameters

- Documented arguments: `_worker, _keep`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- none documented

## Writes

- deletes all but the newest `_keep` rows for one worker.

## Return shape and output

not documented

## Logic and rules

not documented

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: no scheduled caller in the deployed code (invoked manually/operationally).

```sql
SELECT * FROM public.fn_api_worker_log_prune_v1(<arg>, <arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_worker_log_prune_v1(_worker, _keep)')`
