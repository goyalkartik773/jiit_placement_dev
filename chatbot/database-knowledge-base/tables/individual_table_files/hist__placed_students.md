# `hist.placed_students`

> **Object ID:** `TBL-hist-placed_students` | **Domain:** `historical_archive` | **Entity:** Archived placed student  
> **Verification:** VERIFIED (schema) | **Snapshot:** 1340 rows / 280 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'hist.placed_students')`

## Purpose

Archived placement roster for 2025-26: one row per placed student with roll, company, package and job id.

## Business entity and domain

This table represents **Archived placed student** in the **historical_archive** domain. It is an archive table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `season_id` | text | no | — | Foreign/technical identifier linking this archived placed student row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 2 | `row_id` | bigint | no | `nextval('hist.placed_students_row_id_seq'::regclass)` | Foreign/technical identifier linking this archived placed student row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 3 | `company` | text | no | — | `company` is named in the documented purpose of this archived placed student. | DOCUMENTED |
| 4 | `student_name` | text | yes | — | Name attribute of the archived placed student. | DOCUMENTED |
| 5 | `enrollment_number` | text | yes | — | Archived student roll/enrollment identifier. | DOCUMENTED |
| 6 | `role` | text | yes | — | Attribute `role` of a archived placed student. The source documents the name/type but not a separate business definition; treat it as role and verify before use. | UNKNOWN |
| 7 | `package_lpa` | numeric | yes | — | Archived student package in LPA. | DOCUMENTED |
| 8 | `package_rupees` | numeric | yes | — | Archived student package in rupees. | DOCUMENTED |
| 9 | `likely_on_campus` | boolean | yes | — | Boolean indicator that the archived placement was likely on-campus, with a confidence score. | DOCUMENTED |
| 10 | `on_campus_confidence` | double precision | yes | — | Extraction/classification confidence for the archived placed student. | DOCUMENTED |

### Column constraints and notes

- **`season_id`** — text; NOT NULL; PRIMARY KEY: placed_students_pkey - PRIMARY KEY (season_id, row_id)
- **`row_id`** — bigint; NOT NULL; DEFAULT nextval('hist.placed_students_row_id_seq'::regclass); PRIMARY KEY: placed_students_pkey - PRIMARY KEY (season_id, row_id)
- **`company`** — text; NOT NULL
- **`student_name`** — text; NULL
- **`enrollment_number`** — text; Nullable; no FK.
- **`role`** — text; NULL
- **`package_lpa`** — Nullable numeric.
- **`package_rupees`** — Nullable numeric.
- **`likely_on_campus`** — boolean; NULL
- **`on_campus_confidence`** — double precision; NULL

## Keys and indexes

- PRIMARY KEY: `placed_students_pkey` — `PRIMARY KEY (season_id, row_id)`

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- **IR-22** — `hist.companies.company_key` ↔ `hist.placed_students.company / hist.offers.company` via `company_key = normalised display company`; confidence MEDIUM. Exact archive normalisation rule is not fully documented.

## Query capabilities

**Can answer:**
- Show 2025-26 roster/branch/company stats.

**Cannot answer independently:**
- Identify live-season students.

**Useful filters:** `season_id`, `company`, `enrollment_number`, `package_lpa`

**Useful aggregations:** `COUNT(*)`, `COUNT(DISTINCT enrollment_number)`, `avg(package_lpa)`, `percentile_cont(0.5)`

**Relevant joins:** hist.seasons.season_id (logical)

## Natural-language questions

- What happened in 2025-26?
- Last season's placement stats?
- Which companies hired in 2025-26?
- Show the 2025-26 Amazon roster.
- Find a 2025-26 student.
- Did this roll get placed last season?
- Which companies hired without a posting in 2025-26?
- Compare this season with last season.

## SQL examples

### Archive overview (`QE-19`)

```sql
SELECT * FROM public.fn_hist_overview_v1('202526');
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: headline JSON. Caveat: Archive only; never union with public.

### Archive companies (`QE-20`)

```sql
SELECT company, students_count, avg_package
FROM hist.companies
WHERE season_id = '202526'
ORDER BY students_count DESC;
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: company rows. Caveat: No FK; season required.

### Archive student search (`QE-21`)

```sql
SELECT * FROM public.fn_api_hist_students_v1('202526', 1, 20, '99XXXXXXXX');
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: student JSON. Caveat: Archive roll may not match live.

## Caveats

- No FKs; company is a display string resolved via normalisation.

**PII/sensitivity:** high.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'hist.placed_students')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
