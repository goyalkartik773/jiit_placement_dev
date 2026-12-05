# `public.fn_api_post_notice_v001`

> **Function ID:** `FUN-039` | **Group:** Ingestion write functions | **Safety:** **WRITE**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_post_notice_v001(7 args)')`

## Signature

```sql
public.fn_api_post_notice_v001(_sysidentifier, _title, _content, _author, _createdat, _updatedat, _postedby.)
```

Returns: **`{ id, status }`.**

## Purpose

notice upsert; `status` is forced to `Active` on write.

## Parameters

- Documented arguments: `_sysidentifier, _title, _content, _author, _createdat, _updatedat, _postedby.`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- none documented

## Writes

- `notices` (upsert on `supersetidentifier`).

## Return shape and output

`{ id, status }`.

## Logic and rules

notice upsert; `status` is forced to `Active` on write.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `SuperSetSyncService` (notices sync).

```sql
SELECT * FROM public.fn_api_post_notice_v001(<arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>);
```

**Invocation status:** signature-derived — **NOT_EXECUTED**. Replace placeholders with authorized values.

## Safety assessment

- Writes data. Requires admin authorization, explicit intent and a transaction/backup policy.
- Admin-only surface; not part of the anonymous public chatbot scope.

## Relevant questions

- How does a mail get stored?
- What does this ingest?

## Caveats

- Admin-only surface; do not expose to public users.

## Source references

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_post_notice_v001(7 args)')`
