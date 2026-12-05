# `public.shortlist_events`

> **Object ID:** `TBL-public-shortlist_events` | **Domain:** `student_events` | **Entity:** Shortlist/rejection event  
> **Verification:** VERIFIED (schema) | **Snapshot:** 249 rows / 208 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.shortlist_events')`

## Purpose

Shortlist/rejection event per email+company with stage, interview dates, selection process and confidence.

## Business entity and domain

This table represents **Shortlist/rejection event** in the **student_events** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | character varying(32) | no | — | Surrogate primary identifier for a shortlist/rejection event row. | DOCUMENTED |
| 2 | `email_id` | character varying(32) | no | — | Email that announced the shortlist/rejection event. FK CASCADE. | DOCUMENTED |
| 3 | `company_id` | character varying(32) | yes | — | Company associated with the event. FK SET NULL. | DOCUMENTED |
| 4 | `stage` | character varying(64) | no | — | Normalised shortlist stage label. Exact vocabulary is not documented. | DOCUMENTED |
| 5 | `stage_raw` | text | yes | — | Original stage text from the mail. | DOCUMENTED |
| 6 | `venue` | text | yes | — | Venue for the interview/event, where recorded. | DOCUMENTED |
| 7 | `reporting_at` | timestamp with time zone | yes | — | Reporting date/time for the event. | DOCUMENTED |
| 8 | `selection_process` | json | no | — | JSON describing the selection process/steps. Element schema not documented. | DOCUMENTED |
| 9 | `interview_dates` | json | no | — | JSON array/object of interview dates. Element schema not documented. | DOCUMENTED |
| 10 | `deadline` | date | yes | — | Deadline/date by which the shortlist/rejection event action must happen. | DOCUMENTED |
| 11 | `evidence` | text | yes | — | Attribute `evidence` of a shortlist/rejection event. The source documents the name/type but not a separate business definition; treat it as evidence and verify before use. | UNKNOWN |
| 12 | `confidence` | double precision | no | — | Extraction/classification confidence for the shortlist/rejection event. | DOCUMENTED |
| 13 | `method` | character varying(32) | no | — | Extraction/detection method label for the shortlist/rejection event; vocabulary not documented. | INFERRED |
| 14 | `created_at` | timestamp with time zone | no | — | Creation timestamp for the shortlist/rejection event row (UTC where documented). | DOCUMENTED |

### Column constraints and notes

- **`id`** — character varying(32); NOT NULL; PRIMARY KEY: pk_shortlist_events - PRIMARY KEY (id)
- **`email_id`** — character varying(32); NOT NULL; FOREIGN KEY: fk_shortlist_events_email_id_emails - FOREIGN KEY (email_id) REFERENCES emails(id) ON DELETE CASCADE
- **`company_id`** — character varying(32); NULL; FOREIGN KEY: fk_shortlist_events_company_id_companies - FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE SET NULL
- **`stage`** — character varying(64); NOT NULL text.
- **`stage_raw`** — text; NULL
- **`venue`** — text; NULL
- **`reporting_at`** — timestamp with time zone; NULL
- **`selection_process`** — JSON NOT NULL.
- **`interview_dates`** — JSON NOT NULL.
- **`deadline`** — date; NULL
- **`evidence`** — text; NULL
- **`confidence`** — double precision; NOT NULL
- **`method`** — character varying(32); NOT NULL
- **`created_at`** — timestamp with time zone; NOT NULL

## Keys and indexes

- FOREIGN KEY: `fk_shortlist_events_company_id_companies` — `FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE SET NULL`
- FOREIGN KEY: `fk_shortlist_events_email_id_emails` — `FOREIGN KEY (email_id) REFERENCES emails(id) ON DELETE CASCADE`
- PRIMARY KEY: `pk_shortlist_events` — `PRIMARY KEY (id)`

**Indexes:**

- `ix_shortlist_events_company_id`
- `ix_shortlist_events_created_at`
- `ix_shortlist_events_email_id`

## Relationships

### Physically enforced

- **fk_shortlist_events_company_id_companies** — `public.shortlist_events(company_id)` → `public.companies(id)`; ON DELETE SET NULL (`FK-14`).
- **fk_shortlist_events_email_id_emails** — `public.shortlist_events(email_id)` → `public.emails(id)`; ON DELETE CASCADE (`FK-15`).
- **fk_shortlist_students_shortlist_event_id_shortlist_events** — `public.shortlist_students(shortlist_event_id)` → `public.shortlist_events(id)`; ON DELETE CASCADE (`FK-16`).

### Logical / inferred

- None documented beyond the enforced FKs.

## Query capabilities

**Can answer:**
- Show shortlist/rejection announcements by company/email.
- Read stage/venue/interview dates.
- Join to shortlisted students.

**Cannot answer independently:**
- Prove final selection; use placements.

**Useful filters:** `company_id`, `email_id`, `stage`, `deadline`, `reporting_at`

**Useful aggregations:** `COUNT(*)`

**Relevant joins:** emails.id; companies.id; shortlist_students.shortlist_event_id (FK CASCADE)

## Natural-language questions

- Who was shortlisted by Amazon?
- Shortlist for this company?

## SQL examples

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

- No unique key; stage vocabulary not exhaustively documented.

**PII/sensitivity:** low.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.shortlist_events')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
