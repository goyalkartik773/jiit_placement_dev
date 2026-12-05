# `hist.job_eligibility_courses`

> **Object ID:** `TBL-hist-job_eligibility_courses` | **Domain:** `historical_archive` | **Entity:** Archived eligible course  
> **Verification:** VERIFIED (schema) | **Snapshot:** 475 rows / 160 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'hist.job_eligibility_courses')`

## Purpose

Archived eligible course names per archived job.

## Business entity and domain

This table represents **Archived eligible course** in the **historical_archive** domain. It is an archive table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `season_id` | text | no | — | Foreign/technical identifier linking this archived eligible course row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 2 | `job_id` | text | no | — | Foreign/technical identifier linking this archived eligible course row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 3 | `course_name` | text | no | — | Academic attribute associated with the archived eligible course. | DOCUMENTED |

### Column constraints and notes

- **`season_id`** — text; NOT NULL; PRIMARY KEY: job_eligibility_courses_pkey - PRIMARY KEY (season_id, job_id, course_name)
- **`job_id`** — text; NOT NULL; PRIMARY KEY: job_eligibility_courses_pkey - PRIMARY KEY (season_id, job_id, course_name)
- **`course_name`** — text; NOT NULL; PRIMARY KEY: job_eligibility_courses_pkey - PRIMARY KEY (season_id, job_id, course_name)

## Keys and indexes

- PRIMARY KEY: `job_eligibility_courses_pkey` — `PRIMARY KEY (season_id, job_id, course_name)`

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- None documented beyond the enforced FKs.

## Query capabilities

**Can answer:**
- List 2025-26 eligible courses.

**Cannot answer independently:**
- Infer unlisted courses are eligible.

**Useful filters:** `season_id`, `job_id`, `course_name`

**Useful aggregations:** `COUNT(*)`

**Relevant joins:** hist.seasons.season_id (logical)

## Natural-language questions

- Show 2025-26 jobs.
- What was the eligibility last season?

## SQL examples

```sql
SELECT * FROM hist.job_eligibility_courses LIMIT 25;
```

**Status:** SCHEMA-DERIVED CATALOG INSPECTION — **NOT_EXECUTED**. This is not a business answer; it only shows the object's shape.

## Caveats

- No FK; logical join on season_id+job_id.

**PII/sensitivity:** none.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'hist.job_eligibility_courses')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
