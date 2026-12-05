# `public.admin_worker_logs`

> **Object ID:** `TBL-public-admin_worker_logs` | **Domain:** `ingestion_operations` | **Entity:** Worker log line  
> **Verification:** VERIFIED (schema) | **Snapshot:** 442367 rows / 164 MB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.admin_worker_logs')`

## Purpose

Append-only worker log (the largest table). Written by fn_api_worker_log_v1 from the worker supervisor; read by fn_api_worker_logs_since_v1 for the SSE stream and catch-up.

## Business entity and domain

This table represents **Worker log line** in the **ingestion_operations** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | bigint | no | `nextval('admin_worker_logs_id_seq'::regclass)` | Surrogate primary identifier for a worker log line row. | DOCUMENTED |
| 2 | `worker` | text | no | — | Worker name that emitted the log line (imap/matching/superset). | DOCUMENTED |
| 3 | `run_id` | text | yes | — | Foreign/technical identifier linking this worker log line row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 4 | `ts` | timestamp with time zone | no | `now()` | When the log line was written (UTC). | DOCUMENTED |
| 5 | `severity` | text | no | `'INFO'::text` | Log severity, CHECK-constrained to DEBUG/INFO/WARN/ERROR. | DOCUMENTED |
| 6 | `event` | text | no | `'log'::text` | Attribute `event` of a worker log line. The source documents the name/type but not a separate business definition; treat it as event and verify before use. | UNKNOWN |
| 7 | `message` | text | no | `''::text` | Free-text content field for the worker log line. | DOCUMENTED |

### Column constraints and notes

- **`id`** — bigint; NOT NULL; DEFAULT nextval('admin_worker_logs_id_seq'::regclass); PRIMARY KEY: pk_admin_worker_logs - PRIMARY KEY (id)
- **`worker`** — NOT NULL text.
- **`run_id`** — text; NULL
- **`ts`** — timestamp with time zone; DEFAULT now(); NOT NULL timestamptz.
- **`severity`** — text; NOT NULL; DEFAULT 'INFO'::text; CHECK (DEBUG, INFO, WARN, ERROR).
- **`event`** — text; NOT NULL; DEFAULT 'log'::text
- **`message`** — text; NOT NULL; DEFAULT ''::text

## Keys and indexes

- CHECK: `ck_admin_worker_logs_severity` — `CHECK ((severity = ANY (ARRAY['DEBUG'::text, 'INFO'::text, 'WARN'::text, 'ERROR'::text])))`
- PRIMARY KEY: `pk_admin_worker_logs` — `PRIMARY KEY (id)`

**Indexes:**

- `ix_admin_worker_logs_run`
- `ix_admin_worker_logs_ts`
- `ix_admin_worker_logs_worker`

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- None documented beyond the enforced FKs.

## Query capabilities

**Can answer:**
- Stream or inspect worker logs.
- Count errors/warnings per worker.
- Find the latest log id for a worker.

**Cannot answer independently:**
- Relate a log line to a specific script run reliably; run_id has no FK.

**Useful filters:** `worker`, `severity`, `ts`, `event`, `run_id`

**Useful aggregations:** `COUNT(*)`, `max(id)`, `max(ts)`

**Relevant joins:** No FK; run_id is a loose reference.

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

- Append-only and grows continuously; 442,367 rows at snapshot.
- Severity is CHECK-constrained.

**PII/sensitivity:** operational messages may contain paths/errors.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.admin_worker_logs')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
