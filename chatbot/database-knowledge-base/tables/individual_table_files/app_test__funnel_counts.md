# `app_test.funnel_counts`

> **Object ID:** `TBL-app_test-funnel_counts` | **Domain:** `test_and_backup` | **Entity:** Test mirror of funnel_counts  
> **Verification:** DOCUMENTED (mirror parity; types not captured) | **Snapshot:** not captured rows / not captured  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'app_test' schema)`

## Purpose

Pytest scratch table; mirrors public.funnel_counts with 10 columns. Not used in production.

## Business entity and domain

This table represents **Test mirror of funnel_counts** in the **test_and_backup** domain. It is a test or backup artifact.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | not captured (mirror parity) | not captured | not captured | Surrogate primary identifier for a hiring-funnel round count row. Mirror of `public.funnel_counts.id`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 2 | `email_id` | not captured (mirror parity) | not captured | not captured | Foreign/technical identifier linking this hiring-funnel round count row to another entity; the documented relationship determines the target. Mirror of `public.funnel_counts.email_id`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 3 | `company_id` | not captured (mirror parity) | not captured | not captured | Foreign/technical identifier linking this hiring-funnel round count row to another entity; the documented relationship determines the target. Mirror of `public.funnel_counts.company_id`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 4 | `round_name` | not captured (mirror parity) | not captured | not captured | Name attribute of the hiring-funnel round count. Mirror of `public.funnel_counts.round_name`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 5 | `round_order` | not captured (mirror parity) | not captured | not captured | Ordering/sequence value for the hiring-funnel round count. Mirror of `public.funnel_counts.round_order`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 6 | `count` | not captured (mirror parity) | not captured | not captured | Count/aggregate value for the hiring-funnel round count. Mirror of `public.funnel_counts.count`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 7 | `evidence` | not captured (mirror parity) | not captured | not captured | Attribute `evidence` of a hiring-funnel round count. The source documents the name/type but not a separate business definition; treat it as evidence and verify before use. Mirror of `public.funnel_counts.evidence`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | UNKNOWN |
| 8 | `confidence` | not captured (mirror parity) | not captured | not captured | Extraction/classification confidence for the hiring-funnel round count. Mirror of `public.funnel_counts.confidence`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 9 | `method` | not captured (mirror parity) | not captured | not captured | Extraction/detection method label for the hiring-funnel round count; vocabulary not documented. Mirror of `public.funnel_counts.method`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | INFERRED |
| 10 | `created_at` | not captured (mirror parity) | not captured | not captured | Creation timestamp for the hiring-funnel round count row (UTC where documented). Mirror of `public.funnel_counts.created_at`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |

### Column constraints and notes

- **`id`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NOT NULL; PRIMARY KEY: pk_funnel_counts - PRIMARY KEY (id)
- **`email_id`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NOT NULL; FOREIGN KEY: fk_funnel_counts_email_id_emails - FOREIGN KEY (email_id) REFERENCES emails(id) ON DELETE CASCADE
- **`company_id`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NULL; FOREIGN KEY: fk_funnel_counts_company_id_companies - FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE SET NULL
- **`round_name`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NOT NULL
- **`round_order`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> integer; NOT NULL
- **`count`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> integer; NOT NULL
- **`evidence`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`confidence`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> double precision; NOT NULL
- **`method`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NOT NULL
- **`created_at`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> timestamp with time zone; NOT NULL

## Keys and indexes

- No primary key, foreign key or CHECK constraint documented for this table.

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- None documented beyond the enforced FKs.

## Query capabilities

**Can answer:**
- Only test-fixture inspection.

**Cannot answer independently:**
- Answer any production business question.

**Useful filters:** (none — test artifact)

**Useful aggregations:** (none — test artifact)

**Relevant joins:** mirrors public.funnel_counts

## SQL examples

```sql
SELECT * FROM app_test.funnel_counts LIMIT 25;
```

**Status:** SCHEMA-DERIVED CATALOG INSPECTION — **NOT_EXECUTED**. This is not a business answer; it only shows the object's shape.

## Caveats

- Column names/counts verified identical to public; types were not separately captured.
- Never use app_test for production answers.

**PII/sensitivity:** same shape as public; test data only.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'app_test' schema)`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
