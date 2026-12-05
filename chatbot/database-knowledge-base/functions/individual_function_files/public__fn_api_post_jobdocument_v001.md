# `public.fn_api_post_jobdocument_v001`

> **Function ID:** `FUN-040` | **Group:** Ingestion write functions | **Safety:** **WRITE**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_post_jobdocument_v001(6 args)')`

## Signature

```sql
public.fn_api_post_jobdocument_v001(6 args)
```

Returns: **not documented**

## Purpose

stores name/path/content type/size for a remote document; the binary is downloaded separately to the documents volume.

## Parameters

- Documented arguments: `6 args`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- none documented

## Writes

- `jobdocuments` (upsert on `documentidentifier`).

## Return shape and output

not documented

## Logic and rules

stores name/path/content type/size for a remote document; the binary is downloaded separately to the documents volume.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `SuperSetSyncService`.

```sql
SELECT * FROM public.fn_api_post_jobdocument_v001(<arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_post_jobdocument_v001(6 args)')`
