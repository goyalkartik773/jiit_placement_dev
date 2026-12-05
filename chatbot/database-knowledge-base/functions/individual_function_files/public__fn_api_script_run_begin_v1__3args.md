# `public.fn_api_script_run_begin_v1__3args`

> **Function ID:** `FUN-053` | **Group:** Admin, delete and worker functions | **Safety:** **WRITE**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_script_run_begin_v1(_script, _username, _message)')`

## Signature

```sql
public.fn_api_script_run_begin_v1__3args(_script, _username, _message)
```

Returns: **`{ status, message, id }` (the run id used by later calls).**

## Purpose

Opens an audit row in admin_script_runs with status 'running' and returns the run id used by later calls.

## Parameters

- Documented arguments: `_script, _username, _message`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- none documented

## Writes

- `admin_script_runs` (insert, status `running`).

## Return shape and output

`{ status, message, id }` (the run id used by later calls).

## Logic and rules

Opens an audit row in admin_script_runs with status 'running' and returns the run id used by later calls. Legacy 3-argument signature.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `AdminScriptRunLog.Begin`.

```sql
SELECT * FROM public.fn_api_script_run_begin_v1(<arg>, <arg>, <arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_script_run_begin_v1(_script, _username, _message)')`
