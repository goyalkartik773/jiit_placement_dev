# `public.__EFMigrationsHistory`

> **Object ID:** `TBL-public-_EFMigrationsHistory` | **Domain:** `ingestion_operations` | **Entity:** EF Core migration ledger  
> **Verification:** VERIFIED (schema) | **Snapshot:** 1 rows / 24 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.__EFMigrationsHistory')`

## Purpose

EF Core migration ledger from the pre-function data layer. The current application never reads it (the .NET data access is raw SQL over functions).

## Business entity and domain

This table represents **EF Core migration ledger** in the **ingestion_operations** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `MigrationId` | character varying(150) | no | — | Attribute `MigrationId` of a ef core migration ledger. The source documents the name/type but not a separate business definition; treat it as migration id and verify before use. | UNKNOWN |
| 2 | `ProductVersion` | character varying(32) | no | — | Attribute `ProductVersion` of a ef core migration ledger. The source documents the name/type but not a separate business definition; treat it as product version and verify before use. | UNKNOWN |

### Column constraints and notes

- **`MigrationId`** — character varying(150); NOT NULL; PRIMARY KEY: PK___EFMigrationsHistory - PRIMARY KEY ("MigrationId")
- **`ProductVersion`** — character varying(32); NOT NULL

## Keys and indexes

- PRIMARY KEY: `PK___EFMigrationsHistory` — `PRIMARY KEY ("MigrationId")`

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- None documented beyond the enforced FKs.

## Query capabilities

**Can answer:**
- Identify the last EF Core migration stamp.
- Confirm that the application does not use EF for data access.

**Cannot answer independently:**
- Answer any business question.

**Useful filters:** `MigrationId`

**Useful aggregations:** `COUNT(*)`

**Relevant joins:** none documented.

## SQL examples

```sql
SELECT * FROM public.__EFMigrationsHistory LIMIT 25;
```

**Status:** SCHEMA-DERIVED CATALOG INSPECTION — **NOT_EXECUTED**. This is not a business answer; it only shows the object's shape.

## Caveats

- Legacy migration artifact; not read by the current application.

**PII/sensitivity:** none.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.__EFMigrationsHistory')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
