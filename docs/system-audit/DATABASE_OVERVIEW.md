# Database Overview

**Verified 2026-11-12 (UTC)** against the live container. Nothing in this file is inferred unless explicitly marked.

---

## 1. Server

| Property | Value |
|----------|-------|
| Product | PostgreSQL **18.6** |
| Image | `postgres:18-alpine` |
| Database | `jiit_placement` |
| Encoding / collation | `UTF8` / `en_US.utf8` |
| Time zone | `UTC` (server `TimeZone=UTC`) |
| Database size | ~**943 MB** |
| Container name | `jiit-placement-db-1` |
| Published port | **none** — reachable only on the compose network |
| Restart policy | `unless-stopped` |
| Health | healthy, uptime ≈ 5 weeks at inspection |

The database is **never exposed to the host**. All administrative access is via `docker compose exec db psql`; application access is via the backend container only.

## 2. Schemas

| Schema | Role | Relations | Notes |
|--------|------|-----------|-------|
| `public` | live season **2026-27** + infrastructure tables | 34 | The default `search_path` target. Contains 29 application/backup tables, 3 admin tables, 2 migration stamps. |
| `hist` | archived season **2025-26** | 11 | Physically isolated snapshot. Every table is season-keyed; **no FK crosses into `public`**. |
| `app_test` | pytest scratch | 10 | Mirrors a subset of `public`; recreated by tests. Not used in production. |

`search_path` is `"$user", public`. This is central to the season design: live functions use **unqualified** table names and therefore can only ever read `public`; the historical functions use **explicitly qualified** `hist.*` names.

## 3. Extensions

| Extension | Version | Use |
|-----------|---------|-----|
| `plpgsql` | built-in | every application function |
| `pg_trgm` | 1.6 | trigram similarity / fuzzy matching helpers (no application object depends on it directly) |

No `postgis`, no `pgcrypto` (UUIDs use built-in `gen_random_uuid()`), no FDW, no `dblink`.

## 4. Object inventory

| Object class | `public` | `hist` | `app_test` |
|--------------|---------:|-------:|-----------:|
| Tables | 34 | 11 | 10 |
| Views / matviews | 0 | 0 | 0 |
| Functions | 72 (71 names; `fn_api_script_run_begin_v1` is overloaded) | 0 | 0 |
| Triggers | 0 | 0 | 0 |
| Sequences | 1 | 2 | 0 |
| Primary keys | 29 | 11 | 0 |
| Foreign keys | 18 | 0 | 0 |
| CHECK constraints | 3 | 0 | 0 |
| Unique constraints | 2 | 0 | 0 |
| Indexes | 99 | 11 | 0 |
| Table/column comments | 0 | 0 | 1 (a table comment on `app_test.email_attachments`) |

The 5 `public` tables without a primary key are exactly the backup/snapshot copies (`*_phase0_backup`, `*_rockwell_20261020_bak`).

## 5. Settings that matter operationally

| Setting | Value | Consequence |
|---------|-------|-------------|
| `max_connections` | 100 | backend + Python pool + psql sessions |
| `shared_buffers` | 128 MB | default-sized; the working set is larger (943 MB) |
| `work_mem` | 4 MB | several analytics functions sort large CTEs; spills possible |
| `random_page_cost` | 4 | default (spinning-disk assumption) despite SSD storage |
| `statement_timeout` | 0 (disabled) | a runaway analytics query is not killed by the server |
| `default_transaction_read_only` | off | functions can write |
| `TimeZone` | UTC | all `timestamptz` exposed in UTC |

There is **no connection pooler** (no PgBouncer). The API opens ADO.NET connections per request; the Python pipeline uses SQLAlchemy.

## 6. The access model — everything is a function

There is no ORM and no table-level API. The .NET layer calls `SELECT * FROM fn_x(...)` through a single `DataEntity` helper, and the function returns **JSON as `text`**. The controller then parses it into `{ status, Message, Data }`.

Consequences that matter for the chatbot:

* Column names in API payloads are **the JSON keys built inside the function**, which are often camelCase and sometimes differ from the table columns.
* Business rules (dedup, canonical selection, eligibility bucketing, season routing) live in SQL, not C#. Changing a rule means changing a function.
* Mutating functions (`post_*`, `insert_*`, `save_*`, `sync_*`, `delete_*`) are `VOLATILE` and **`SECURITY INVOKER`** — they run with the privileges of the connecting role. The only login role is **`postgres` (superuser, `BYPASSRLS`)**, and `pg_stat_activity` showed every application connection using it. The API is therefore superuser-equivalent inside the database.
* `public` is writable by that role; there is no row-level security (verified: `pg_policies` returns 0 rows).

## 7. Season model

| Season | Schema | Label | Served by |
|--------|--------|-------|-----------|
| **202627** (live, default) | `public` | 2026-27 | `fn_api_*` (unqualified) |
| **202526** (historical) | `hist` | 2025-26 | `fn_api_hist_*`, `fn_hist_*` |

Rules enforced in code (`Models/PlacementSeason.cs`):

* missing/blank/`202627` → live;
* `202526` → historical;
* anything else → **HTTP 400 before any DB access**.

The two datasets are never unioned. `hist` has one season row; the live schema stores no season id at all (the season is implicit in the schema).

## 8. The three data families in `public`

1. **Raw ingestion** — `gmailmessages`, `gmailattachments`, `emailextractions`. This is what the Gmail watcher writes before/while parsing. `gmailmessages` is the mailbox cache (583 rows / 18 MB), `emailextractions` the legacy per-message extraction (24 rows).
2. **Normalised event model** — `emails` (747), `companies` (153), `offers` (128), `offer_students` (647), `opportunities` (237), `shortlist_events` (249), `shortlist_students` (25,996), `student_placement_events` (26,910), `funnel_counts`, `email_attachments`. This is the pipeline's durable output.
3. **Presentation / catalogue** — `jobs` (148) and its child tables (`jobeligibilities`, `jobeligibilitycourses`, `jobgenders`, `jobhiringflows`, `jobskills`, `jobdocuments`), `notices` (138), and the derived `job_placed_students` (550) + `student_branch_campus` (2,156) that the dashboard reads.

`studentplacements` (legacy camelCase) is **empty** and no longer written by production code; it survives only in legacy read functions.

## 9. Backup tables (present, inert)

| Table | Rows | Nature |
|-------|-----:|--------|
| `job_placed_students_phase0_backup` | 906 | pre-Phase-0 snapshot |
| `job_placed_students_rockwell_20261020_bak` | 2 | pre-fix snapshot |
| `offer_students_rockwell_20261020_bak` | 2 | pre-fix snapshot |
| `offers_rockwell_20261020_bak` | 1 | pre-fix snapshot |
| `student_placement_events_rockwell_20261020_bak` | 2 | pre-fix snapshot |

No function or controller references them (verified by searching the source and the function bodies).

## 10. What is *not* in the database

* No student accounts, passwords, sessions or audit-of-access tables.
* No stored files — documents live on the Docker volume `jiit-placement_documents` and only paths/metadata are in `jobdocuments`.
* No Gmail OAuth tokens — those live on the volume `jiit-placement_gmail_tokens`.
* No analytics warehouse; GA4 data is fetched live from Google and cached in process memory, never persisted.
* No migration runner in the application; schema is applied out-of-band.

## 11. Known drift / hygiene observations

* `public.alembic_version` (1 row) and `public.__EFMigrationsHistory` (1 row) are remnants of two abandoned migration frameworks.
* `jobeligibilitycourses`, `jobgenders`, `jobhiringflows` are large (353 MB / 120 MB / 212 MB) relative to their row counts, because each row carries wide text/JSON.
* `admin_worker_logs` is the single largest row count (442,367) and grows continuously; a pruning function exists (`fn_api_worker_log_prune_v1`) but retention depends on the caller.
* No `autovacuum` tuning was found; the bulk-delete functions can leave bloat.
