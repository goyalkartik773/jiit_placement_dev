# `public.fn_api_worker_set_desired_v1`

> **Function ID:** `FUN-060` | **Group:** Admin, delete and worker functions | **Safety:** **WRITE**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_worker_set_desired_v1(_worker, _desired)')`

## Signature

```sql
public.fn_api_worker_set_desired_v1(_worker, _desired)
```

Returns: **`{ status, changed, worker, desired }`.**

## Purpose

Definition documented; purpose not separately described.

## Parameters

- Documented arguments: `_worker, _desired`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- none documented

## Writes

- `admin_workers.desired_state` (`running` | `stopped`, CHECK-enforced).

## Return shape and output

`{ status, changed, worker, desired }`.

## Logic and rules

not documented

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `POST /api/admin/workers/{worker}/start|stop|automatic`.

```sql
SELECT * FROM public.fn_api_worker_set_desired_v1(<arg>, <arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_worker_set_desired_v1(_worker, _desired)')`
