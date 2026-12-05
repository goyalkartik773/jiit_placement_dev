# `public.job_placed_students`

> **Object ID:** `TBL-public-job_placed_students` | **Domain:** `placements` | **Entity:** Placement mapping (student × job)  
> **Verification:** VERIFIED (schema) | **Snapshot:** 550 rows / 488 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.job_placed_students')`

## Purpose

THE placement mapping that feeds the public UI: one row per (job_id, roll number) with company/role/package and attribution to the offer email. Written only by fn_api_sync_offer_students_v2; deleted by fn_api_delete_all_placed_students_v001.

## Business entity and domain

This table represents **Placement mapping (student × job)** in the **placements** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | text | no | `(gen_random_uuid())::text` | Surrogate primary identifier for a placement mapping (student × job) row. | DOCUMENTED |
| 2 | `job_id` | text | no | — | The job this placement is attributed to. FK to jobs(id) ON DELETE CASCADE. | DOCUMENTED |
| 3 | `student_roll_no` | text | no | — | Roll number of the placed student; part of the unique (job_id, roll) key. | DOCUMENTED |
| 4 | `student_name` | text | yes | — | Denormalised student name for the placement mapping. | DOCUMENTED |
| 5 | `offer_email_id` | text | no | — | The email that supplied the offer evidence. FK to emails(id) ON DELETE CASCADE; deleting the email removes the mapping. | DOCUMENTED |
| 6 | `company_name` | text | yes | — | Company display name stored on the mapping. No company_id; use normalisation for cross-table comparisons. | DOCUMENTED |
| 7 | `placed_at` | timestamp with time zone | no | `now()` | Timestamp when the mapping row was created/updated by the sync; documented as the placement mapping timestamp. Not necessarily the offer-mail date. | DOCUMENTED |

### Column constraints and notes

- **`id`** — text; NOT NULL; DEFAULT (gen_random_uuid())::text; PRIMARY KEY: pk_job_placed_students - PRIMARY KEY (id)
- **`job_id`** — text; NOT NULL; FOREIGN KEY: fk_job_placed_students_jobs - FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE; UNIQUE (job_id, student_roll_no)
- **`student_roll_no`** — text; NOT NULL; UNIQUE(job_id, student_roll_no).; UNIQUE (job_id, student_roll_no)
- **`student_name`** — text; Nullable; PII.
- **`offer_email_id`** — text; NOT NULL; FOREIGN KEY: fk_job_placed_students_emails - FOREIGN KEY (offer_email_id) REFERENCES emails(id) ON DELETE CASCADE
- **`company_name`** — Nullable text; logical link to companies/jobs via normalised name.
- **`placed_at`** — timestamp with time zone; DEFAULT now(); NOT NULL timestamptz; default now(). Use emails.received_at for mail year.

## Keys and indexes

- FOREIGN KEY: `fk_job_placed_students_emails` — `FOREIGN KEY (offer_email_id) REFERENCES emails(id) ON DELETE CASCADE`
- FOREIGN KEY: `fk_job_placed_students_jobs` — `FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE`
- PRIMARY KEY: `pk_job_placed_students` — `PRIMARY KEY (id)`
- UNIQUE: `uq_job_placed_students` — `UNIQUE (job_id, student_roll_no)`

**Indexes:**

- `ix_job_placed_students_company_name`
- `ix_job_placed_students_job_id`
- `ix_job_placed_students_offer_email_id`
- `ix_job_placed_students_placed_at`
- `ix_job_placed_students_roll_no`

## Relationships

### Physically enforced

- **fk_job_placed_students_emails** — `public.job_placed_students(offer_email_id)` → `public.emails(id)`; ON DELETE CASCADE (`FK-06`).
- **fk_job_placed_students_jobs** — `public.job_placed_students(job_id)` → `public.jobs(id)`; ON DELETE CASCADE (`FK-07`).

### Logical / inferred

- **IR-11** — `public.student_branch_campus.roll_no` ↔ `public.job_placed_students.student_roll_no` via `roll_no = student_roll_no`; confidence HIGH. Unresolved rolls are absent; use LEFT JOIN.
- **IR-14** — `public.job_placed_students.company_name` ↔ `public.companies.name` via `fn_norm_company_v1(company_name) = fn_norm_company_v1(name)`; confidence HIGH. Text redundancy can drift.
- **IR-15** — `public.job_placed_students.company_name` ↔ `public.jobs.company` via `fn_norm_company_v1(company_name) = fn_norm_company_v1(jobs.company)`; confidence MEDIUM. Company may have multiple jobs; this is a company-level link, not a job link.

## Query capabilities

**Can answer:**
- Count placements per job/company.
- List the roster for a job.
- Attribute a placement to its offer email.
- Compute placement stats with student_branch_campus.

**Cannot answer independently:**
- Prove unique heads by itself; count distinct student_roll_no for that.
- Serve as source data; it is a projection rebuilt by v2 sync.

**Useful filters:** `job_id`, `student_roll_no`, `company_name`, `placed_at`, `offer_email_id`

**Useful aggregations:** `COUNT(*)`, `COUNT(DISTINCT student_roll_no)`, `COUNT(DISTINCT company_name)`

**Relevant joins:** jobs.id; emails.id via offer_email_id; student_branch_campus.roll_no (logical)

## Natural-language questions

- How many students did Amazon select?
- How many placements at Infosys?
- Who was selected by Amazon?
- Show the roster for this company.
- Who is placed in this job?
- How many students for this job?
- Show roll 99XXXXXXXX.
- Is this student placed?
- How many unique students are placed?
- How many students got at least one offer?
- What is the CSE placement percentage?
- Branch-wise median package?

## SQL examples

### Mappings vs unique students for a company (`QE-05`)

```sql
SELECT count(*) AS mappings,
       count(DISTINCT student_roll_no) AS unique_students
FROM public.job_placed_students
WHERE fn_norm_company_v1(company_name) = fn_norm_company_v1('Amazon');
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: two counts. Caveat: Text company normalisation is not a FK.

### Company roster with branch (`QE-06`)

```sql
SELECT p.student_roll_no, p.student_name, s.branch, s.campus, p.placed_at
FROM public.job_placed_students p
LEFT JOIN public.student_branch_campus s ON s.roll_no = p.student_roll_no
WHERE fn_norm_company_v1(p.company_name) = fn_norm_company_v1('Amazon')
ORDER BY p.student_roll_no;
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: student rows. Caveat: LEFT JOIN keeps unresolved rolls.

### Job roster (`QE-07`)

```sql
SELECT student_roll_no, student_name
FROM public.job_placed_students
WHERE job_id = '<job-id>'
ORDER BY student_roll_no;
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: student rows. Caveat: job_id is an FK to jobs.id.

## Caveats

- Unique (job_id, student_roll_no); a student can appear under several jobs.
- The table can shrink; counts are as-of the last sync.
- placed_at is the mapping timestamp, not necessarily the offer date.

**PII/sensitivity:** high (name/roll).

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.job_placed_students')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
