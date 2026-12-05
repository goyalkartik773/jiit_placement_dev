# `hist.import_log`

> **Object ID:** `TBL-hist-import_log` | **Domain:** `historical_archive` | **Entity:** Historical import audit  
> **Verification:** VERIFIED (schema) | **Snapshot:** 2 rows / 32 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'hist.import_log')`

## Purpose

Audit log of the historical CSV import: source path, timing, status, per-source counts, inserted/duplicate/validation JSON and error text.

## Business entity and domain

This table represents **Historical import audit** in the **historical_archive** domain. It is an archive table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | bigint | no | `nextval('hist.import_log_id_seq'::regclass)` | Surrogate primary identifier for a historical import audit row. | DOCUMENTED |
| 2 | `season_id` | text | no | — | Foreign/technical identifier linking this historical import audit row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 3 | `source_path` | text | yes | — | `source_path` is named in the documented purpose of this historical import audit. | DOCUMENTED |
| 4 | `started_at` | timestamp with time zone | no | — | Date/time value for the historical import audit (UTC where documented). | DOCUMENTED |
| 5 | `finished_at` | timestamp with time zone | yes | — | Date/time value for the historical import audit (UTC where documented). | DOCUMENTED |
| 6 | `status` | text | no | — | State/status field for the historical import audit; exact value vocabulary is not documented unless stated in the table notes. | INFERRED |
| 7 | `source_counts` | json | yes | — | `source_counts` is named in the documented purpose of this historical import audit. | DOCUMENTED |
| 8 | `inserted` | json | yes | — | `inserted` is named in the documented purpose of this historical import audit. | DOCUMENTED |
| 9 | `duplicates` | json | yes | — | Attribute `duplicates` of a historical import audit. The source documents the name/type but not a separate business definition; treat it as duplicates and verify before use. | UNKNOWN |
| 10 | `validation` | json | yes | — | `validation` is named in the documented purpose of this historical import audit. | DOCUMENTED |
| 11 | `error` | text | yes | — | `error` is named in the documented purpose of this historical import audit. | DOCUMENTED |

### Column constraints and notes

- **`id`** — bigint; NOT NULL; DEFAULT nextval('hist.import_log_id_seq'::regclass); PRIMARY KEY: import_log_pkey - PRIMARY KEY (id)
- **`season_id`** — text; NOT NULL
- **`source_path`** — text; NULL
- **`started_at`** — timestamp with time zone; NOT NULL
- **`finished_at`** — timestamp with time zone; NULL
- **`status`** — text; NOT NULL
- **`source_counts`** — json; NULL
- **`inserted`** — json; NULL
- **`duplicates`** — json; NULL
- **`validation`** — json; NULL
- **`error`** — text; NULL

## Keys and indexes

- PRIMARY KEY: `import_log_pkey` — `PRIMARY KEY (id)`

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- None documented beyond the enforced FKs.

## Query capabilities

**Can answer:**
- Inspect archive import runs and counts.

**Cannot answer independently:**
- Change archive data.

**Useful filters:** `season_id`, `status`, `started_at`

**Useful aggregations:** `COUNT(*)`, `max(finished_at)`

**Relevant joins:** hist.seasons.season_id (logical)

## SQL examples

```sql
SELECT * FROM hist.import_log LIMIT 25;
```

**Status:** SCHEMA-DERIVED CATALOG INSPECTION — **NOT_EXECUTED**. This is not a business answer; it only shows the object's shape.

## Caveats

- Two rows at snapshot; response exposes counts, not PII.

**PII/sensitivity:** source_path/error may reveal paths.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'hist.import_log')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
