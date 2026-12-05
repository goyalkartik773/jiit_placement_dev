# `public.fn_api_select_gmailmessages_v1`

> **Function ID:** `FUN-013` | **Group:** Live read APIs | **Safety:** **READ_ONLY**  
> **Admin-only:** YES | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_gmailmessages_v1(_page integer, _pagesize integer, _sourcegroup text, _processingstatus text, _search text)')`

## Signature

```sql
public.fn_api_select_gmailmessages_v1(_page integer, _pagesize integer, _sourcegroup text, _processingstatus text, _search text)
```

Returns: **`{ Items[], TotalCount, Page, PageSize, TotalPages }` (subject/sender/date/source group/status).**

## Purpose

the raw-mailbox browser with three independent filters.

## Parameters

- Documented arguments: `_page integer, _pagesize integer, _sourcegroup text, _processingstatus text, _search text`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- `gmailmessages`.

## Writes

- none documented

## Return shape and output

`{ Items[], TotalCount, Page, PageSize, TotalPages }` (subject/sender/date/source group/status).

## Logic and rules

the raw-mailbox browser with three independent filters. Used by the admin mailbox screen and by the watcher status probe.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: no controller route in the deployed build (the admin UI reads notices instead); used by operational tooling.

```sql
SELECT * FROM public.fn_api_select_gmailmessages_v1(<arg>, <arg>, <arg>, <arg>, <arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_gmailmessages_v1(_page integer, _pagesize integer, _sourcegroup text, _processingstatus text, _search text)')`
