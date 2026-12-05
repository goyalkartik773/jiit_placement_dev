# `app_test.offer_students`

> **Object ID:** `TBL-app_test-offer_students` | **Domain:** `test_and_backup` | **Entity:** Test mirror of offer_students  
> **Verification:** DOCUMENTED (mirror parity; types not captured) | **Snapshot:** not captured rows / not captured  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'app_test' schema)`

## Purpose

Pytest scratch table; mirrors public.offer_students with 11 columns. Not used in production.

## Business entity and domain

This table represents **Test mirror of offer_students** in the **test_and_backup** domain. It is a test or backup artifact.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | not captured (mirror parity) | not captured | not captured | Surrogate primary identifier for a student named in an offer row. Mirror of `public.offer_students.id`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 2 | `offer_id` | not captured (mirror parity) | not captured | not captured | The offer batch this student belongs to. FK to offers(id) ON DELETE CASCADE. Mirror of `public.offer_students.offer_id`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 3 | `roll_no` | not captured (mirror parity) | not captured | not captured | Roll/enrollment identifier of the student named in the offer. Student identity is text; no student master table exists. Mirror of `public.offer_students.roll_no`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 4 | `name` | not captured (mirror parity) | not captured | not captured | Student name as extracted from the offer mail. Mirror of `public.offer_students.name`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 5 | `branch` | not captured (mirror parity) | not captured | not captured | Branch recorded for the student in the offer row. Mirror of `public.offer_students.branch`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 6 | `program` | not captured (mirror parity) | not captured | not captured | Degree/program recorded for the student (B.Tech/M.Tech etc.). Mirror of `public.offer_students.program`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 7 | `college` | not captured (mirror parity) | not captured | not captured | College/campus string recorded for the student. Mirror of `public.offer_students.college`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 8 | `email` | not captured (mirror parity) | not captured | not captured | Student email as extracted, if present. Mirror of `public.offer_students.email`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 9 | `role` | not captured (mirror parity) | not captured | not captured | `role` is named in the documented purpose of this student named in an offer. Mirror of `public.offer_students.role`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 10 | `status_raw` | not captured (mirror parity) | not captured | not captured | Original status text for the student in the offer (for example selected/provisional); not normalised. Mirror of `public.offer_students.status_raw`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 11 | `created_at` | not captured (mirror parity) | not captured | not captured | Creation timestamp for the student named in an offer row (UTC where documented). Mirror of `public.offer_students.created_at`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |

### Column constraints and notes

- **`id`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NOT NULL; PRIMARY KEY: pk_offer_students - PRIMARY KEY (id)
- **`offer_id`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NOT NULL; FOREIGN KEY: fk_offer_students_offer_id_offers - FOREIGN KEY (offer_id) REFERENCES offers(id) ON DELETE CASCADE
- **`roll_no`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(64); Nullable; logical join to student_branch_campus.roll_no.
- **`name`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; Nullable; PII.
- **`branch`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`program`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`college`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`email`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(320); Nullable; PII.
- **`role`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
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

**Relevant joins:** mirrors public.offer_students

## SQL examples

```sql
SELECT * FROM app_test.offer_students LIMIT 25;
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
