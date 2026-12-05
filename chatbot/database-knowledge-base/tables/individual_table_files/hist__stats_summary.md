# `hist.stats_summary`

> **Object ID:** `TBL-hist-stats_summary` | **Domain:** `historical_archive` | **Entity:** Precomputed season headline  
> **Verification:** VERIFIED (schema) | **Snapshot:** 1 rows / 32 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'hist.stats_summary')`

## Purpose

Precomputed season headline statistics (one row per season).

## Business entity and domain

This table represents **Precomputed season headline** in the **historical_archive** domain. It is an archive table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `season_id` | text | no | — | Foreign/technical identifier linking this precomputed season headline row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 2 | `placed` | integer | yes | — | Headline placed count for the archived season. | DOCUMENTED |
| 3 | `batch_total` | integer | yes | — | Count/aggregate value for the precomputed season headline. | DOCUMENTED |
| 4 | `pct` | numeric | yes | — | Headline placement percentage for the archived season. | DOCUMENTED |
| 5 | `avg_package` | numeric | yes | — | Numeric amount/package field for the precomputed season headline; confirm the unit/basis from the table notes before comparing. | DOCUMENTED |
| 6 | `median_package` | numeric | yes | — | Numeric amount/package field for the precomputed season headline; confirm the unit/basis from the table notes before comparing. | DOCUMENTED |
| 7 | `highest_package` | numeric | yes | — | Numeric amount/package field for the precomputed season headline; confirm the unit/basis from the table notes before comparing. | DOCUMENTED |
| 8 | `total_offers` | integer | yes | — | Count/aggregate value for the precomputed season headline. | DOCUMENTED |
| 9 | `unique_students` | integer | yes | — | Attribute `unique_students` of a precomputed season headline. The source documents the name/type but not a separate business definition; treat it as unique students and verify before use. | UNKNOWN |
| 10 | `companies_total` | integer | yes | — | Count/aggregate value for the precomputed season headline. | DOCUMENTED |
| 11 | `companies_with_data` | integer | yes | — | Attribute `companies_with_data` of a precomputed season headline. The source documents the name/type but not a separate business definition; treat it as companies with data and verify before use. | UNKNOWN |
| 12 | `campus_likely_offers` | integer | yes | — | Count/aggregate value for the precomputed season headline. | DOCUMENTED |
| 13 | `campus_pct` | numeric | yes | — | Attribute `campus_pct` of a precomputed season headline. The source documents the name/type but not a separate business definition; treat it as campus pct and verify before use. | UNKNOWN |
| 14 | `raw_json` | text | yes | — | JSON/structured payload for the precomputed season headline; element schema is not documented unless stated. | INFERRED |

### Column constraints and notes

- **`season_id`** — text; NOT NULL; PRIMARY KEY: stats_summary_pkey - PRIMARY KEY (season_id)
- **`placed`** — integer; NULL
- **`batch_total`** — integer; NULL
- **`pct`** — numeric; NULL
- **`avg_package`** — numeric; NULL
- **`median_package`** — numeric; NULL
- **`highest_package`** — numeric; NULL
- **`total_offers`** — integer; NULL
- **`unique_students`** — integer; NULL
- **`companies_total`** — integer; NULL
- **`companies_with_data`** — integer; NULL
- **`campus_likely_offers`** — integer; NULL
- **`campus_pct`** — numeric; NULL
- **`raw_json`** — text; NULL

## Keys and indexes

- PRIMARY KEY: `stats_summary_pkey` — `PRIMARY KEY (season_id)`

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- None documented beyond the enforced FKs.

## Query capabilities

**Can answer:**
- Read 2025-26 headline stats.

**Cannot answer independently:**
- Guarantee freshness; static snapshot.

**Useful filters:** `season_id`

**Useful aggregations:** `max(placed)`, `max(avg_package)`

**Relevant joins:** hist.seasons.season_id (logical)

## Natural-language questions

- What happened in 2025-26?
- Last season's placement stats?
- 2025-26 CSE stats?
- Last season's median package?
- Compare this season with last season.

## SQL examples

### Archive overview (`QE-19`)

```sql
SELECT * FROM public.fn_hist_overview_v1('202526');
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: headline JSON. Caveat: Archive only; never union with public.

### Archive branch stats (`QE-22`)

```sql
SELECT branch, offers, placed, median
FROM hist.stats_branches
WHERE season_id = '202526'
ORDER BY placed DESC;
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: branch rows. Caveat: Precomputed snapshot.

## Caveats

- One row per season; raw_json may contain extra fields.

**PII/sensitivity:** none.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'hist.stats_summary')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
