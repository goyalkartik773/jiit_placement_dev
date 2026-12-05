# `hist.offers`

> **Object ID:** `TBL-hist-offers` | **Domain:** `historical_archive` | **Entity:** Archived offer row  
> **Verification:** VERIFIED (schema) | **Snapshot:** 169 rows / 88 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'hist.offers')`

## Purpose

Archived offer rows for 2025-26 (company, role, CTC total/raw/basis, stipend, employment type).

## Business entity and domain

This table represents **Archived offer row** in the **historical_archive** domain. It is an archive table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `season_id` | text | no | — | Foreign/technical identifier linking this archived offer row row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 2 | `offer_id` | text | no | — | Foreign/technical identifier linking this archived offer row row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 3 | `company` | text | no | — | `company` is named in the documented purpose of this archived offer row. | DOCUMENTED |
| 4 | `roles` | text | yes | — | Attribute `roles` of a archived offer row. The source documents the name/type but not a separate business definition; treat it as roles and verify before use. | UNKNOWN |
| 5 | `packages_lpa` | text | yes | — | Text listing of package values in LPA for the archived offer row. | DOCUMENTED |
| 6 | `job_location` | text | yes | — | Attribute `job_location` of a archived offer row. The source documents the name/type but not a separate business definition; treat it as job location and verify before use. | UNKNOWN |
| 7 | `number_of_offers` | integer | yes | — | Count of offers recorded for the archived offer row. | DOCUMENTED |
| 8 | `students_selected_count` | integer | yes | — | Count of students selected in the archived offer row. | DOCUMENTED |
| 9 | `likely_on_campus` | boolean | yes | — | Academic attribute associated with the archived offer row. | DOCUMENTED |
| 10 | `on_campus_confidence` | double precision | yes | — | Extraction/classification confidence for the archived offer row. | DOCUMENTED |
| 11 | `on_campus_ppo` | boolean | yes | — | Boolean indicator for the archived offer row. | DOCUMENTED |
| 12 | `matched_job_id` | text | yes | — | Foreign/technical identifier linking this archived offer row row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 13 | `joining_date` | text | yes | — | Date/time value for the archived offer row (UTC where documented). | DOCUMENTED |

### Column constraints and notes

- **`season_id`** — text; NOT NULL; PRIMARY KEY: offers_pkey - PRIMARY KEY (season_id, offer_id)
- **`offer_id`** — text; NOT NULL; PRIMARY KEY: offers_pkey - PRIMARY KEY (season_id, offer_id)
- **`company`** — text; NOT NULL
- **`roles`** — text; NULL
- **`packages_lpa`** — Nullable text; may contain multiple values.
- **`job_location`** — text; NULL
- **`number_of_offers`** — integer; NULL
- **`students_selected_count`** — integer; NULL
- **`likely_on_campus`** — boolean; NULL
- **`on_campus_confidence`** — double precision; NULL
- **`on_campus_ppo`** — boolean; NULL
- **`matched_job_id`** — text; NULL
- **`joining_date`** — text; NULL

## Keys and indexes

- PRIMARY KEY: `offers_pkey` — `PRIMARY KEY (season_id, offer_id)`

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- **IR-21** — `hist.offers.matched_job_id` ↔ `hist.jobs.job_id` via `offers.season_id = jobs.season_id AND offers.matched_job_id = jobs.job_id`; confidence LOW. Treat as inferred; validate before relying on it.

## Query capabilities

**Can answer:**
- Show 2025-26 offers/CTC/counts.

**Cannot answer independently:**
- Prove individual student mapping unless placed_students says so.

**Useful filters:** `season_id`, `company`, `roles`, `matched_job_id`

**Useful aggregations:** `COUNT(*)`, `sum(number_of_offers)`, `sum(students_selected_count)`

**Relevant joins:** hist.seasons.season_id (logical)

## Natural-language questions

- Which companies hired in 2025-26?
- Show the 2025-26 Amazon roster.

## SQL examples

### Archive companies (`QE-20`)

```sql
SELECT company, students_count, avg_package
FROM hist.companies
WHERE season_id = '202526'
ORDER BY students_count DESC;
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: company rows. Caveat: No FK; season required.

## Caveats

- No FKs; matched_job_id is a logical link to hist.jobs.

**PII/sensitivity:** low.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'hist.offers')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
