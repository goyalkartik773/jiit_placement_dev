# `public.fn_api_admin_overview_v1`

> **Function ID:** `FUN-001` | **Group:** Live read APIs | **Safety:** **READ_ONLY**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_admin_overview_v1()')`

## Signature

```sql
public.fn_api_admin_overview_v1()
```

Returns: **`{ counts: { jobs, jobsActive, notices, gmailMessages, gmailAttachments, emails, emailsCanonical, offers, offerStudents, mappings, shortlistEvents, shortlistStudents, opportunities }, mailbox: { total, processed, reviewRequired }, ... }`.**

## Purpose

one snapshot of every headline counter.

## Parameters

- No arguments.
- No argument type ambiguity.

## Reads

- `jobs`, `notices`, `gmailmessages`, `gmailattachments`, `emails`, `offers`, `offer_students`, `job_placed_students`, `shortlist_events`, `shortlist_students`, `opportunities`, `companies`, `admin_script_runs`.

## Writes

- none documented

## Return shape and output

`{ counts: { jobs, jobsActive, notices, gmailMessages, gmailAttachments, emails, emailsCanonical, offers, offerStudents, mappings, shortlistEvents, shortlistStudents, opportunities }, mailbox: { total, processed, reviewRequired }, ... }`.

## Logic and rules

one snapshot of every headline counter. `jobsActive` counts `status = 'Active'`; `emailsCanonical` counts `is_canonical = true`; `mailbox.processed` / `reviewRequired` are `COUNT(*) FILTER` over `gmailmessages.processingstatus`. Used as the admin dashboard and as the before/after probe for sync and delete operations.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `GET /api/admin/overview`; `AdminScriptRunner` (before/after counters); `AdminDeleteScripts`.

```sql
-- exact invocation not documented for fn_api_admin_overview_v1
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

## Source references

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_admin_overview_v1()')`
