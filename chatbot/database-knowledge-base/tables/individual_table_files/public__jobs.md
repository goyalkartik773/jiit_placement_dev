# `public.jobs`

> **Object ID:** `TBL-public-jobs` | **Domain:** `jobs_catalogue` | **Entity:** Job posting  
> **Verification:** VERIFIED (schema) | **Snapshot:** 148 rows / 864 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.jobs')`

## Purpose

Live job postings for 2026-27 synced from Superset: 17 columns, unique supersetjobidentifier, package/deadline/location/category and full description.

## Business entity and domain

This table represents **Job posting** in the **jobs_catalogue** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | text | no | — | Primary job identifier. It is the Superset job UUID and is also the value used by child tables in sysjobuuid. | DOCUMENTED |
| 2 | `supersetjobidentifier` | text | no | — | Natural business key supplied by Superset; the idempotent upsert key for the job catalogue. | DOCUMENTED |
| 3 | `company` | text | no | — | Display name of the hiring company for this posting. It is free text; compare to other tables through fn_norm_company_v1. | DOCUMENTED |
| 4 | `jobprofile` | text | no | — | The role or profile being hired for (for example Software Developer). Used for display and role matching. | DOCUMENTED |
| 5 | `placementcategory` | text | no | — | Human-readable placement category for the posting (for example internship/full-time bucket). Exact vocabulary is not enumerated in the docs. | DOCUMENTED |
| 6 | `placementcategorycode` | text | no | — | Short code corresponding to placementcategory; exact code list is not documented. | DOCUMENTED |
| 7 | `content` | text | no | — | The source content/body text of the posting as supplied by Superset (may include formatted text). | DOCUMENTED |
| 8 | `createdat` | timestamp with time zone | yes | — | When the catalogue row was created (UTC). | DOCUMENTED |
| 9 | `deadline` | timestamp with time zone | yes | — | Last date/time to apply. The site treats a job as open only when status is Active and this deadline is in the future. | DOCUMENTED |
| 10 | `location` | text | no | — | Work location(s) as recorded for the posting. | DOCUMENTED |
| 11 | `package` | real | no | — | Numeric package for the posting in INR (annual CTC). Divide by 100000 for LPA. It is not the same field as an offer's CTC total in rupees. | DOCUMENTED |
| 12 | `packageinfo` | text | no | — | Unstructured package description when a numeric package is missing or additional detail exists. Read functions suppress it when a CTC exists to avoid double-reporting. | DOCUMENTED |
| 13 | `jobdescription` | text | no | — | Full textual job description used by the job detail page and chatbot job-facts answers. | DOCUMENTED |
| 14 | `placementtype` | text | no | — | Placement type label for the posting (for example on-campus/off-campus); exact vocabulary is not enumerated. | DOCUMENTED |
| 15 | `status` | text | no | — | Source status of the posting. 'Active' is the convention used by the public feed and chatbot, but the column has no CHECK constraint. | DOCUMENTED |
| 16 | `posteddatetime` | timestamp with time zone | no | — | When the posting was published upstream (UTC). | DOCUMENTED |
| 17 | `updateddatetime` | timestamp with time zone | yes | — | When the catalogue row was last updated (UTC). | DOCUMENTED |

### Column constraints and notes

- **`id`** — text; NOT NULL; PRIMARY KEY: PK_Jobs - PRIMARY KEY (id)
- **`supersetjobidentifier`** — text; NOT NULL; UNIQUE index; used by fn_api_post_job_v001.; unique secondary index IX_Jobs_SuperSetJobIdentifier (column inferred from the index name)
- **`company`** — NOT NULL text; no FK.
- **`jobprofile`** — text; NOT NULL
- **`placementcategory`** — NOT NULL text; no CHECK.
- **`placementcategorycode`** — text; NOT NULL
- **`content`** — NOT NULL text; can be large.
- **`createdat`** — timestamp with time zone; NULL
- **`deadline`** — timestamp with time zone; Nullable timestamptz. A NULL deadline cannot satisfy the documented open-job rule without a business decision.
- **`location`** — text; NOT NULL
- **`package`** — real, NOT NULL. Unit is INR (annual CTC); divide by 100000 for LPA. Do not compare directly to offers.ctc_total without unit conversion.
- **`packageinfo`** — NOT NULL text; may be the only package evidence.
- **`jobdescription`** — NOT NULL text; can be large.
- **`placementtype`** — text; NOT NULL
- **`status`** — NOT NULL text; no CHECK constraint. Open = status Active AND deadline in future (per chatbot contract).; values: Observed/used: 'Active'; full vocabulary not documented.
- **`posteddatetime`** — timestamp with time zone; NOT NULL
- **`updateddatetime`** — timestamp with time zone; NULL

## Keys and indexes

- PRIMARY KEY: `PK_Jobs` — `PRIMARY KEY (id)`

**Indexes:**

- `IX_Jobs_SuperSetJobIdentifier` — unique

## Relationships

### Physically enforced

- **fk_job_placed_students_jobs** — `public.job_placed_students(job_id)` → `public.jobs(id)`; ON DELETE CASCADE (`FK-07`).

### Logical / inferred

- **IR-01** — `public.jobs.company` ↔ `public.companies.name` via `fn_norm_company_v1(jobs.company) = fn_norm_company_v1(companies.name)`; confidence HIGH. Normalisation can collapse distinct raw names; not a referential guarantee.
- **IR-02** — `public.jobs.id` ↔ `public.jobeligibilities.sysjobuuid` via `jobs.id = jobeligibilities.sysjobuuid`; confidence HIGH. Orphan child rows are possible.
- **IR-03** — `public.jobs.id` ↔ `public.jobeligibilitycourses.sysjobuuid` via `jobs.id = jobeligibilitycourses.sysjobuuid`; confidence HIGH. 
- **IR-04** — `public.jobs.id` ↔ `public.jobgenders.sysjobuuid` via `jobs.id = jobgenders.sysjobuuid`; confidence HIGH. 
- **IR-05** — `public.jobs.id` ↔ `public.jobhiringflows.sysjobuuid` via `jobs.id = jobhiringflows.sysjobuuid`; confidence HIGH. 
- **IR-06** — `public.jobs.id` ↔ `public.jobskills.sysjobuuid` via `jobs.id = jobskills.sysjobuuid`; confidence HIGH. 
- **IR-07** — `public.jobs.id` ↔ `public.jobdocuments.sysjobuuid` via `jobs.id = jobdocuments.sysjobuuid`; confidence HIGH. 
- **IR-15** — `public.job_placed_students.company_name` ↔ `public.jobs.company` via `fn_norm_company_v1(company_name) = fn_norm_company_v1(jobs.company)`; confidence MEDIUM. Company may have multiple jobs; this is a company-level link, not a job link.
- **IR-16** — `public.offers.role` ↔ `public.jobs.jobprofile` via `fn_norm_role_v1 + fn_role_job_score_v1`; confidence MEDIUM. This is a matching heuristic, not a relational join. Never use equality as a substitute.

## Query capabilities

**Can answer:**
- Find hiring companies and roles.
- Filter by package, location, deadline, status.
- Read the job description and package text.
- Join to eligibility/documents.

**Cannot answer independently:**
- Prove a student's application/selection; jobs are catalogue rows.

**Useful filters:** `company`, `status`, `deadline`, `package`, `location`, `placementcategory`, `posteddatetime`

**Useful aggregations:** `COUNT(*)`, `avg(package)`, `min(package)`, `max(package)`, `COUNT(DISTINCT company)`

**Relevant joins:** jobeligibilities/jobeligibilitycourses/jobgenders/jobhiringflows/jobskills/jobdocuments via id=sysjobuuid (logical); job_placed_students.job_id (FK); companies.name via fn_norm_company_v1 (inferred)

## Natural-language questions

- Which companies are hiring?
- Show open jobs.
- What is the package/deadline for this job?
- Show the job description.
- Which jobs pay above 10 LPA?
- Highest package job?
- Jobs in Noida?
- Which jobs close this week?
- Compare eligibility for Amazon and Infosys.
- Which company has the lowest CGPA cutoff?
- How many students did Amazon select?
- How many placements at Infosys?

## SQL examples

### Open jobs (`QE-01`)

```sql
SELECT id, company, jobprofile, package, deadline, location
FROM public.jobs
WHERE status = 'Active' AND deadline >= now()
ORDER BY deadline NULLS LAST;
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: job rows. Caveat: status alone is not 'open'.

### Job detail via API function (`QE-02`)

```sql
SELECT * FROM public.fn_api_select_jobdetail_v1('<job-id>');
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: job + courses/genders/stages/eligibility/documents. Caveat: Signature documented; output shape is JSON text.

### Jobs above 10 LPA (`QE-03`)

```sql
SELECT company, jobprofile, package
FROM public.jobs
WHERE package >= 10
ORDER BY package DESC;
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: job rows. Caveat: package is LPA; packageinfo-only jobs are excluded.

## Caveats

- package is real and documented as LPA for postings; packageinfo is unstructured text.
- status has no CHECK; 'Active' is the convention.
- Open requires Active AND a future non-null deadline.

**PII/sensitivity:** none.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.jobs')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
