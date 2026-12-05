# `public.job_placed_students_rockwell_20261020_bak`

> **Object ID:** `TBL-public-job_placed_students_rockwell_20261020_bak` | **Domain:** `test_and_backup` | **Entity:** Pre-fix mapping snapshot (Rockwell)  
> **Verification:** VERIFIED (schema) | **Snapshot:** 2 rows / 16 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.job_placed_students_rockwell_20261020_bak')`

## Purpose

Frozen pre-fix copy of job_placed_students (2 rows) kept for audit. Not read by the application.

## Business entity and domain

This table represents **Pre-fix mapping snapshot (Rockwell)** in the **test_and_backup** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | text | yes | — | Surrogate primary identifier for a pre-fix mapping snapshot (rockwell) row. | DOCUMENTED |
| 2 | `job_id` | text | yes | — | Foreign/technical identifier linking this pre-fix mapping snapshot (rockwell) row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 3 | `student_roll_no` | text | yes | — | Student roll/enrollment identifier. | DOCUMENTED |
| 4 | `student_name` | text | yes | — | Name attribute of the pre-fix mapping snapshot (rockwell). | DOCUMENTED |
| 5 | `offer_email_id` | text | yes | — | Foreign/technical identifier linking this pre-fix mapping snapshot (rockwell) row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 6 | `company_name` | text | yes | — | Name attribute of the pre-fix mapping snapshot (rockwell). | DOCUMENTED |
| 7 | `placed_at` | timestamp with time zone | yes | — | Date/time value for the pre-fix mapping snapshot (rockwell) (UTC where documented). | DOCUMENTED |

### Column constraints and notes

- **`id`** — text; NULL
- **`job_id`** — text; NULL
- **`student_roll_no`** — text; NULL
- **`student_name`** — text; NULL
- **`offer_email_id`** — text; NULL
- **`company_name`** — text; NULL
- **`placed_at`** — timestamp with time zone; NULL

## Keys and indexes

- No primary key, foreign key or CHECK constraint documented for this table.

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- None documented beyond the enforced FKs.

## Query capabilities

**Can answer:**
- Audit a pre-fix two-row snapshot.

**Cannot answer independently:**
- Answer current placement questions.

**Useful filters:** `job_id`, `student_roll_no`

**Useful aggregations:** `COUNT(*)`

**Relevant joins:** none documented.

## SQL examples

```sql
SELECT * FROM public.job_placed_students_rockwell_20261020_bak LIMIT 25;
```

**Status:** SCHEMA-DERIVED CATALOG INSPECTION — **NOT_EXECUTED**. This is not a business answer; it only shows the object's shape.

## Caveats

- 2 rows; no PK/FK; never read.

**PII/sensitivity:** high.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.job_placed_students_rockwell_20261020_bak')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
