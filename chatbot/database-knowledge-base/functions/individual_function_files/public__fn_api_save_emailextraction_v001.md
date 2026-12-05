# `public.fn_api_save_emailextraction_v001`

> **Function ID:** `FUN-036` | **Group:** Ingestion write functions | **Safety:** **WRITE**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_save_emailextraction_v001(36 args)')`

## Signature

```sql
public.fn_api_save_emailextraction_v001(message uuid, category, relevance + rejection reason, title/content/source, company/role/package details, job type/location/joining/deadline/interview/round/venue, event fields (name/topic/speaker/dates/registration/prize/team/organiser), eligibility, hiring flow, students JSON, total students, links, additional info, processing status, validation message.)
```

Returns: **`{ status, message, id }`.**

## Purpose

one row per message carrying the **whole** LLM extraction as typed columns; `_students` is stored as JSON text.

## Parameters

- Documented arguments: `message uuid, category, relevance + rejection reason, title/content/source, company/role/package details, job type/location/joining/deadline/interview/round/venue, event fields (name/topic/speaker/dates/registration/prize/team/organiser), eligibility, hiring flow, students JSON, total students, links, additional info, processing status, validation message.`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- none documented

## Writes

- `emailextractions` (upsert on `sysgmailmessageuuid`).

## Return shape and output

`{ status, message, id }`.

## Logic and rules

one row per message carrying the **whole** LLM extraction as typed columns; `_students` is stored as JSON text. Re-extraction replaces the row.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `GmailSyncService`.

```sql
SELECT * FROM public.fn_api_save_emailextraction_v001(<arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>, <arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_save_emailextraction_v001(36 args)')`
