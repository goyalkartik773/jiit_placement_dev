# `hist.seasons`

> **Object ID:** `TBL-hist-seasons` | **Domain:** `historical_archive` | **Entity:** Archived season registry  
> **Verification:** VERIFIED (schema) | **Snapshot:** 1 rows / 32 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'hist.seasons')`

## Purpose

Season registry for the archive (one row: 202526 with label and batch year).

## Business entity and domain

This table represents **Archived season registry** in the **historical_archive** domain. It is an archive table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `season_id` | text | no | — | Archive season key. The only observed value is 202526. | DOCUMENTED |
| 2 | `label` | text | no | — | `label` is named in the documented purpose of this archived season registry. | DOCUMENTED |
| 3 | `batch_year` | integer | no | — | `batch_year` is named in the documented purpose of this archived season registry. | DOCUMENTED |
| 4 | `source` | text | yes | — | Attribute `source` of a archived season registry. The source documents the name/type but not a separate business definition; treat it as source and verify before use. | UNKNOWN |
| 5 | `note` | text | yes | — | Attribute `note` of a archived season registry. The source documents the name/type but not a separate business definition; treat it as note and verify before use. | UNKNOWN |
| 6 | `created_at` | timestamp with time zone | no | `now()` | Creation timestamp for the archived season registry row (UTC where documented). | DOCUMENTED |

### Column constraints and notes

- **`season_id`** — NOT NULL; PRIMARY KEY; text.
- **`label`** — text; NOT NULL
- **`batch_year`** — integer; NOT NULL
- **`source`** — text; NULL
- **`note`** — text; NULL
- **`created_at`** — timestamp with time zone; NOT NULL; DEFAULT now()

## Keys and indexes

- PRIMARY KEY: `seasons_pkey` — `PRIMARY KEY (season_id)`

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- **IR-23** — `hist.seasons.season_id` ↔ `all hist tables.season_id` via `season_id = season_id`; confidence HIGH. Always filter season_id; do not cross-join seasons.

## Query capabilities

**Can answer:**
- Resolve season label/batch year.

**Cannot answer independently:**
- Store live-season rows.

**Useful filters:** `season_id`

**Useful aggregations:** `COUNT(*)`

**Relevant joins:** hist.seasons.season_id (logical)

## Natural-language questions

- What happened in 2025-26?
- Last season's placement stats?

## SQL examples

### Archive overview (`QE-19`)

```sql
SELECT * FROM public.fn_hist_overview_v1('202526');
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: headline JSON. Caveat: Archive only; never union with public.

## Caveats

- One row: 202526.

**PII/sensitivity:** none.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'hist.seasons')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
