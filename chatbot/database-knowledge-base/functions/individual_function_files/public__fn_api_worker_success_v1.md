# `public.fn_api_worker_success_v1`

> **Function ID:** `FUN-058` | **Group:** Admin, delete and worker functions | **Safety:** **WRITE**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_worker_success_v1(_worker, _metrics)')`

## Signature

```sql
public.fn_api_worker_success_v1(_worker, _metrics)
```

Returns: **not documented**

## Purpose

Definition documented; purpose not separately described.

## Parameters

- Documented arguments: `_worker, _metrics`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- none documented

## Writes

- `admin_workers`: `state='RUNNING'`, clears `last_error`, sets metrics + `last_success_at`.

## Return shape and output

not documented

## Logic and rules

not documented

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `WorkerStore.SuccessAsync` after a successful cycle.

```sql
SELECT * FROM public.fn_api_worker_success_v1(<arg>, <arg>);
```

**Invocation status:** signature-derived — **NOT_EXECUTED**. Replace placeholders with authorized values.

## Safety assessment

- Writes data. Requires admin authorization, explicit intent and a transaction/backup policy.
- Admin-only surface; not part of the anonymous public chatbot scope.

## Relevant questions

- What is the admin/worker state?
- Is this operation destructive?

## Caveats

- Admin-only surface; do not expose to public users.

## Source references

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_worker_success_v1(_worker, _metrics)')`
