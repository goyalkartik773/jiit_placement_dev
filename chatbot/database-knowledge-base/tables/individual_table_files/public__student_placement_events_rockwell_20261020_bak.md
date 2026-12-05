# `public.student_placement_events_rockwell_20261020_bak`

> **Object ID:** `TBL-public-student_placement_events_rockwell_20261020_bak` | **Domain:** `test_and_backup` | **Entity:** Pre-fix placement-event snapshot  
> **Verification:** VERIFIED (schema) | **Snapshot:** 2 rows / 16 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.student_placement_events_rockwell_20261020_bak')`

## Purpose

No documented purpose.

## Business entity and domain

This table represents **Pre-fix placement-event snapshot** in the **test_and_backup** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | character varying(32) | yes | — | Surrogate primary identifier for a pre-fix placement-event snapshot row. | DOCUMENTED |
| 2 | `roll_no` | character varying(64) | yes | — | Student roll/enrollment identifier. | DOCUMENTED |
| 3 | `name` | text | yes | — | Name attribute of the pre-fix placement-event snapshot. | DOCUMENTED |
| 4 | `company_id` | character varying(32) | yes | — | Foreign/technical identifier linking this pre-fix placement-event snapshot row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 5 | `email_id` | character varying(32) | yes | — | Foreign/technical identifier linking this pre-fix placement-event snapshot row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 6 | `event_type` | character varying(32) | yes | — | Attribute `event_type` of a pre-fix placement-event snapshot. The source documents the name/type but not a separate business definition; treat it as event type and verify before use. | UNKNOWN |
| 7 | `stage` | text | yes | — | Attribute `stage` of a pre-fix placement-event snapshot. The source documents the name/type but not a separate business definition; treat it as stage and verify before use. | UNKNOWN |
| 8 | `normalized_status` | character varying(32) | yes | — | State/status field for the pre-fix placement-event snapshot; exact value vocabulary is not documented unless stated in the table notes. | INFERRED |
| 9 | `event_date` | date | yes | — | Date/time value for the pre-fix placement-event snapshot (UTC where documented). | DOCUMENTED |
| 10 | `source_text` | text | yes | — | Attribute `source_text` of a pre-fix placement-event snapshot. The source documents the name/type but not a separate business definition; treat it as source text and verify before use. | UNKNOWN |
| 11 | `confidence` | double precision | yes | — | Extraction/classification confidence for the pre-fix placement-event snapshot. | DOCUMENTED |
| 12 | `method` | character varying(32) | yes | — | Extraction/detection method label for the pre-fix placement-event snapshot; vocabulary not documented. | INFERRED |
| 13 | `created_at` | timestamp with time zone | yes | — | Creation timestamp for the pre-fix placement-event snapshot row (UTC where documented). | DOCUMENTED |

### Column constraints and notes

- **`id`** — character varying(32); NULL
- **`roll_no`** — character varying(64); NULL
- **`name`** — text; NULL
- **`company_id`** — character varying(32); NULL
- **`email_id`** — character varying(32); NULL
- **`event_type`** — character varying(32); NULL
- **`stage`** — text; NULL
- **`normalized_status`** — character varying(32); NULL
- **`event_date`** — date; NULL
- **`source_text`** — text; NULL
- **`confidence`** — double precision; NULL
- **`method`** — character varying(32); NULL
- **`created_at`** — timestamp with time zone; NULL

## Keys and indexes

- No primary key, foreign key or CHECK constraint documented for this table.

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- None documented beyond the enforced FKs.

## Query capabilities

**Can answer:**
- Audit a two-row pre-fix snapshot.

**Cannot answer independently:**
- Answer current questions.

**Useful filters:** `roll_no`, `event_type`

**Useful aggregations:** `COUNT(*)`

**Relevant joins:** none documented.

## SQL examples

```sql
SELECT * FROM public.student_placement_events_rockwell_20261020_bak LIMIT 25;
```

**Status:** SCHEMA-DERIVED CATALOG INSPECTION — **NOT_EXECUTED**. This is not a business answer; it only shows the object's shape.

## Caveats

- No documented purpose beyond a pre-fix snapshot; no PK/FK.

**PII/sensitivity:** high.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.student_placement_events_rockwell_20261020_bak')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
