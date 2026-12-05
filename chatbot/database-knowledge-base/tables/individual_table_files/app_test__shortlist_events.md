# `app_test.shortlist_events`

> **Object ID:** `TBL-app_test-shortlist_events` | **Domain:** `test_and_backup` | **Entity:** Test mirror of shortlist_events  
> **Verification:** DOCUMENTED (mirror parity; types not captured) | **Snapshot:** not captured rows / not captured  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'app_test' schema)`

## Purpose

Pytest scratch table; mirrors public.shortlist_events with 14 columns. Not used in production.

## Business entity and domain

This table represents **Test mirror of shortlist_events** in the **test_and_backup** domain. It is a test or backup artifact.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | not captured (mirror parity) | not captured | not captured | Surrogate primary identifier for a shortlist/rejection event row. Mirror of `public.shortlist_events.id`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 2 | `email_id` | not captured (mirror parity) | not captured | not captured | Email that announced the shortlist/rejection event. FK CASCADE. Mirror of `public.shortlist_events.email_id`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 3 | `company_id` | not captured (mirror parity) | not captured | not captured | Company associated with the event. FK SET NULL. Mirror of `public.shortlist_events.company_id`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 4 | `stage` | not captured (mirror parity) | not captured | not captured | Normalised shortlist stage label. Exact vocabulary is not documented. Mirror of `public.shortlist_events.stage`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 5 | `stage_raw` | not captured (mirror parity) | not captured | not captured | Original stage text from the mail. Mirror of `public.shortlist_events.stage_raw`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 6 | `venue` | not captured (mirror parity) | not captured | not captured | Venue for the interview/event, where recorded. Mirror of `public.shortlist_events.venue`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 7 | `reporting_at` | not captured (mirror parity) | not captured | not captured | Reporting date/time for the event. Mirror of `public.shortlist_events.reporting_at`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 8 | `selection_process` | not captured (mirror parity) | not captured | not captured | JSON describing the selection process/steps. Element schema not documented. Mirror of `public.shortlist_events.selection_process`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 9 | `interview_dates` | not captured (mirror parity) | not captured | not captured | JSON array/object of interview dates. Element schema not documented. Mirror of `public.shortlist_events.interview_dates`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 10 | `deadline` | not captured (mirror parity) | not captured | not captured | Deadline/date by which the shortlist/rejection event action must happen. Mirror of `public.shortlist_events.deadline`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 11 | `evidence` | not captured (mirror parity) | not captured | not captured | Attribute `evidence` of a shortlist/rejection event. The source documents the name/type but not a separate business definition; treat it as evidence and verify before use. Mirror of `public.shortlist_events.evidence`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | UNKNOWN |
| 12 | `confidence` | not captured (mirror parity) | not captured | not captured | Extraction/classification confidence for the shortlist/rejection event. Mirror of `public.shortlist_events.confidence`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 13 | `method` | not captured (mirror parity) | not captured | not captured | Extraction/detection method label for the shortlist/rejection event; vocabulary not documented. Mirror of `public.shortlist_events.method`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | INFERRED |
| 14 | `created_at` | not captured (mirror parity) | not captured | not captured | Creation timestamp for the shortlist/rejection event row (UTC where documented). Mirror of `public.shortlist_events.created_at`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |

### Column constraints and notes

- **`id`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NOT NULL; PRIMARY KEY: pk_shortlist_events - PRIMARY KEY (id)
- **`email_id`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NOT NULL; FOREIGN KEY: fk_shortlist_events_email_id_emails - FOREIGN KEY (email_id) REFERENCES emails(id) ON DELETE CASCADE
- **`company_id`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NULL; FOREIGN KEY: fk_shortlist_events_company_id_companies - FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE SET NULL
- **`stage`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(64); NOT NULL text.
- **`stage_raw`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`venue`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`reporting_at`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> timestamp with time zone; NULL
- **`selection_process`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> JSON NOT NULL.
- **`interview_dates`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> JSON NOT NULL.
- **`deadline`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> date; NULL
- **`evidence`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`confidence`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> double precision; NOT NULL
- **`method`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NOT NULL
- **`created_at`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> timestamp with time zone; NOT NULL

## Keys and indexes

- No primary key, foreign key or CHECK constraint documented for this table.

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- None documented beyond the enforced FKs.

## Query capabilities

**Can answer:**
- Only test-fixture inspection.

**Cannot answer independently:**
- Answer any production business question.

**Useful filters:** (none — test artifact)

**Useful aggregations:** (none — test artifact)

**Relevant joins:** mirrors public.shortlist_events

## SQL examples

```sql
SELECT * FROM app_test.shortlist_events LIMIT 25;
```

**Status:** SCHEMA-DERIVED CATALOG INSPECTION — **NOT_EXECUTED**. This is not a business answer; it only shows the object's shape.

## Caveats

- Column names/counts verified identical to public; types were not separately captured.
- Never use app_test for production answers.

**PII/sensitivity:** same shape as public; test data only.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'app_test' schema)`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
