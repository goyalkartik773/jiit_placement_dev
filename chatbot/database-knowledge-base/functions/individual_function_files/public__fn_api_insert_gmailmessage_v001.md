# `public.fn_api_insert_gmailmessage_v001`

> **Function ID:** `FUN-033` | **Group:** Ingestion write functions | **Safety:** **WRITE**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_insert_gmailmessage_v001(17 args)')`

## Signature

```sql
public.fn_api_insert_gmailmessage_v001(_gmailmessageid, _gmailthreadid, _sourcegroup, _sourcegroupemail, _sender, _recipient, _cc, _bcc, _replyto, _subject, _receivedat, _bodytext, _bodyhtml, _snippet, _hasattachments, _labelids, _rawpayload.)
```

Returns: **`{ status, message, id }`.**

## Purpose

validates that the Gmail id is present, then upserts the cached message; timestamps are set server-side; `processingstatus` starts at `RECEIVED`.

## Parameters

- Documented arguments: `_gmailmessageid, _gmailthreadid, _sourcegroup, _sourcegroupemail, _sender, _recipient, _cc, _bcc, _replyto, _subject, _receivedat, _bodytext, _bodyhtml, _snippet, _hasattachments, _labelids, _rawpayload.`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- none documented

## Writes

- `gmailmessages` (insert or update on `gmailmessageid`).

## Return shape and output

`{ status, message, id }`.

## Logic and rules

validates that the Gmail id is present, then upserts the cached message; timestamps are set server-side; `processingstatus` starts at `RECEIVED`. Re-running over the same message updates the body/labels rather than duplicating.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `GmailSyncService.SaveMessageAsync`.

```sql
SELECT * FROM public.fn_api_insert_gmailmessage_v001(<arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_insert_gmailmessage_v001(17 args)')`
