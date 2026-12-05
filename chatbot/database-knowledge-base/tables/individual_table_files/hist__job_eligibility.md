# `hist.job_eligibility`

> **Object ID:** `TBL-hist-job_eligibility` | **Domain:** `historical_archive` | **Entity:** Archived eligibility mark  
> **Verification:** VERIFIED (schema) | **Snapshot:** 83 rows / 32 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'hist.job_eligibility')`

## Purpose

Archived eligibility marks (level, numeric criteria) per archived job.

## Business entity and domain

This table represents **Archived eligibility mark** in the **historical_archive** domain. It is an archive table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `season_id` | text | no | — | Foreign/technical identifier linking this archived eligibility mark row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 2 | `job_id` | text | no | — | Foreign/technical identifier linking this archived eligibility mark row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 3 | `level` | text | no | — | Level/category for the archived eligibility mark. | DOCUMENTED |
| 4 | `criteria` | numeric | no | — | Numeric eligibility criterion/cutoff for the archived eligibility mark. | DOCUMENTED |

### Column constraints and notes

- **`season_id`** — text; NOT NULL; PRIMARY KEY: job_eligibility_pkey - PRIMARY KEY (season_id, job_id, level, criteria)
- **`job_id`** — text; NOT NULL; PRIMARY KEY: job_eligibility_pkey - PRIMARY KEY (season_id, job_id, level, criteria)
- **`level`** — text; NOT NULL; PRIMARY KEY: job_eligibility_pkey - PRIMARY KEY (season_id, job_id, level, criteria)
- **`criteria`** — numeric; NOT NULL; PRIMARY KEY: job_eligibility_pkey - PRIMARY KEY (season_id, job_id, level, criteria)

## Keys and indexes

- PRIMARY KEY: `job_eligibility_pkey` — `PRIMARY KEY (season_id, job_id, level, criteria)`

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- None documented beyond the enforced FKs.

## Query capabilities

**Can answer:**
- Show 2025-26 eligibility cutoffs.

**Cannot answer independently:**
- Evaluate current-season jobs.

**Useful filters:** `season_id`, `job_id`, `level`, `criteria`

**Useful aggregations:** `min(criteria)`, `max(criteria)`

**Relevant joins:** hist.seasons.season_id (logical)

## Natural-language questions

- Show 2025-26 jobs.
- What was the eligibility last season?

## SQL examples

```sql
SELECT * FROM hist.job_eligibility LIMIT 25;
```

**Status:** SCHEMA-DERIVED CATALOG INSPECTION — **NOT_EXECUTED**. This is not a business answer; it only shows the object's shape.

## Caveats

- No FK to hist.jobs; join on season_id+job_id (logical).

**PII/sensitivity:** none.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'hist.job_eligibility')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
