# `public.shortlist_students`

> **Object ID:** `TBL-public-shortlist_students` | **Domain:** `student_events` | **Entity:** Shortlisted student  
> **Verification:** VERIFIED (schema) | **Snapshot:** 25996 rows / 6808 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.shortlist_students')`

## Purpose

One row per shortlisted student (roll, name, branch, status) belonging to a shortlist_events row (cascade delete).

## Business entity and domain

This table represents **Shortlisted student** in the **student_events** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | character varying(32) | no | — | Surrogate primary identifier for a shortlisted student row. | DOCUMENTED |
| 2 | `shortlist_event_id` | character varying(32) | no | — | Parent shortlist event. FK CASCADE. | DOCUMENTED |
| 3 | `roll_no` | character varying(64) | yes | — | Roll number of the shortlisted student. | DOCUMENTED |
| 4 | `name` | text | yes | — | Name attribute of the shortlisted student. | DOCUMENTED |
| 5 | `branch` | text | yes | — | Academic attribute associated with the shortlisted student. | DOCUMENTED |
| 6 | `program` | text | yes | — | Academic attribute associated with the shortlisted student. | DOCUMENTED |
| 7 | `college` | text | yes | — | Academic attribute associated with the shortlisted student. | DOCUMENTED |
| 8 | `status_raw` | text | yes | — | Original status text for the shortlisted student (selected/rejected/waitlisted etc.); exact vocabulary not documented. | DOCUMENTED |
| 9 | `created_at` | timestamp with time zone | no | — | Creation timestamp for the shortlisted student row (UTC where documented). | DOCUMENTED |

### Column constraints and notes

- **`id`** — character varying(32); NOT NULL; PRIMARY KEY: pk_shortlist_students - PRIMARY KEY (id)
- **`shortlist_event_id`** — character varying(32); NOT NULL; FOREIGN KEY: fk_shortlist_students_shortlist_event_id_shortlist_events - FOREIGN KEY (shortlist_event_id) REFERENCES shortlist_events(id) ON DELETE CASCADE
- **`roll_no`** — character varying(64); Nullable; logical join to offer_students.roll_no.
- **`name`** — text; NULL
- **`branch`** — text; NULL
- **`program`** — text; NULL
- **`college`** — text; NULL
- **`status_raw`** — text; NULL
- **`created_at`** — timestamp with time zone; NOT NULL

## Keys and indexes

- FOREIGN KEY: `fk_shortlist_students_shortlist_event_id_shortlist_events` — `FOREIGN KEY (shortlist_event_id) REFERENCES shortlist_events(id) ON DELETE CASCADE`
- PRIMARY KEY: `pk_shortlist_students` — `PRIMARY KEY (id)`

**Indexes:**

- `ix_shortlist_students_roll_no`
- `ix_shortlist_students_shortlist_event_id`

## Relationships

### Physically enforced

- **fk_shortlist_students_shortlist_event_id_shortlist_events** — `public.shortlist_students(shortlist_event_id)` → `public.shortlist_events(id)`; ON DELETE CASCADE (`FK-16`).

### Logical / inferred

- **IR-13** — `public.student_branch_campus.roll_no` ↔ `public.shortlist_students.roll_no` via `roll_no = roll_no`; confidence MEDIUM. 

## Query capabilities

**Can answer:**
- List students shortlisted for an event.
- Count shortlisted students by branch/company.

**Cannot answer independently:**
- Prove placement or rejection; only the announcement is recorded.

**Useful filters:** `shortlist_event_id`, `roll_no`, `branch`, `college`, `status_raw`

**Useful aggregations:** `COUNT(*)`, `COUNT(DISTINCT roll_no)`

**Relevant joins:** shortlist_events.id; offer_students.roll_no (logical)

## Natural-language questions

- Show shortlist emails.
- Any offer mail from Amazon?
- Show this email notice.
- How many students per round?
- Who was shortlisted by Amazon?
- Shortlist for this company?

## SQL examples

### Canonical offer emails (`QE-13`)

```sql
SELECT subject, sender, received_at, classification
FROM public.emails
WHERE is_canonical = true AND classification = 'offer'
ORDER BY received_at DESC NULLS LAST
LIMIT 20;
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: email rows. Caveat: 'offer' is an observed classification, not an enum.

### Shortlist roster (`QE-14`)

```sql
SELECT e.stage, s.roll_no, s.name, s.branch
FROM public.shortlist_events e
JOIN public.shortlist_students s ON s.shortlist_event_id = e.id
WHERE e.company_id = '<company-id>'
ORDER BY e.stage, s.roll_no;
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: shortlist rows. Caveat: Shortlist ≠ placement.

## Caveats

- No unique key on (event, roll); duplicates are possible.

**PII/sensitivity:** high.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.shortlist_students')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
