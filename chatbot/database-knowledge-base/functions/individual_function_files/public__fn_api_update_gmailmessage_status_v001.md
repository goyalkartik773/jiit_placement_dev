# `public.fn_api_update_gmailmessage_status_v001`

> **Function ID:** `FUN-035` | **Group:** Ingestion write functions | **Safety:** **WRITE**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_update_gmailmessage_status_v001(_messageuuid, _status)')`

## Signature

```sql
public.fn_api_update_gmailmessage_status_v001(_messageuuid, _status)
```

Returns: **`{ status, message }`.**

## Purpose

status transition only (e.g.

## Parameters

- Documented arguments: `_messageuuid, _status`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- none documented

## Writes

- `gmailmessages.processingstatus`.

## Return shape and output

`{ status, message }`.

## Logic and rules

status transition only (e.g. `PROCESSED`, `REVIEW_REQUIRED`); no other column touched.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `GmailSyncService`.

```sql
SELECT * FROM public.fn_api_update_gmailmessage_status_v001(<arg>, <arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_update_gmailmessage_status_v001(_messageuuid, _status)')`
