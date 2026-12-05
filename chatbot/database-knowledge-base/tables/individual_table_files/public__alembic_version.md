# `public.alembic_version`

> **Object ID:** `TBL-public-alembic_version` | **Domain:** `ingestion_operations` | **Entity:** Alembic revision stamp  
> **Verification:** VERIFIED (schema) | **Snapshot:** 1 rows / 24 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.alembic_version')`

## Purpose

Alembic revision stamp of the Python placement pipeline. Single row, not read by the API.

## Business entity and domain

This table represents **Alembic revision stamp** in the **ingestion_operations** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `version_num` | character varying(32) | no | — | Attribute `version_num` of a alembic revision stamp. The source documents the name/type but not a separate business definition; treat it as version num and verify before use. | UNKNOWN |

### Column constraints and notes

- **`version_num`** — character varying(32); NOT NULL; PRIMARY KEY: alembic_version_pkc - PRIMARY KEY (version_num)

## Keys and indexes

- PRIMARY KEY: `alembic_version_pkc` — `PRIMARY KEY (version_num)`

**Indexes:**

- `alembic_version_pkc` — duplicate entry: this is also the primary key index

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- None documented beyond the enforced FKs.

## Query capabilities

**Can answer:**
- Identify the Python pipeline migration stamp.

**Cannot answer independently:**
- Answer business questions.

**Useful filters:** `version_num`

**Useful aggregations:** `COUNT(*)`

**Relevant joins:** none documented.

## SQL examples

```sql
SELECT * FROM public.alembic_version LIMIT 25;
```

**Status:** SCHEMA-DERIVED CATALOG INSPECTION — **NOT_EXECUTED**. This is not a business answer; it only shows the object's shape.

## Caveats

- Single-row legacy artifact.

**PII/sensitivity:** none.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.alembic_version')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
