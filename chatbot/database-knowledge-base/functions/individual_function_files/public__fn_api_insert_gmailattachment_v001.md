# `public.fn_api_insert_gmailattachment_v001`

> **Function ID:** `FUN-034` | **Group:** Ingestion write functions | **Safety:** **WRITE**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_insert_gmailattachment_v001(7 args)')`

## Signature

```sql
public.fn_api_insert_gmailattachment_v001(_sysgmailmessageuuid, _gmailattachmentid, _filename, _mimetype, _filesize, _filepath, _extractedtext.)
```

Returns: **`{ status, message, id }`.**

## Purpose

an `ON CONFLICT (gmailattachmentid) DO UPDATE` that **preserves an existing `extractedtext`** when the incoming value is null/empty - so a re-sync cannot wipe OCR/text already produced.

## Parameters

- Documented arguments: `_sysgmailmessageuuid, _gmailattachmentid, _filename, _mimetype, _filesize, _filepath, _extractedtext.`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- none documented

## Writes

- `gmailattachments` (upsert on `gmailattachmentid`).

## Return shape and output

`{ status, message, id }`.

## Logic and rules

an `ON CONFLICT (gmailattachmentid) DO UPDATE` that **preserves an existing `extractedtext`** when the incoming value is null/empty - so a re-sync cannot wipe OCR/text already produced.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `GmailSyncService`.

```sql
SELECT * FROM public.fn_api_insert_gmailattachment_v001(<arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>);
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
- May read/store PII; do not return raw mail/body data.

## Source references

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_insert_gmailattachment_v001(7 args)')`
