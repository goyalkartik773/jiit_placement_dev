# `hist.stats_branches`

> **Object ID:** `TBL-hist-stats_branches` | **Domain:** `historical_archive` | **Entity:** Precomputed branch stats  
> **Verification:** VERIFIED (schema) | **Snapshot:** 5 rows / 32 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'hist.stats_branches')`

## Purpose

Precomputed per-branch headline statistics used by the historical overview.

## Business entity and domain

This table represents **Precomputed branch stats** in the **historical_archive** domain. It is an archive table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `season_id` | text | no | — | Foreign/technical identifier linking this precomputed branch stats row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 2 | `branch` | text | no | — | Branch name for the precomputed branch statistics. | DOCUMENTED |
| 3 | `offers` | integer | yes | — | Count/aggregate value for the precomputed branch stats. | DOCUMENTED |
| 4 | `placed` | integer | yes | — | Count/aggregate value for the precomputed branch stats. | DOCUMENTED |
| 5 | `avg_package` | numeric | yes | — | Numeric amount/package field for the precomputed branch stats; confirm the unit/basis from the table notes before comparing. | DOCUMENTED |
| 6 | `highest` | numeric | yes | — | Numeric amount/package field for the precomputed branch stats; confirm the unit/basis from the table notes before comparing. | DOCUMENTED |
| 7 | `median` | numeric | yes | — | Median package for the branch in the archive statistics. | DOCUMENTED |
| 8 | `strength` | integer | yes | — | Attribute `strength` of a precomputed branch stats. The source documents the name/type but not a separate business definition; treat it as strength and verify before use. | UNKNOWN |
| 9 | `pct` | numeric | yes | — | Attribute `pct` of a precomputed branch stats. The source documents the name/type but not a separate business definition; treat it as pct and verify before use. | UNKNOWN |

### Column constraints and notes

- **`season_id`** — text; NOT NULL; PRIMARY KEY: stats_branches_pkey - PRIMARY KEY (season_id, branch)
- **`branch`** — text; NOT NULL; Part of PK (season_id, branch).; PRIMARY KEY: stats_branches_pkey - PRIMARY KEY (season_id, branch)
- **`offers`** — integer; NULL
- **`placed`** — integer; NULL
- **`avg_package`** — numeric; NULL
- **`highest`** — numeric; NULL
- **`median`** — numeric; NULL
- **`strength`** — integer; NULL
- **`pct`** — numeric; NULL

## Keys and indexes

- PRIMARY KEY: `stats_branches_pkey` — `PRIMARY KEY (season_id, branch)`

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- None documented beyond the enforced FKs.

## Query capabilities

**Can answer:**
- Read 2025-26 branch offers/placed/median.

**Cannot answer independently:**
- Recompute from raw archive rows unless needed.

**Useful filters:** `season_id`, `branch`

**Useful aggregations:** `sum(offers)`, `sum(placed)`, `avg(avg_package)`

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

- Precomputed; no FKs.

**PII/sensitivity:** none.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'hist.stats_branches')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
