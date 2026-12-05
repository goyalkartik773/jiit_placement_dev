# `app_test.shortlist_students`

> **Object ID:** `TBL-app_test-shortlist_students` | **Domain:** `test_and_backup` | **Entity:** Test mirror of shortlist_students  
> **Verification:** DOCUMENTED (mirror parity; types not captured) | **Snapshot:** not captured rows / not captured  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'app_test' schema)`

## Purpose

Pytest scratch table; mirrors public.shortlist_students with 9 columns. Not used in production.

## Business entity and domain

This table represents **Test mirror of shortlist_students** in the **test_and_backup** domain. It is a test or backup artifact.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | not captured (mirror parity) | not captured | not captured | Surrogate primary identifier for a shortlisted student row. Mirror of `public.shortlist_students.id`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 2 | `shortlist_event_id` | not captured (mirror parity) | not captured | not captured | Parent shortlist event. FK CASCADE. Mirror of `public.shortlist_students.shortlist_event_id`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 3 | `roll_no` | not captured (mirror parity) | not captured | not captured | Roll number of the shortlisted student. Mirror of `public.shortlist_students.roll_no`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 4 | `name` | not captured (mirror parity) | not captured | not captured | Name attribute of the shortlisted student. Mirror of `public.shortlist_students.name`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 5 | `branch` | not captured (mirror parity) | not captured | not captured | Academic attribute associated with the shortlisted student. Mirror of `public.shortlist_students.branch`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 6 | `program` | not captured (mirror parity) | not captured | not captured | Academic attribute associated with the shortlisted student. Mirror of `public.shortlist_students.program`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 7 | `college` | not captured (mirror parity) | not captured | not captured | Academic attribute associated with the shortlisted student. Mirror of `public.shortlist_students.college`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 8 | `status_raw` | not captured (mirror parity) | not captured | not captured | Original status text for the shortlisted student (selected/rejected/waitlisted etc.); exact vocabulary not documented. Mirror of `public.shortlist_students.status_raw`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 9 | `created_at` | not captured (mirror parity) | not captured | not captured | Creation timestamp for the shortlisted student row (UTC where documented). Mirror of `public.shortlist_students.created_at`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |

### Column constraints and notes

- **`id`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NOT NULL; PRIMARY KEY: pk_shortlist_students - PRIMARY KEY (id)
- **`shortlist_event_id`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NOT NULL; FOREIGN KEY: fk_shortlist_students_shortlist_event_id_shortlist_events - FOREIGN KEY (shortlist_event_id) REFERENCES shortlist_events(id) ON DELETE CASCADE
- **`roll_no`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(64); Nullable; logical join to offer_students.roll_no.
- **`name`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`branch`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`program`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`college`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`status_raw`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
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

**Relevant joins:** mirrors public.shortlist_students

## SQL examples

```sql
SELECT * FROM app_test.shortlist_students LIMIT 25;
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
