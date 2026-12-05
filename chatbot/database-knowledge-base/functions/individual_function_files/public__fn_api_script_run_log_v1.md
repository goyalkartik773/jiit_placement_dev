# `public.fn_api_script_run_log_v1`

> **Function ID:** `FUN-056` | **Group:** Admin, delete and worker functions | **Safety:** **WRITE**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_script_run_log_v1(_script, _status, _username, _message, _counters, _output, _durationms)')`

## Signature

```sql
public.fn_api_script_run_log_v1(_script, _status, _username, _message, _counters, _output, _durationms)
```

Returns: **not documented**

## Purpose

convenience for short scripts that only need a result record.

## Parameters

- Documented arguments: `_script, _status, _username, _message, _counters, _output, _durationms`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- none documented

## Writes

- `admin_script_runs` as a **single completed row** (no separate begin/finish).

## Return shape and output

not documented

## Logic and rules

convenience for short scripts that only need a result record.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `AdminScriptRunLog.Log`.

```sql
SELECT * FROM public.fn_api_script_run_log_v1(<arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_script_run_log_v1(_script, _status, _username, _message, _counters, _output, _durationms)')`
