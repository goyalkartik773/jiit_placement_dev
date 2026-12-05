# `public.offer_students`

> **Object ID:** `TBL-public-offer_students` | **Domain:** `placements` | **Entity:** Student named in an offer  
> **Verification:** VERIFIED (schema) | **Snapshot:** 647 rows / 360 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.offer_students')`

## Purpose

Student-level offer membership extracted from email (roll, student, company, role, CTC, branch/campus). This is the INPUT of fn_api_sync_offer_students_v2, which projects it into job_placed_students.

## Business entity and domain

This table represents **Student named in an offer** in the **placements** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | character varying(32) | no | — | Surrogate primary identifier for a student named in an offer row. | DOCUMENTED |
| 2 | `offer_id` | character varying(32) | no | — | The offer batch this student belongs to. FK to offers(id) ON DELETE CASCADE. | DOCUMENTED |
| 3 | `roll_no` | character varying(64) | yes | — | Roll/enrollment identifier of the student named in the offer. Student identity is text; no student master table exists. | DOCUMENTED |
| 4 | `name` | text | yes | — | Student name as extracted from the offer mail. | DOCUMENTED |
| 5 | `branch` | text | yes | — | Branch recorded for the student in the offer row. | DOCUMENTED |
| 6 | `program` | text | yes | — | Degree/program recorded for the student (B.Tech/M.Tech etc.). | DOCUMENTED |
| 7 | `college` | text | yes | — | College/campus string recorded for the student. | DOCUMENTED |
| 8 | `email` | character varying(320) | yes | — | Student email as extracted, if present. | DOCUMENTED |
| 9 | `role` | text | yes | — | `role` is named in the documented purpose of this student named in an offer. | DOCUMENTED |
| 10 | `status_raw` | text | yes | — | Original status text for the student in the offer (for example selected/provisional); not normalised. | DOCUMENTED |
| 11 | `created_at` | timestamp with time zone | no | — | Creation timestamp for the student named in an offer row (UTC where documented). | DOCUMENTED |

### Column constraints and notes

- **`id`** — character varying(32); NOT NULL; PRIMARY KEY: pk_offer_students - PRIMARY KEY (id)
- **`offer_id`** — character varying(32); NOT NULL; FOREIGN KEY: fk_offer_students_offer_id_offers - FOREIGN KEY (offer_id) REFERENCES offers(id) ON DELETE CASCADE
- **`roll_no`** — character varying(64); Nullable; logical join to student_branch_campus.roll_no.
- **`name`** — text; Nullable; PII.
- **`branch`** — text; NULL
- **`program`** — text; NULL
- **`college`** — text; NULL
- **`email`** — character varying(320); Nullable; PII.
- **`role`** — text; NULL
- **`status_raw`** — text; NULL
- **`created_at`** — timestamp with time zone; NOT NULL

## Keys and indexes

- FOREIGN KEY: `fk_offer_students_offer_id_offers` — `FOREIGN KEY (offer_id) REFERENCES offers(id) ON DELETE CASCADE`
- PRIMARY KEY: `pk_offer_students` — `PRIMARY KEY (id)`

**Indexes:**

- `ix_offer_students_offer_id`
- `ix_offer_students_roll_no`

## Relationships

### Physically enforced

- **fk_offer_students_offer_id_offers** — `public.offer_students(offer_id)` → `public.offers(id)`; ON DELETE CASCADE (`FK-08`).

### Logical / inferred

- **IR-12** — `public.student_branch_campus.roll_no` ↔ `public.offer_students.roll_no` via `roll_no = roll_no`; confidence HIGH. 

## Query capabilities

**Can answer:**
- List students named in an offer.
- Resolve roll/name/branch for offer rows.
- Serve as input to the v2 placement projection.

**Cannot answer independently:**
- Prove a mapping exists; use job_placed_students.
- Guarantee uniqueness (no unique constraint).

**Useful filters:** `offer_id`, `roll_no`, `branch`, `program`, `college`, `email`

**Useful aggregations:** `COUNT(*)`, `COUNT(DISTINCT roll_no)`

**Relevant joins:** offers.id = offer_students.offer_id (FK CASCADE); student_branch_campus.roll_no (logical)

## Natural-language questions

- Show roll 99XXXXXXXX.
- Is this student placed?
- What is the CSE placement percentage?
- Branch-wise median package?
- Refresh placements.
- Run the offer sync.

## SQL examples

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

- This is offer evidence/input, not the public placement mapping.

**PII/sensitivity:** high.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.offer_students')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
