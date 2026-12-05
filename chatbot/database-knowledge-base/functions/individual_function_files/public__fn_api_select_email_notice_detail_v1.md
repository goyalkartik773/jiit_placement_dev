# `public.fn_api_select_email_notice_detail_v1`

> **Function ID:** `FUN-012` | **Group:** Live read APIs | **Safety:** **READ_ONLY**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_email_notice_detail_v1(_emailid text)')`

## Signature

```sql
public.fn_api_select_email_notice_detail_v1(_emailid text)
```

Returns: **`{ found, id, gmailmessageid, subject, snippet, sender, senderemail, recipient, cc, receivedat, classification, ... , students[], rounds[], attachments[] }`.**

## Purpose

one canonical email with its attachment metadata, funnel rounds and shortlisted students.

## Parameters

- Documented arguments: `_emailid text`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- `emails`, `email_attachments`, `funnel_counts`, `shortlist_students`.

## Writes

- none documented

## Return shape and output

`{ found, id, gmailmessageid, subject, snippet, sender, senderemail, recipient, cc, receivedat, classification, ... , students[], rounds[], attachments[] }`.

## Logic and rules

one canonical email with its attachment metadata, funnel rounds and shortlisted students. Returns `found=false` for an unknown id.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `GET /api/notices/email/{id}`; chatbot notice detail.

```sql
SELECT * FROM public.fn_api_select_email_notice_detail_v1(<arg>);
```

**Invocation status:** signature-derived — **NOT_EXECUTED**. Replace placeholders with authorized values.

## Safety assessment

- Read-only by documented body. Safe for public read scope if the caller is authorized and PII is minimised.

## Relevant questions

- What does this API return?
- Which tables does this read?

## Caveats

- None beyond the documented safety boundary.

## Source references

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_email_notice_detail_v1(_emailid text)')`
