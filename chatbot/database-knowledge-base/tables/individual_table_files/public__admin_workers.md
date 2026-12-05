# `public.admin_workers`

> **Object ID:** `TBL-public-admin_workers` | **Domain:** `ingestion_operations` | **Entity:** Supervised background worker  
> **Verification:** VERIFIED (schema) | **Snapshot:** 3 rows / 104 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.admin_workers')`

## Purpose

One row per supervised background worker (imap, matching, superset): desired_state, observed state, host id, metrics JSON, restart count and heartbeat timestamps. Written by the fn_api_worker_* functions; read by fn_api_workers_v1.

## Business entity and domain

This table represents **Supervised background worker** in the **ingestion_operations** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `worker` | text | no | — | Worker name and primary key (imap/matching/superset). | DOCUMENTED |
| 2 | `desired_state` | text | no | `'stopped'::text` | Requested worker state, CHECK-constrained to running/stopped. | DOCUMENTED |
| 3 | `state` | text | no | `'STOPPED'::text` | Observed worker state, CHECK-constrained to STOPPED/STARTING/RECONCILING/RUNNING/STOPPING/FAILED/DEGRADED. | DOCUMENTED |
| 4 | `state_since` | timestamp with time zone | no | `now()` | Attribute `state_since` of a supervised background worker. The source documents the name/type but not a separate business definition; treat it as state since and verify before use. | UNKNOWN |
| 5 | `heartbeat_at` | timestamp with time zone | yes | — | Last heartbeat timestamp. The schema name is heartbeat_at; some prose calls it last_heartbeat_at. | DOCUMENTED |
| 6 | `last_success_at` | timestamp with time zone | yes | — | Date/time value for the supervised background worker (UTC where documented). | DOCUMENTED |
| 7 | `last_error` | text | yes | — | Attribute `last_error` of a supervised background worker. The source documents the name/type but not a separate business definition; treat it as last error and verify before use. | UNKNOWN |
| 8 | `restart_count` | integer | no | `0` | Count/aggregate value for the supervised background worker. | DOCUMENTED |
| 9 | `host_id` | text | no | `''::text` | Foreign/technical identifier linking this supervised background worker row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 10 | `metrics` | jsonb | no | `'{}'::jsonb` | JSON/structured payload for the supervised background worker; element schema is not documented unless stated. | INFERRED |
| 11 | `updated_at` | timestamp with time zone | no | `now()` | Last-update timestamp for the supervised background worker row (UTC where documented). | DOCUMENTED |

### Column constraints and notes

- **`worker`** — text; NOT NULL; PRIMARY KEY.
- **`desired_state`** — text; NOT NULL; DEFAULT 'stopped'::text; CHECK (running, stopped).
- **`state`** — text; NOT NULL; DEFAULT 'STOPPED'::text; CHECK on 7 values.
- **`state_since`** — timestamp with time zone; NOT NULL; DEFAULT now()
- **`heartbeat_at`** — timestamp with time zone; Nullable timestamptz.
- **`last_success_at`** — timestamp with time zone; NULL
- **`last_error`** — text; NULL
- **`restart_count`** — integer; NOT NULL; DEFAULT 0
- **`host_id`** — text; NOT NULL; DEFAULT ''::text
- **`metrics`** — jsonb; NOT NULL; DEFAULT '{}'::jsonb
- **`updated_at`** — timestamp with time zone; NOT NULL; DEFAULT now()

## Keys and indexes

- CHECK: `ck_admin_workers_desired` — `CHECK ((desired_state = ANY (ARRAY['running'::text, 'stopped'::text])))`
- CHECK: `ck_admin_workers_state` — `CHECK ((state = ANY (ARRAY['STOPPED'::text, 'STARTING'::text, 'RECONCILING'::text, 'RUNNING'::text, 'STOPPING'::text, 'FAILED'::text, 'DEGRADED'::text])))`
- PRIMARY KEY: `pk_admin_workers` — `PRIMARY KEY (worker)`

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- None documented beyond the enforced FKs.

## Query capabilities

**Can answer:**
- Show desired/observed worker state and heartbeat.
- Find failed or stale workers.
- Inspect worker metrics and restart count.

**Cannot answer independently:**
- Show the worker's code or inject commands.

**Useful filters:** `worker`, `state`, `desired_state`

**Useful aggregations:** `COUNT(*)`, `max(restart_count)`

**Relevant joins:** No FK; referenced by name in worker logs.

## Natural-language questions

- Is the IMAP worker running?
- Show recent worker errors.

## SQL examples

### Worker state (`QE-25`)

```sql
SELECT worker, state, desired_state, heartbeat_at
FROM public.admin_workers
ORDER BY worker;
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: worker rows. Caveat: Admin-only; heartbeat_at naming conflict.

## Caveats

- Only three workers exist: imap, matching, superset.
- The schema column is heartbeat_at; some prose calls it last_heartbeat_at.

**PII/sensitivity:** host_id (infrastructure identifier).

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.admin_workers')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
