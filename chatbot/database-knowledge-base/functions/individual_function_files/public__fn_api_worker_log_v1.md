# `public.fn_api_worker_log_v1`

> **Function ID:** `FUN-061` | **Group:** Admin, delete and worker functions | **Safety:** **WRITE**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_worker_log_v1(_worker, _run_id, _severity, _event, _message, _ts)')`

## Signature

```sql
public.fn_api_worker_log_v1(_worker, _run_id, _severity, _event, _message, _ts)
```

Returns: **not documented**

## Purpose

Definition documented; purpose not separately described.

## Parameters

- Documented arguments: `_worker, _run_id, _severity, _event, _message, _ts`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- none documented

## Writes

- `admin_worker_logs` (severity CHECK: DEBUG/INFO/WARN/ERROR).

## Return shape and output

not documented

## Logic and rules

not documented

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `WorkerStore.LogAsync`.

```sql
SELECT * FROM public.fn_api_worker_log_v1(<arg>, <arg>, <arg>, <arg>, <arg>, <arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_worker_log_v1(_worker, _run_id, _severity, _event, _message, _ts)')`
