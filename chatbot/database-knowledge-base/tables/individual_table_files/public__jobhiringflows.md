# `public.jobhiringflows`

> **Object ID:** `TBL-public-jobhiringflows` | **Domain:** `jobs_catalogue` | **Entity:** Hiring stage  
> **Verification:** VERIFIED (schema) | **Snapshot:** 726 rows / 212 MB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.jobhiringflows')`

## Purpose

Ordered hiring stages per job (sequence + stage name); 726 rows / 212 MB.

## Business entity and domain

This table represents **Hiring stage** in the **jobs_catalogue** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | text | no | — | Surrogate primary identifier for a hiring stage row. | DOCUMENTED |
| 2 | `sysjobuuid` | text | no | — | UUID-style external/technical identifier for this hiring stage. | DOCUMENTED |
| 3 | `sequence` | text | no | — | Ordering/sequence value for the hiring stage. | DOCUMENTED |
| 4 | `stagename` | text | no | — | Name attribute of the hiring stage. | DOCUMENTED |
| 5 | `status` | text | no | — | State/status field for the hiring stage; exact value vocabulary is not documented unless stated in the table notes. | INFERRED |
| 6 | `posteddatetime` | timestamp with time zone | no | — | Publication timestamp for the hiring stage (UTC where documented). | DOCUMENTED |
| 7 | `updateddatetime` | timestamp with time zone | yes | — | Date/time value for the hiring stage (UTC where documented). | DOCUMENTED |

### Column constraints and notes

- **`id`** — text; NOT NULL; PRIMARY KEY: PK_JobHiringFlows - PRIMARY KEY (id)
- **`sysjobuuid`** — text; NOT NULL
- **`sequence`** — text; NOT NULL
- **`stagename`** — text; NOT NULL
- **`status`** — text; NOT NULL
- **`posteddatetime`** — timestamp with time zone; NOT NULL
- **`updateddatetime`** — timestamp with time zone; NULL

## Keys and indexes

- PRIMARY KEY: `PK_JobHiringFlows` — `PRIMARY KEY (id)`

**Indexes:**

- `IX_JobHiringFlows_SysJobUuid`

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- **IR-05** — `public.jobs.id` ↔ `public.jobhiringflows.sysjobuuid` via `jobs.id = jobhiringflows.sysjobuuid`; confidence HIGH. 

## Query capabilities

**Can answer:**
- Show the ordered hiring process for a job.

**Cannot answer independently:**
- Show per-student progress through stages; use shortlist/placement events.

**Useful filters:** `sysjobuuid`, `sequence`

**Useful aggregations:** `COUNT(*)`, `min(sequence)`, `max(sequence)`

**Relevant joins:** jobs.id = jobhiringflows.sysjobuuid (logical, no FK)

## Natural-language questions

- What is the package/deadline for this job?
- Show the job description.
- What is Amazon's hiring process?
- How many rounds?

## SQL examples

### Job detail via API function (`QE-02`)

```sql
SELECT * FROM public.fn_api_select_jobdetail_v1('<job-id>');
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: job + courses/genders/stages/eligibility/documents. Caveat: Signature documented; output shape is JSON text.

### Hiring stages (`QE-18`)

```sql
SELECT sequence, stagename
FROM public.jobhiringflows
WHERE sysjobuuid = '<job-id>'
ORDER BY sequence::int;
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: stage rows. Caveat: sequence is text; cast is required.

## Caveats

- 212 MB for 726 rows; sequence is text, so cast for numeric ordering.

**PII/sensitivity:** none.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.jobhiringflows')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
