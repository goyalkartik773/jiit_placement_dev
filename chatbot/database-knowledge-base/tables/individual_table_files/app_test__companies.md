# `app_test.companies`

> **Object ID:** `TBL-app_test-companies` | **Domain:** `test_and_backup` | **Entity:** Test mirror of companies  
> **Verification:** DOCUMENTED (mirror parity; types not captured) | **Snapshot:** not captured rows / not captured  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'app_test' schema)`

## Purpose

Pytest scratch table; mirrors public.companies with 5 columns. Not used in production.

## Business entity and domain

This table represents **Test mirror of companies** in the **test_and_backup** domain. It is a test or backup artifact.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | not captured (mirror parity) | not captured | not captured | Surrogate identifier for a company registry row; referenced by extraction tables through company_id. Mirror of `public.companies.id`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 2 | `name` | not captured (mirror parity) | not captured | not captured | The display name stored for the company. It is unique as raw text and is the name shown by company rollups. Mirror of `public.companies.name`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 3 | `raw_name` | not captured (mirror parity) | not captured | not captured | The original/un-normalised company string captured before display-name cleanup, where recorded. Mirror of `public.companies.raw_name`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 4 | `aliases` | not captured (mirror parity) | not captured | not captured | JSON array/list of alternate names associated with the company. Used to recognise variants; exact element schema is not documented. Mirror of `public.companies.aliases`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 5 | `created_at` | not captured (mirror parity) | not captured | not captured | When the company registry row was created (UTC timestamptz). Mirror of `public.companies.created_at`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |

### Column constraints and notes

- **`id`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> NOT NULL; Primary key; character varying(32).
- **`name`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(255); NOT NULL; UNIQUE index on the raw name. Cross-table identity should use fn_norm_company_v1(name), which can collapse different raw names.; unique secondary index ix_companies_name (column inferred from the index name)
- **`raw_name`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> Nullable free text.
- **`aliases`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> JSON, NOT NULL; element schema not documented.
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

**Relevant joins:** mirrors public.companies

## SQL examples

```sql
SELECT * FROM app_test.companies LIMIT 25;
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
