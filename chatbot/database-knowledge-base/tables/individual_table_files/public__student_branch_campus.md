# `public.student_branch_campus`

> **Object ID:** `TBL-public-student_branch_campus` | **Domain:** `students_analytics` | **Entity:** Roll-to-branch/campus lookup  
> **Verification:** VERIFIED (schema) | **Snapshot:** 2156 rows / 408 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.student_branch_campus')`

## Purpose

Roll-number lookup table giving branch, campus and batch year; rebuilt by fn_refresh_student_branch_campus_v1 and used to attribute placed students.

## Business entity and domain

This table represents **Roll-to-branch/campus lookup** in the **students_analytics** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `roll_no` | text | no | — | Student roll number and primary key of the lookup. Student identity is text; no separate student table. | DOCUMENTED |
| 2 | `student_name` | text | yes | — | Name associated with the roll, where known. | DOCUMENTED |
| 3 | `branch` | text | no | — | Resolved branch used for grouping/statistics. | DOCUMENTED |
| 4 | `branch_extracted` | text | yes | — | Branch string extracted from source evidence before resolution. | DOCUMENTED |
| 5 | `campus` | text | no | — | Resolved campus (for example Sector 62 / Sector 128). | DOCUMENTED |
| 6 | `campus_extracted` | text | yes | — | Campus string extracted from source evidence before resolution. | DOCUMENTED |
| 7 | `batch_year` | integer | yes | — | Graduating/batch year resolved for the roll. | DOCUMENTED |
| 8 | `updated_at` | timestamp with time zone | no | `now()` | When the lookup row was last rebuilt. | DOCUMENTED |

### Column constraints and notes

- **`roll_no`** — text; NOT NULL; PRIMARY KEY.
- **`student_name`** — text; Nullable; PII.
- **`branch`** — NOT NULL text.
- **`branch_extracted`** — text; Nullable.
- **`campus`** — NOT NULL text.
- **`campus_extracted`** — text; Nullable.
- **`batch_year`** — Nullable integer.
- **`updated_at`** — timestamp with time zone; NOT NULL; DEFAULT now()

## Keys and indexes

- PRIMARY KEY: `pk_student_branch_campus` — `PRIMARY KEY (roll_no)`

**Indexes:**

- `ix_student_branch_campus_batch`
- `ix_student_branch_campus_branch`
- `ix_student_branch_campus_campus`

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- **IR-11** — `public.student_branch_campus.roll_no` ↔ `public.job_placed_students.student_roll_no` via `roll_no = student_roll_no`; confidence HIGH. Unresolved rolls are absent; use LEFT JOIN.
- **IR-12** — `public.student_branch_campus.roll_no` ↔ `public.offer_students.roll_no` via `roll_no = roll_no`; confidence HIGH. 
- **IR-13** — `public.student_branch_campus.roll_no` ↔ `public.shortlist_students.roll_no` via `roll_no = roll_no`; confidence MEDIUM. 

## Query capabilities

**Can answer:**
- Resolve branch/campus/batch for a roll.
- Group stats by branch/campus.

**Cannot answer independently:**
- Serve as a complete student master; only observed rolls are present.

**Useful filters:** `roll_no`, `branch`, `campus`, `batch_year`

**Useful aggregations:** `COUNT(*)`, `COUNT(DISTINCT branch)`

**Relevant joins:** job_placed_students.student_roll_no (logical); offer_students.roll_no (logical)

## Natural-language questions

- Who was selected by Amazon?
- Show the roster for this company.
- Who is placed in this job?
- How many students for this job?
- Show roll 99XXXXXXXX.
- Is this student placed?
- What is the CSE placement percentage?
- Branch-wise median package?
- What is the median package?
- Highest package this season?

## SQL examples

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

### Branch placement counts (`QE-09`)

```sql
SELECT s.branch, count(DISTINCT p.student_roll_no) AS placed
FROM public.job_placed_students p
LEFT JOIN public.student_branch_campus s ON s.roll_no = p.student_roll_no
GROUP BY s.branch
ORDER BY placed DESC;
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: branch counts. Caveat: NULL branch groups unresolved rolls.

## Caveats

- Rebuilt by fn_refresh_student_branch_campus_v1; unresolved rolls may be absent.

**PII/sensitivity:** medium (name/roll).

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.student_branch_campus')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
