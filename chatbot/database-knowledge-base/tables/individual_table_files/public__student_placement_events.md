# `public.student_placement_events`

> **Object ID:** `TBL-public-student_placement_events` | **Domain:** `student_events` | **Entity:** Normalized per-student event  
> **Verification:** VERIFIED (schema) | **Snapshot:** 26910 rows / 18 MB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.student_placement_events')`

## Purpose

Normalised per-student status events (placed / shortlisted / rejected ...) derived from emails; unique (email_id, roll_no, event_type). Largest live event table.

## Business entity and domain

This table represents **Normalized per-student event** in the **student_events** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | character varying(32) | no | — | Surrogate primary identifier for a normalized per-student event row. | DOCUMENTED |
| 2 | `roll_no` | character varying(64) | yes | — | Student roll/enrollment identifier. | DOCUMENTED |
| 3 | `name` | text | yes | — | Name attribute of the normalized per-student event. | DOCUMENTED |
| 4 | `company_id` | character varying(32) | yes | — | Foreign/technical identifier linking this normalized per-student event row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 5 | `email_id` | character varying(32) | no | — | Foreign/technical identifier linking this normalized per-student event row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 6 | `event_type` | character varying(32) | no | — | Type of per-student event (placed/shortlisted/rejected etc.). Exact vocabulary is not exhaustively documented. | DOCUMENTED |
| 7 | `stage` | text | yes | — | Attribute `stage` of a normalized per-student event. The source documents the name/type but not a separate business definition; treat it as stage and verify before use. | UNKNOWN |
| 8 | `normalized_status` | character varying(32) | no | — | Normalised status derived from the event, used for filtering/aggregation. Exact vocabulary is not exhaustively documented. | DOCUMENTED |
| 9 | `event_date` | date | yes | — | Date associated with the per-student event. | DOCUMENTED |
| 10 | `source_text` | text | yes | — | Attribute `source_text` of a normalized per-student event. The source documents the name/type but not a separate business definition; treat it as source text and verify before use. | UNKNOWN |
| 11 | `confidence` | double precision | no | — | Confidence of the event extraction. | DOCUMENTED |
| 12 | `method` | character varying(32) | no | — | Extraction/detection method label for the normalized per-student event; vocabulary not documented. | INFERRED |
| 13 | `created_at` | timestamp with time zone | no | — | Creation timestamp for the normalized per-student event row (UTC where documented). | DOCUMENTED |

### Column constraints and notes

- **`id`** — character varying(32); NOT NULL; PRIMARY KEY: pk_student_placement_events - PRIMARY KEY (id)
- **`roll_no`** — character varying(64); NULL; UNIQUE (email_id, roll_no, event_type)
- **`name`** — text; NULL
- **`company_id`** — character varying(32); NULL; FOREIGN KEY: fk_student_placement_events_company_id_companies - FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE SET NULL
- **`email_id`** — character varying(32); NOT NULL; FOREIGN KEY: fk_student_placement_events_email_id_emails - FOREIGN KEY (email_id) REFERENCES emails(id) ON DELETE CASCADE; UNIQUE (email_id, roll_no, event_type)
- **`event_type`** — character varying(32); NOT NULL; part of UNIQUE(email_id, roll_no, event_type).; UNIQUE (email_id, roll_no, event_type)
- **`stage`** — text; NULL
- **`normalized_status`** — character varying(32); NOT NULL text.
- **`event_date`** — Nullable date.
- **`source_text`** — text; NULL
- **`confidence`** — double precision; NOT NULL double.
- **`method`** — character varying(32); NOT NULL
- **`created_at`** — timestamp with time zone; NOT NULL

## Keys and indexes

- FOREIGN KEY: `fk_student_placement_events_company_id_companies` — `FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE SET NULL`
- FOREIGN KEY: `fk_student_placement_events_email_id_emails` — `FOREIGN KEY (email_id) REFERENCES emails(id) ON DELETE CASCADE`
- PRIMARY KEY: `pk_student_placement_events` — `PRIMARY KEY (id)`
- UNIQUE: `uq_student_placement_events_email` — `UNIQUE (email_id, roll_no, event_type)`

**Indexes:**

- `ix_student_placement_events_company_id`
- `ix_student_placement_events_created_at`
- `ix_student_placement_events_email_id`
- `ix_student_placement_events_event_type`
- `ix_student_placement_events_normalized_status`
- `ix_student_placement_events_roll_no`

## Relationships

### Physically enforced

- **fk_student_placement_events_company_id_companies** — `public.student_placement_events(company_id)` → `public.companies(id)`; ON DELETE SET NULL (`FK-17`).
- **fk_student_placement_events_email_id_emails** — `public.student_placement_events(email_id)` → `public.emails(id)`; ON DELETE CASCADE (`FK-18`).

### Logical / inferred

- None documented beyond the enforced FKs.

## Query capabilities

**Can answer:**
- Track placed/shortlisted/rejected events per student.
- Filter by event_type/status/date.
- Count events by company/student.

**Cannot answer independently:**
- Prove an application workflow; only mail-derived outcomes exist.

**Useful filters:** `roll_no`, `company_id`, `email_id`, `event_type`, `normalized_status`, `event_date`

**Useful aggregations:** `COUNT(*)`, `COUNT(DISTINCT roll_no)`, `COUNT(*) FILTER (WHERE normalized_status=...)`

**Relevant joins:** emails.id; companies.id

## Natural-language questions

- Was this student rejected or selected?
- Show this student's events.
- Why was I rejected?

## SQL examples

### Student events (`QE-15`)

```sql
SELECT event_type, normalized_status, event_date
FROM public.student_placement_events
WHERE roll_no = '99XXXXXXXX'
ORDER BY event_date;
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: event rows. Caveat: Vocabulary not exhaustive.

## Caveats

- Unique (email_id, roll_no, event_type); event_type/status vocabularies not exhaustively documented.

**PII/sensitivity:** high.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.student_placement_events')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
