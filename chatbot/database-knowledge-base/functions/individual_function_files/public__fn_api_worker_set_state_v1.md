# `public.fn_api_worker_set_state_v1`

> **Function ID:** `FUN-059` | **Group:** Admin, delete and worker functions | **Safety:** **WRITE**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_worker_set_state_v1(_worker, _state, _error, _restart, _host_id)')`

## Signature

```sql
public.fn_api_worker_set_state_v1(_worker, _state, _error, _restart, _host_id)
```

Returns: **`{ status, worker, previous, state }`.**

## Purpose

Definition documented; purpose not separately described.

## Parameters

- Documented arguments: `_worker, _state, _error, _restart, _host_id`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- none documented

## Writes

- `admin_workers`: state (validated against the 7 allowed values), error text, host id, `state_since`; increments `restart_count` when `_restart` is true.

## Return shape and output

`{ status, worker, previous, state }`.

## Logic and rules

not documented

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `WorkerStore.SetStateAsync` (supervisor).

```sql
SELECT * FROM public.fn_api_worker_set_state_v1(<arg>, <arg>, <arg>, <arg>, <arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_worker_set_state_v1(_worker, _state, _error, _restart, _host_id)')`
