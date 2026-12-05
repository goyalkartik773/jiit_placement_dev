# `public.jobgenders`

> **Object ID:** `TBL-public-jobgenders` | **Domain:** `eligibility` | **Entity:** Gender rule for a job  
> **Verification:** VERIFIED (schema) | **Snapshot:** 432 rows / 120 MB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.jobgenders')`

## Purpose

Gender rule per job (large table, 432 rows / 120 MB).

## Business entity and domain

This table represents **Gender rule for a job** in the **eligibility** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | text | no | — | Surrogate primary identifier for a gender rule for a job row. | DOCUMENTED |
| 2 | `sysjobuuid` | text | no | — | UUID-style external/technical identifier for this gender rule for a job. | DOCUMENTED |
| 3 | `gender` | text | no | — | Gender rule recorded for the job. Only applies where a row exists; absence does not prove there is no restriction. | DOCUMENTED |
| 4 | `status` | text | no | — | State/status field for the gender rule for a job; exact value vocabulary is not documented unless stated in the table notes. | INFERRED |
| 5 | `posteddatetime` | timestamp with time zone | no | — | Publication timestamp for the gender rule for a job (UTC where documented). | DOCUMENTED |
| 6 | `updateddatetime` | timestamp with time zone | yes | — | Date/time value for the gender rule for a job (UTC where documented). | DOCUMENTED |

### Column constraints and notes

- **`id`** — text; NOT NULL; PRIMARY KEY: PK_JobGenders - PRIMARY KEY (id)
- **`sysjobuuid`** — text; NOT NULL
- **`gender`** — NOT NULL text; vocabulary not enumerated.
- **`status`** — text; NOT NULL
- **`posteddatetime`** — timestamp with time zone; NOT NULL
- **`updateddatetime`** — timestamp with time zone; NULL

## Keys and indexes

- PRIMARY KEY: `PK_JobGenders` — `PRIMARY KEY (id)`

**Indexes:**

- `IX_JobGenders_SysJobUuid`

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- **IR-04** — `public.jobs.id` ↔ `public.jobgenders.sysjobuuid` via `jobs.id = jobgenders.sysjobuuid`; confidence HIGH. 

## Query capabilities

**Can answer:**
- Check recorded gender restrictions.
- List jobs with a gender rule.

**Cannot answer independently:**
- Assume a rule where no row exists.

**Useful filters:** `sysjobuuid`, `gender`

**Useful aggregations:** `COUNT(*)`

**Relevant joins:** jobs.id = jobgenders.sysjobuuid (logical, no FK)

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

- 120 MB for 432 rows; wide text payloads.

**PII/sensitivity:** none.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.jobgenders')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
