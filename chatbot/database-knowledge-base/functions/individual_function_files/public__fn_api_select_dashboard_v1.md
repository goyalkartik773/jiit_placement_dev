# `public.fn_api_select_dashboard_v1`

> **Function ID:** `FUN-003` | **Group:** Live read APIs | **Safety:** **READ_ONLY**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_dashboard_v1()')`

## Signature

```sql
public.fn_api_select_dashboard_v1()
```

Returns: **`{ totalJobs, totalNotices, totalGmailMessages, gmailProcessed, gmailReviewRequired, totalExtractions, placementOffers, jobPostings }`.**

## Purpose

card counters only; no pagination, no joins.

## Parameters

- No arguments.
- No argument type ambiguity.

## Reads

- `jobs`, `notices`, `gmailmessages`, `emailextractions`, `studentplacements`-era counters (see body).

## Writes

- none documented

## Return shape and output

`{ totalJobs, totalNotices, totalGmailMessages, gmailProcessed, gmailReviewRequired, totalExtractions, placementOffers, jobPostings }`.

## Logic and rules

card counters only; no pagination, no joins. `placementOffers` and `jobPostings` are the two placement buckets exposed on the dashboard.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `GET /api/dashboard` (admin JWT).

```sql
-- exact invocation not documented for fn_api_select_dashboard_v1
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_dashboard_v1()')`
