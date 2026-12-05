# `public.offer_students_rockwell_20261020_bak`

> **Object ID:** `TBL-public-offer_students_rockwell_20261020_bak` | **Domain:** `test_and_backup` | **Entity:** Pre-fix offer-student snapshot  
> **Verification:** VERIFIED (schema) | **Snapshot:** 2 rows / 16 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.offer_students_rockwell_20261020_bak')`

## Purpose

No documented purpose.

## Business entity and domain

This table represents **Pre-fix offer-student snapshot** in the **test_and_backup** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | character varying(32) | yes | — | Surrogate primary identifier for a pre-fix offer-student snapshot row. | DOCUMENTED |
| 2 | `offer_id` | character varying(32) | yes | — | Foreign/technical identifier linking this pre-fix offer-student snapshot row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 3 | `roll_no` | character varying(64) | yes | — | Student roll/enrollment identifier. | DOCUMENTED |
| 4 | `name` | text | yes | — | Name attribute of the pre-fix offer-student snapshot. | DOCUMENTED |
| 5 | `branch` | text | yes | — | Academic attribute associated with the pre-fix offer-student snapshot. | DOCUMENTED |
| 6 | `program` | text | yes | — | Academic attribute associated with the pre-fix offer-student snapshot. | DOCUMENTED |
| 7 | `college` | text | yes | — | Academic attribute associated with the pre-fix offer-student snapshot. | DOCUMENTED |
| 8 | `email` | character varying(320) | yes | — | Email address/contact field for the pre-fix offer-student snapshot; may contain PII. | DOCUMENTED |
| 9 | `role` | text | yes | — | Attribute `role` of a pre-fix offer-student snapshot. The source documents the name/type but not a separate business definition; treat it as role and verify before use. | UNKNOWN |
| 10 | `status_raw` | text | yes | — | Attribute `status_raw` of a pre-fix offer-student snapshot. The source documents the name/type but not a separate business definition; treat it as status raw and verify before use. | UNKNOWN |
| 11 | `created_at` | timestamp with time zone | yes | — | Creation timestamp for the pre-fix offer-student snapshot row (UTC where documented). | DOCUMENTED |

### Column constraints and notes

- **`id`** — character varying(32); NULL
- **`offer_id`** — character varying(32); NULL
- **`roll_no`** — character varying(64); NULL
- **`name`** — text; NULL
- **`branch`** — text; NULL
- **`program`** — text; NULL
- **`college`** — text; NULL
- **`email`** — character varying(320); NULL
- **`role`** — text; NULL
- **`status_raw`** — text; NULL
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

**Useful filters:** `offer_id`, `roll_no`

**Useful aggregations:** `COUNT(*)`

**Relevant joins:** none documented.

## SQL examples

```sql
SELECT * FROM public.offer_students_rockwell_20261020_bak LIMIT 25;
```

**Status:** SCHEMA-DERIVED CATALOG INSPECTION — **NOT_EXECUTED**. This is not a business answer; it only shows the object's shape.

## Caveats

- No documented purpose beyond a pre-fix snapshot; no PK/FK.

**PII/sensitivity:** high.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.offer_students_rockwell_20261020_bak')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
