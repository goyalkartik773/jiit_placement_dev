# `public.admin_script_runs`

> **Object ID:** `TBL-public-admin_script_runs` | **Domain:** `ingestion_operations` | **Entity:** Admin script run  
> **Verification:** VERIFIED (schema) | **Snapshot:** 8497 rows / 16 MB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.admin_script_runs')`

## Purpose

Audit trail of admin-triggered long-running jobs (gmail_sync, jobs_sync, offer_sync and the delete jobs). Written by fn_api_script_run_begin_v1 / fn_api_script_run_finish_v1 / fn_api_script_run_log_v1; read by fn_api_select_script_runs_v1 and the Admin Activity screen.

## Business entity and domain

This table represents **Admin script run** in the **ingestion_operations** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | text | no | `(gen_random_uuid())::text` | Surrogate primary identifier for a admin script run row. | DOCUMENTED |
| 2 | `script` | text | no | — | Name of the admin script/run type (for example gmail_sync, jobs_sync, offer_sync). | DOCUMENTED |
| 3 | `status` | text | no | — | Status of the admin run (for example running/completed/failed). Exact vocabulary not CHECK-constrained. | DOCUMENTED |
| 4 | `username` | text | yes | — | Name attribute of the admin script run. | DOCUMENTED |
| 5 | `message` | text | yes | — | Free-text content field for the admin script run. | DOCUMENTED |
| 6 | `counters` | jsonb | yes | — | JSON counters produced by the run (before/after counts, inserted/deleted etc.). | DOCUMENTED |
| 7 | `output` | jsonb | yes | — | JSON/structured payload for the admin script run; element schema is not documented unless stated. | INFERRED |
| 8 | `error` | text | yes | — | Attribute `error` of a admin script run. The source documents the name/type but not a separate business definition; treat it as error and verify before use. | UNKNOWN |
| 9 | `durationms` | integer | yes | — | Run duration in milliseconds, where recorded. | DOCUMENTED |
| 10 | `startedat` | timestamp with time zone | no | `now()` | Attribute `startedat` of a admin script run. The source documents the name/type but not a separate business definition; treat it as startedat and verify before use. | UNKNOWN |
| 11 | `finishedat` | timestamp with time zone | yes | — | Attribute `finishedat` of a admin script run. The source documents the name/type but not a separate business definition; treat it as finishedat and verify before use. | UNKNOWN |
| 12 | `run_trigger` | text | yes | — | Whether the run was manual or automatic; exact vocabulary not documented. | DOCUMENTED |

### Column constraints and notes

- **`id`** — text; NOT NULL; DEFAULT (gen_random_uuid())::text; PRIMARY KEY: pk_admin_script_runs - PRIMARY KEY (id)
- **`script`** — NOT NULL text.
- **`status`** — NOT NULL text.
- **`username`** — text; NULL
- **`message`** — text; NULL
- **`counters`** — Nullable jsonb.
- **`output`** — jsonb; NULL
- **`error`** — text; NULL
- **`durationms`** — Nullable integer.
- **`startedat`** — timestamp with time zone; NOT NULL; DEFAULT now()
- **`finishedat`** — timestamp with time zone; NULL
- **`run_trigger`** — text; Nullable.

## Keys and indexes

- PRIMARY KEY: `pk_admin_script_runs` — `PRIMARY KEY (id)`

**Indexes:**

- `ix_admin_script_runs_script`
- `ix_admin_script_runs_startedat`

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- None documented beyond the enforced FKs.

## Query capabilities

**Can answer:**
- Show sync/delete run history and counters.
- Find the last successful or failed admin operation.
- Measure run duration and inspect output/error JSON.

**Cannot answer independently:**
- Show which worker emitted a log line (no documented FK to worker logs).

**Useful filters:** `script`, `status`, `startedat`, `run_trigger`

**Useful aggregations:** `COUNT(*)`, `avg(durationms)`, `max(startedat)`

**Relevant joins:** No FK; read by fn_api_select_script_runs_v1.

## Natural-language questions

- How fresh is placement data?
- When was the last sync?

## SQL examples

### Last admin runs (`QE-24`)

```sql
SELECT script, status, finishedat
FROM public.admin_script_runs
ORDER BY startedat DESC
LIMIT 10;
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: run rows. Caveat: Admin-only; no FK to worker logs.

## Caveats

- Run status values are not constrained by a CHECK.
- startedat/finishedat are timestamps, not durations.

**PII/sensitivity:** username (admin identifier).

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.admin_script_runs')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
