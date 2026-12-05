# `public.jobeligibilitycourses`

> **Object ID:** `TBL-public-jobeligibilitycourses` | **Domain:** `eligibility` | **Entity:** Eligible course for a job  
> **Verification:** VERIFIED (schema) | **Snapshot:** 1192 rows / 353 MB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.jobeligibilitycourses')`

## Purpose

Eligible course names per job (large: 1,192 rows / 353 MB because of wide text payloads).

## Business entity and domain

This table represents **Eligible course for a job** in the **eligibility** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | text | no | — | Surrogate primary identifier for a eligible course for a job row. | DOCUMENTED |
| 2 | `sysjobuuid` | text | no | — | UUID-style external/technical identifier for this eligible course for a job. | DOCUMENTED |
| 3 | `coursename` | text | no | — | Course name allowed to apply for the job. Course matching is normalised (for example CSE vs B.Tech CSE). | DOCUMENTED |
| 4 | `status` | text | no | — | State/status field for the eligible course for a job; exact value vocabulary is not documented unless stated in the table notes. | INFERRED |
| 5 | `posteddatetime` | timestamp with time zone | no | — | Publication timestamp for the eligible course for a job (UTC where documented). | DOCUMENTED |
| 6 | `updateddatetime` | timestamp with time zone | yes | — | Date/time value for the eligible course for a job (UTC where documented). | DOCUMENTED |

### Column constraints and notes

- **`id`** — text; NOT NULL; PRIMARY KEY: PK_JobEligibilityCourses - PRIMARY KEY (id)
- **`sysjobuuid`** — text; NOT NULL
- **`coursename`** — NOT NULL text; no FK.
- **`status`** — text; NOT NULL
- **`posteddatetime`** — timestamp with time zone; NOT NULL
- **`updateddatetime`** — timestamp with time zone; NULL

## Keys and indexes

- PRIMARY KEY: `PK_JobEligibilityCourses` — `PRIMARY KEY (id)`

**Indexes:**

- `IX_JobEligibilityCourses_SysJobUuid`

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- **IR-03** — `public.jobs.id` ↔ `public.jobeligibilitycourses.sysjobuuid` via `jobs.id = jobeligibilitycourses.sysjobuuid`; confidence HIGH. 

## Query capabilities

**Can answer:**
- List eligible courses for a job.
- Check whether CSE is eligible.

**Cannot answer independently:**
- Infer eligibility for courses not listed.

**Useful filters:** `sysjobuuid`, `coursename`

**Useful aggregations:** `COUNT(*)`, `COUNT(DISTINCT coursename)`

**Relevant joins:** jobs.id = jobeligibilitycourses.sysjobuuid (logical, no FK)

## Natural-language questions

- What is the package/deadline for this job?
- Show the job description.
- Am I eligible for Amazon with 7 CGPA?
- What is the class XII cutoff?
- Compare eligibility for Amazon and Infosys.
- Which company has the lowest CGPA cutoff?

## SQL examples

### Job detail via API function (`QE-02`)

```sql
SELECT * FROM public.fn_api_select_jobdetail_v1('<job-id>');
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: job + courses/genders/stages/eligibility/documents. Caveat: Signature documented; output shape is JSON text.

### Eligibility marks (`QE-04`)

```sql
SELECT level, criteria
FROM public.jobeligibilities
WHERE sysjobuuid = '<job-id>'
ORDER BY level;
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: level/criteria rows. Caveat: criteria units differ by value.

## Caveats

- Very wide text rows (353 MB for 1,192 rows).

**PII/sensitivity:** none.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.jobeligibilitycourses')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
