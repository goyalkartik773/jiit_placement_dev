# `hist.stats_timeline`

> **Object ID:** `TBL-hist-stats_timeline` | **Domain:** `historical_archive` | **Entity:** Precomputed timeline series  
> **Verification:** VERIFIED (schema) | **Snapshot:** 151 rows / 64 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'hist.stats_timeline')`

## Purpose

Precomputed timeline series (monthly placement counts) for the historical overview.

## Business entity and domain

This table represents **Precomputed timeline series** in the **historical_archive** domain. It is an archive table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `season_id` | text | no | — | Foreign/technical identifier linking this precomputed timeline series row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 2 | `seq` | integer | no | — | Ordering/sequence value for the precomputed timeline series. | DOCUMENTED |
| 3 | `date_label` | text | yes | — | Label for the timeline point (month/day as recorded). | DOCUMENTED |
| 4 | `tstamp` | timestamp with time zone | yes | — | Attribute `tstamp` of a precomputed timeline series. The source documents the name/type but not a separate business definition; treat it as tstamp and verify before use. | UNKNOWN |
| 5 | `unique_students` | integer | yes | — | Attribute `unique_students` of a precomputed timeline series. The source documents the name/type but not a separate business definition; treat it as unique students and verify before use. | UNKNOWN |
| 6 | `total_offers` | integer | yes | — | Count/aggregate value for the precomputed timeline series. | DOCUMENTED |
| 7 | `avg_package` | numeric | yes | — | Numeric amount/package field for the precomputed timeline series; confirm the unit/basis from the table notes before comparing. | DOCUMENTED |
| 8 | `median_package` | numeric | yes | — | Numeric amount/package field for the precomputed timeline series; confirm the unit/basis from the table notes before comparing. | DOCUMENTED |

### Column constraints and notes

- **`season_id`** — text; NOT NULL; PRIMARY KEY: stats_timeline_pkey - PRIMARY KEY (season_id, seq)
- **`seq`** — integer; NOT NULL; PRIMARY KEY: stats_timeline_pkey - PRIMARY KEY (season_id, seq)
- **`date_label`** — text; NULL
- **`tstamp`** — timestamp with time zone; NULL
- **`unique_students`** — integer; NULL
- **`total_offers`** — integer; NULL
- **`avg_package`** — numeric; NULL
- **`median_package`** — numeric; NULL

## Keys and indexes

- PRIMARY KEY: `stats_timeline_pkey` — `PRIMARY KEY (season_id, seq)`

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- None documented beyond the enforced FKs.

## Query capabilities

**Can answer:**
- Read 2025-26 monthly/cumulative series.

**Cannot answer independently:**
- Replace the raw roster for student-level answers.

**Useful filters:** `season_id`, `seq`, `date_label`

**Useful aggregations:** `max(unique_students)`, `max(total_offers)`

**Relevant joins:** hist.seasons.season_id (logical)

## Natural-language questions

- 2025-26 CSE stats?
- Last season's median package?

## SQL examples

### Archive branch stats (`QE-22`)

```sql
SELECT branch, offers, placed, median
FROM hist.stats_branches
WHERE season_id = '202526'
ORDER BY placed DESC;
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: branch rows. Caveat: Precomputed snapshot.

## Caveats

- No FKs; seq is the series order.

**PII/sensitivity:** none.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'hist.stats_timeline')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
