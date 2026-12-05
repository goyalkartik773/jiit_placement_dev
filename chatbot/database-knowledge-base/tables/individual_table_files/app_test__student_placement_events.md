# `app_test.student_placement_events`

> **Object ID:** `TBL-app_test-student_placement_events` | **Domain:** `test_and_backup` | **Entity:** Test mirror of student_placement_events  
> **Verification:** DOCUMENTED (mirror parity; types not captured) | **Snapshot:** not captured rows / not captured  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'app_test' schema)`

## Purpose

Pytest scratch table; mirrors public.student_placement_events with 13 columns. Not used in production.

## Business entity and domain

This table represents **Test mirror of student_placement_events** in the **test_and_backup** domain. It is a test or backup artifact.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | not captured (mirror parity) | not captured | not captured | Surrogate primary identifier for a normalized per-student event row. Mirror of `public.student_placement_events.id`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 2 | `roll_no` | not captured (mirror parity) | not captured | not captured | Student roll/enrollment identifier. Mirror of `public.student_placement_events.roll_no`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 3 | `name` | not captured (mirror parity) | not captured | not captured | Name attribute of the normalized per-student event. Mirror of `public.student_placement_events.name`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 4 | `company_id` | not captured (mirror parity) | not captured | not captured | Foreign/technical identifier linking this normalized per-student event row to another entity; the documented relationship determines the target. Mirror of `public.student_placement_events.company_id`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 5 | `email_id` | not captured (mirror parity) | not captured | not captured | Foreign/technical identifier linking this normalized per-student event row to another entity; the documented relationship determines the target. Mirror of `public.student_placement_events.email_id`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 6 | `event_type` | not captured (mirror parity) | not captured | not captured | Type of per-student event (placed/shortlisted/rejected etc.). Exact vocabulary is not exhaustively documented. Mirror of `public.student_placement_events.event_type`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 7 | `stage` | not captured (mirror parity) | not captured | not captured | Attribute `stage` of a normalized per-student event. The source documents the name/type but not a separate business definition; treat it as stage and verify before use. Mirror of `public.student_placement_events.stage`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | UNKNOWN |
| 8 | `normalized_status` | not captured (mirror parity) | not captured | not captured | Normalised status derived from the event, used for filtering/aggregation. Exact vocabulary is not exhaustively documented. Mirror of `public.student_placement_events.normalized_status`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 9 | `event_date` | not captured (mirror parity) | not captured | not captured | Date associated with the per-student event. Mirror of `public.student_placement_events.event_date`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 10 | `source_text` | not captured (mirror parity) | not captured | not captured | Attribute `source_text` of a normalized per-student event. The source documents the name/type but not a separate business definition; treat it as source text and verify before use. Mirror of `public.student_placement_events.source_text`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | UNKNOWN |
| 11 | `confidence` | not captured (mirror parity) | not captured | not captured | Confidence of the event extraction. Mirror of `public.student_placement_events.confidence`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 12 | `method` | not captured (mirror parity) | not captured | not captured | Extraction/detection method label for the normalized per-student event; vocabulary not documented. Mirror of `public.student_placement_events.method`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | INFERRED |
| 13 | `created_at` | not captured (mirror parity) | not captured | not captured | Creation timestamp for the normalized per-student event row (UTC where documented). Mirror of `public.student_placement_events.created_at`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |

### Column constraints and notes

- **`id`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NOT NULL; PRIMARY KEY: pk_student_placement_events - PRIMARY KEY (id)
- **`roll_no`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(64); NULL; UNIQUE (email_id, roll_no, event_type)
- **`name`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`company_id`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NULL; FOREIGN KEY: fk_student_placement_events_company_id_companies - FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE SET NULL
- **`email_id`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NOT NULL; FOREIGN KEY: fk_student_placement_events_email_id_emails - FOREIGN KEY (email_id) REFERENCES emails(id) ON DELETE CASCADE; UNIQUE (email_id, roll_no, event_type)
- **`event_type`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NOT NULL; part of UNIQUE(email_id, roll_no, event_type).; UNIQUE (email_id, roll_no, event_type)
- **`stage`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`normalized_status`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NOT NULL text.
- **`event_date`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> Nullable date.
- **`source_text`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`confidence`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> double precision; NOT NULL double.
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

**Relevant joins:** mirrors public.student_placement_events

## SQL examples

```sql
SELECT * FROM app_test.student_placement_events LIMIT 25;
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
