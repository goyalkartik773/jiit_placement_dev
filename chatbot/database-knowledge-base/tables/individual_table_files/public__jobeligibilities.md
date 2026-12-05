# `public.jobeligibilities`

> **Object ID:** `TBL-public-jobeligibilities` | **Domain:** `eligibility` | **Entity:** Eligibility mark  
> **Verification:** VERIFIED (schema) | **Snapshot:** 138 rows / 152 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.jobeligibilities')`

## Purpose

Per-job eligibility marks (level + criteria text + status) synced from Superset; input to the eligibility dashboard and chatbot.

## Business entity and domain

This table represents **Eligibility mark** in the **eligibility** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | text | no | — | Surrogate primary identifier for a eligibility mark row. | DOCUMENTED |
| 2 | `sysjobuuid` | text | no | — | Links the eligibility mark to jobs.id (logical, no FK). | UNKNOWN |
| 3 | `level` | text | no | — | The academic level the cutoff applies to (UG, PG, CLASS_X, CLASS_XII). It is not a CGPA label; criteria holds the numeric cutoff. | DOCUMENTED |
| 4 | `criteria` | text | no | — | Numeric cutoff for the level. Unit rule: a value > 10 is a percentage; <= 10 is CGPA on the 10-point scale; 0 means no bar. | DOCUMENTED |
| 5 | `status` | text | no | — | State/status field for the eligibility mark; exact value vocabulary is not documented unless stated in the table notes. | INFERRED |
| 6 | `posteddatetime` | timestamp with time zone | no | — | Publication timestamp for the eligibility mark (UTC where documented). | DOCUMENTED |
| 7 | `updateddatetime` | timestamp with time zone | yes | — | Date/time value for the eligibility mark (UTC where documented). | DOCUMENTED |

### Column constraints and notes

- **`id`** — text; NOT NULL; PRIMARY KEY: PK_JobEligibilities - PRIMARY KEY (id)
- **`sysjobuuid`** — text; NOT NULL
- **`level`** — NOT NULL text.
- **`criteria`** — numeric, NOT NULL. Written from text by fn_api_post_jobeligibility_v001; a non-numeric value can fail the sync. Unit rule from BUSINESS_LOGIC §7.
- **`status`** — text; NOT NULL
- **`posteddatetime`** — timestamp with time zone; NOT NULL
- **`updateddatetime`** — timestamp with time zone; NULL

## Keys and indexes

- PRIMARY KEY: `PK_JobEligibilities` — `PRIMARY KEY (id)`

**Indexes:**

- `IX_JobEligibilities_SysJobUuid`

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- **IR-02** — `public.jobs.id` ↔ `public.jobeligibilities.sysjobuuid` via `jobs.id = jobeligibilities.sysjobuuid`; confidence HIGH. Orphan child rows are possible.

## Query capabilities

**Can answer:**
- List class X/XII/UG cutoffs for a job.
- Evaluate eligibility deterministically.

**Cannot answer independently:**
- Evaluate backlog/graduation-year rules; no such fields exist.

**Useful filters:** `sysjobuuid`, `level`, `criteria`

**Useful aggregations:** `min(criteria)`, `max(criteria)`, `COUNT(*)`

**Relevant joins:** jobs.id = jobeligibilities.sysjobuuid (logical, no FK)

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

- criteria is numeric but written from text; >10 = percentage, <=10 = CGPA, 0 = no bar.

**PII/sensitivity:** none.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.jobeligibilities')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
