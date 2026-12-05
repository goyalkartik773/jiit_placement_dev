# `hist.jobs`

> **Object ID:** `TBL-hist-jobs` | **Domain:** `historical_archive` | **Entity:** Archived job posting  
> **Verification:** VERIFIED (schema) | **Snapshot:** 93 rows / 72 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'hist.jobs')`

## Purpose

Archived job postings for 2025-26 (company, profile, category, deadline, location, package).

## Business entity and domain

This table represents **Archived job posting** in the **historical_archive** domain. It is an archive table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `season_id` | text | no | — | Foreign/technical identifier linking this archived job posting row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 2 | `job_id` | text | no | — | Foreign/technical identifier linking this archived job posting row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 3 | `company` | text | no | — | `company` is named in the documented purpose of this archived job posting. | DOCUMENTED |
| 4 | `job_profile` | text | no | — | Attribute `job_profile` of a archived job posting. The source documents the name/type but not a separate business definition; treat it as job profile and verify before use. | UNKNOWN |
| 5 | `placement_category` | text | yes | — | Attribute `placement_category` of a archived job posting. The source documents the name/type but not a separate business definition; treat it as placement category and verify before use. | UNKNOWN |
| 6 | `placement_category_code` | text | yes | — | Attribute `placement_category_code` of a archived job posting. The source documents the name/type but not a separate business definition; treat it as placement category code and verify before use. | UNKNOWN |
| 7 | `created_at` | timestamp with time zone | yes | — | Creation timestamp for the archived job posting row (UTC where documented). | DOCUMENTED |
| 8 | `deadline` | timestamp with time zone | yes | — | Deadline/date by which the archived job posting action must happen. | DOCUMENTED |
| 9 | `location` | text | yes | — | `location` is named in the documented purpose of this archived job posting. | DOCUMENTED |
| 10 | `package_rupees` | numeric | yes | — | Archived job package stored in rupees; use package_lpa in placed_students for LPA where available. | DOCUMENTED |
| 11 | `annum_months` | text | yes | — | Attribute `annum_months` of a archived job posting. The source documents the name/type but not a separate business definition; treat it as annum months and verify before use. | UNKNOWN |

### Column constraints and notes

- **`season_id`** — text; NOT NULL; PRIMARY KEY: jobs_pkey - PRIMARY KEY (season_id, job_id)
- **`job_id`** — text; NOT NULL; PRIMARY KEY: jobs_pkey - PRIMARY KEY (season_id, job_id)
- **`company`** — text; NOT NULL
- **`job_profile`** — text; NOT NULL
- **`placement_category`** — text; NULL
- **`placement_category_code`** — text; NULL
- **`created_at`** — timestamp with time zone; NULL
- **`deadline`** — timestamp with time zone; NULL
- **`location`** — text; NULL
- **`package_rupees`** — Nullable numeric.
- **`annum_months`** — text; NULL

## Keys and indexes

- PRIMARY KEY: `jobs_pkey` — `PRIMARY KEY (season_id, job_id)`

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- **IR-21** — `hist.offers.matched_job_id` ↔ `hist.jobs.job_id` via `offers.season_id = jobs.season_id AND offers.matched_job_id = jobs.job_id`; confidence LOW. Treat as inferred; validate before relying on it.

## Query capabilities

**Can answer:**
- Show 2025-26 job feed/detail.

**Cannot answer independently:**
- Provide live openings or documents.

**Useful filters:** `season_id`, `job_id`, `company`, `deadline`, `package_rupees`

**Useful aggregations:** `COUNT(*)`, `avg(package_rupees)`

**Relevant joins:** hist.seasons.season_id (logical)

## Natural-language questions

- Show 2025-26 jobs.
- What was the eligibility last season?

## SQL examples

```sql
SELECT * FROM hist.jobs LIMIT 25;
```

**Status:** SCHEMA-DERIVED CATALOG INSPECTION — **NOT_EXECUTED**. This is not a business answer; it only shows the object's shape.

## Caveats

- No FKs; documents are not archived (empty documents).

**PII/sensitivity:** none.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'hist.jobs')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
