# `public.fn_api_select_gmailmessage_v1`

> **Function ID:** `FUN-014` | **Group:** Live read APIs | **Safety:** **READ_ONLY**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_gmailmessage_v1(_messageid text)')`

## Signature

```sql
public.fn_api_select_gmailmessage_v1(_messageid text)
```

Returns: **`{ status, data{...}, attachments[], extraction{...} }`.**

## Purpose

one message with its attachments and legacy extraction; `status` reports found/not-found.

## Parameters

- Documented arguments: `_messageid text`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- `gmailmessages`, `gmailattachments`, `emailextractions`.

## Writes

- none documented

## Return shape and output

`{ status, data{...}, attachments[], extraction{...} }`.

## Logic and rules

one message with its attachments and legacy extraction; `status` reports found/not-found.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `GmailSyncService` (idempotency check before insert); operational scripts.

```sql
SELECT * FROM public.fn_api_select_gmailmessage_v1(<arg>);
```

**Invocation status:** signature-derived — **NOT_EXECUTED**. Replace placeholders with authorized values.

## Safety assessment

- Read-only by documented body. Safe for public read scope if the caller is authorized and PII is minimised.
- Admin-only surface; not part of the anonymous public chatbot scope.

## Relevant questions

- What does this API return?
- Which tables does this read?

## Caveats

- Admin-only surface; do not expose to public users.
- May read/store PII; do not return raw mail/body data.

## Source references

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_gmailmessage_v1(_messageid text)')`
