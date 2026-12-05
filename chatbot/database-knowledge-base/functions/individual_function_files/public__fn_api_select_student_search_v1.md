# `public.fn_api_select_student_search_v1`

> **Function ID:** `FUN-007` | **Group:** Live read APIs | **Safety:** **READ_ONLY**  
> **Admin-only:** no | **Verification:** VERIFIED signature/definition; behaviour DOCUMENTED  
> **Source:** `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_student_search_v1(_page integer, _pagesize integer, _search text)')`

## Signature

```sql
public.fn_api_select_student_search_v1(_page integer, _pagesize integer, _search text)
```

Returns: **`Items[]` with `rollno`, `studentname`, `email`, `branch`, `program`, `college`, `offercount`, `bestpackage`, `offers[]` (each offer: `company`, `role`, `ctctotal`, `ctcraw`, `ctcbasis`, `stipend`, `employmenttype`, `placedat`, `jobid`, `jobprofile`, `offerat`, `offeremailid`, `advertised`, `packageinfo`, `source`).**

## Purpose

a `UNION ALL` of the *placed* view (mapping joined to job/offer) and the *offer-only* view (student with an offer but no mapping).

## Parameters

- Documented arguments: `_page integer, _pagesize integer, _search text`
- Exact SQL types are not captured for every argument; the signature/arity is documented, but type-level invocation details may be incomplete.

## Reads

- `job_placed_students`, `jobs`, `offer_students`, `offers`, `emails`.

## Writes

- none documented

## Return shape and output

`Items[]` with `rollno`, `studentname`, `email`, `branch`, `program`, `college`, `offercount`, `bestpackage`, `offers[]` (each offer: `company`, `role`, `ctctotal`, `ctcraw`, `ctcbasis`, `stipend`, `employmenttype`, `placedat`, `jobid`, `jobprofile`, `offerat`, `offeremailid`, `advertised`, `packageinfo`, `source`).

## Logic and rules

a `UNION ALL` of the *placed* view (mapping joined to job/offer) and the *offer-only* view (student with an offer but no mapping). One row per student+offer; `offercount` and `bestpackage` are window aggregates over the student. Search matches name / roll / email / company. `packageinfo` is suppressed when the offer carries a CTC, to avoid double-reporting. `source` distinguishes `placed` from `offer`.

## Dependencies

- No helper dependency documented; it may still call internal SQL expressions not named here.

## Callers / invocation

- Callers: `GET /api/placements/students`; chatbot student-directory intent.

```sql
SELECT * FROM public.fn_api_select_student_search_v1(<arg>, <arg>, <arg>);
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

- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md (section 'fn_api_select_student_search_v1(_page integer, _pagesize integer, _search text)')`
