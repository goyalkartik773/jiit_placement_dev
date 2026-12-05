# `public.offers_rockwell_20261020_bak`

> **Object ID:** `TBL-public-offers_rockwell_20261020_bak` | **Domain:** `test_and_backup` | **Entity:** Pre-fix offer snapshot  
> **Verification:** VERIFIED (schema) | **Snapshot:** 1 rows / 16 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.offers_rockwell_20261020_bak')`

## Purpose

No documented purpose.

## Business entity and domain

This table represents **Pre-fix offer snapshot** in the **test_and_backup** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | character varying(32) | yes | — | Surrogate primary identifier for a pre-fix offer snapshot row. | DOCUMENTED |
| 2 | `email_id` | character varying(32) | yes | — | Foreign/technical identifier linking this pre-fix offer snapshot row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 3 | `company_id` | character varying(32) | yes | — | Foreign/technical identifier linking this pre-fix offer snapshot row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 4 | `role` | text | yes | — | Attribute `role` of a pre-fix offer snapshot. The source documents the name/type but not a separate business definition; treat it as role and verify before use. | UNKNOWN |
| 5 | `employment_type` | character varying(64) | yes | — | Attribute `employment_type` of a pre-fix offer snapshot. The source documents the name/type but not a separate business definition; treat it as employment type and verify before use. | UNKNOWN |
| 6 | `duration` | text | yes | — | Attribute `duration` of a pre-fix offer snapshot. The source documents the name/type but not a separate business definition; treat it as duration and verify before use. | UNKNOWN |
| 7 | `stipend` | numeric | yes | — | Numeric amount/package field for the pre-fix offer snapshot; confirm the unit/basis from the table notes before comparing. | DOCUMENTED |
| 8 | `ctc_total` | numeric | yes | — | Numeric amount/package field for the pre-fix offer snapshot; confirm the unit/basis from the table notes before comparing. | DOCUMENTED |
| 9 | `ctc_raw` | text | yes | — | Numeric amount/package field for the pre-fix offer snapshot; confirm the unit/basis from the table notes before comparing. | DOCUMENTED |
| 10 | `ctc_basis` | character varying(16) | yes | — | Numeric amount/package field for the pre-fix offer snapshot; confirm the unit/basis from the table notes before comparing. | DOCUMENTED |
| 11 | `location` | text | yes | — | Attribute `location` of a pre-fix offer snapshot. The source documents the name/type but not a separate business definition; treat it as location and verify before use. | UNKNOWN |
| 12 | `deadline` | date | yes | — | Deadline/date by which the pre-fix offer snapshot action must happen. | DOCUMENTED |
| 13 | `evidence` | text | yes | — | Attribute `evidence` of a pre-fix offer snapshot. The source documents the name/type but not a separate business definition; treat it as evidence and verify before use. | UNKNOWN |
| 14 | `confidence` | double precision | yes | — | Extraction/classification confidence for the pre-fix offer snapshot. | DOCUMENTED |
| 15 | `method` | character varying(32) | yes | — | Extraction/detection method label for the pre-fix offer snapshot; vocabulary not documented. | INFERRED |
| 16 | `created_at` | timestamp with time zone | yes | — | Creation timestamp for the pre-fix offer snapshot row (UTC where documented). | DOCUMENTED |

### Column constraints and notes

- **`id`** — character varying(32); NULL
- **`email_id`** — character varying(32); NULL
- **`company_id`** — character varying(32); NULL
- **`role`** — text; NULL
- **`employment_type`** — character varying(64); NULL
- **`duration`** — text; NULL
- **`stipend`** — numeric; NULL
- **`ctc_total`** — numeric; NULL
- **`ctc_raw`** — text; NULL
- **`ctc_basis`** — character varying(16); NULL
- **`location`** — text; NULL
- **`deadline`** — date; NULL
- **`evidence`** — text; NULL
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
- Audit a one-row pre-fix snapshot.

**Cannot answer independently:**
- Answer current questions.

**Useful filters:** `company_id`, `role`

**Useful aggregations:** `COUNT(*)`

**Relevant joins:** none documented.

## SQL examples

```sql
SELECT * FROM public.offers_rockwell_20261020_bak LIMIT 25;
```

**Status:** SCHEMA-DERIVED CATALOG INSPECTION — **NOT_EXECUTED**. This is not a business answer; it only shows the object's shape.

## Caveats

- No documented purpose beyond a pre-fix snapshot; no PK/FK.

**PII/sensitivity:** low.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.offers_rockwell_20261020_bak')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
