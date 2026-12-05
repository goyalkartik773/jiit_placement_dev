# `hist.companies`

> **Object ID:** `TBL-hist-companies` | **Domain:** `historical_archive` | **Entity:** Archived company aggregate  
> **Verification:** VERIFIED (schema) | **Snapshot:** 165 rows / 208 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'hist.companies')`

## Purpose

Per-season company aggregate for the 2025-26 archive: students_count, avg_package, fallback_package, on-campus confidence and campus JSON.

## Business entity and domain

This table represents **Archived company aggregate** in the **historical_archive** domain. It is an archive table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `season_id` | text | no | — | Foreign/technical identifier linking this archived company aggregate row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 2 | `company_key` | text | no | — | Normalised company key used to join archive tables; no FK. | DOCUMENTED |
| 3 | `name` | text | no | — | Name attribute of the archived company aggregate. | DOCUMENTED |
| 4 | `students_count` | integer | yes | — | Number of students attributed to the company in the archive aggregate. | DOCUMENTED |
| 5 | `avg_package` | numeric | yes | — | Average package for the company in the archive aggregate. Unit follows the archive package fields (LPA/rupees as recorded). | DOCUMENTED |
| 6 | `fallback_package` | numeric | yes | — | Numeric amount/package field for the archived company aggregate; confirm the unit/basis from the table notes before comparing. | DOCUMENTED |
| 7 | `on_campus_confidence` | double precision | yes | — | Extraction/classification confidence for the archived company aggregate. | DOCUMENTED |
| 8 | `campus_route` | text | yes | — | Attribute `campus_route` of a archived company aggregate. The source documents the name/type but not a separate business definition; treat it as campus route and verify before use. | UNKNOWN |
| 9 | `campus_intern` | boolean | yes | — | Attribute `campus_intern` of a archived company aggregate. The source documents the name/type but not a separate business definition; treat it as campus intern and verify before use. | UNKNOWN |
| 10 | `campus_json` | text | yes | — | JSON/structured payload for the archived company aggregate; element schema is not documented unless stated. | INFERRED |

### Column constraints and notes

- **`season_id`** — text; NOT NULL; PRIMARY KEY: companies_pkey - PRIMARY KEY (season_id, company_key)
- **`company_key`** — text; NOT NULL; Part of PK (season_id, company_key).; PRIMARY KEY: companies_pkey - PRIMARY KEY (season_id, company_key)
- **`name`** — text; NOT NULL
- **`students_count`** — integer; NULL
- **`avg_package`** — numeric; NULL
- **`fallback_package`** — numeric; NULL
- **`on_campus_confidence`** — double precision; NULL
- **`campus_route`** — text; NULL
- **`campus_intern`** — boolean; NULL
- **`campus_json`** — text; NULL

## Keys and indexes

- PRIMARY KEY: `companies_pkey` — `PRIMARY KEY (season_id, company_key)`

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- **IR-22** — `hist.companies.company_key` ↔ `hist.placed_students.company / hist.offers.company` via `company_key = normalised display company`; confidence MEDIUM. Exact archive normalisation rule is not fully documented.

## Query capabilities

**Can answer:**
- Show 2025-26 company totals/average package.

**Cannot answer independently:**
- Mix with live company data.

**Useful filters:** `season_id`, `company_key`, `name`

**Useful aggregations:** `COUNT(*)`, `avg(avg_package)`

**Relevant joins:** hist.seasons.season_id (logical)

## Natural-language questions

- Which companies hired in 2025-26?
- Show the 2025-26 Amazon roster.
- Which companies hired without a posting in 2025-26?

## SQL examples

### Archive companies (`QE-20`)

```sql
SELECT company, students_count, avg_package
FROM hist.companies
WHERE season_id = '202526'
ORDER BY students_count DESC;
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: company rows. Caveat: No FK; season required.

### Hired without posting (`QE-23`)

```sql
SELECT * FROM public.fn_hist_hired_no_posting_v1('202526');
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: company JSON. Caveat: Archive-specific analytical gap.

## Caveats

- company_key is the normalised key; no FKs.

**PII/sensitivity:** none.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'hist.companies')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
