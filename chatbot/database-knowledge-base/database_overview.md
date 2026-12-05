# Database Overview

## 1. Server and schemas

| Property | Documented value |
|---|---|
| Engine | PostgreSQL **18.6** |
| Database | `jiit_placement` |
| Schemas | `public`, `hist`, `app_test` |
| `search_path` | `"$user", public` |
| Extensions | `plpgsql` (built-in), `pg_trgm` 1.6 |
| Views / materialised views | 0 |
| Triggers | 0 |
| Row-level security | none documented |
| Application functions | 72 in `public` (71 names; one overload) |

`public` is the live 2026-27 season and the application's default schema. `hist` is the frozen 2025-26 archive. `app_test` is pytest scratch space that mirrors a subset of `public`; it is not production data.

## 2. Object inventory (2026-11-12 snapshot)

| Object class | public | hist | app_test |
|---|---:|---:|---:|
| Tables | 34 | 11 | 10 |
| Columns | 398 | 99 | 138 (name/count parity) |
| Primary keys | 29 | 11 | 0 |
| Foreign keys | 18 | 0 | 0 |
| CHECK constraints | 3 | 0 | 0 |
| Unique constraints | 2 | 0 | 0 |
| Indexes | 99 | 11 | 0 |
| Functions | 72 | 0 | 0 |

**How the index total is derived** (it is not a single flat list in the source): `29` public primary-key indexes + `2` unique-constraint indexes + `69` entries under *Additional indexes* − `1` duplicate entry = **99**. The duplicate is `alembic_version_pkc`, which the source lists both as the primary key of `public.alembic_version` and again under its *Additional indexes*; the KB counts it once. `hist` contributes 11 primary-key indexes and no additional indexes.

The 5 `public` tables without a primary key are exactly the backup/snapshot copies (`*_phase0_backup`, `*_rockwell_20261020_bak`). `app_test` has no keys or indexes.

## 3. Season model (the outer contract)

- **Live:** season `202627` → `public`. Missing/blank/`202627` all mean live.
- **Archive:** season `202526` → `hist`. Only an exact match (after trim) is historical.
- **Invalid season:** rejected with HTTP 400 before any DB access.
- Live functions use unqualified names and therefore resolve to `public`; historical functions explicitly qualify `hist.*`.
- There is **no union**, no shared id space, no materialised cross-season view and no cross-season FK. A live `jobId` cannot resolve in the archive.
- The same frontend page can switch season by query parameter and receive the same JSON shape, but the data source changes.

## 4. Data families and source-of-truth paths

| Family | Primary tables | Grain | Notes |
|---|---|---|---|
| Job catalogue | `jobs` + `jobdocuments`, `jobeligibilities`, `jobeligibilitycourses`, `jobgenders`, `jobhiringflows`, `jobskills` | one row per Superset posting | Child links use `jobs.id = child.sysjobuuid` (logical, no FK) |
| Placement outcome | `job_placed_students` | one row per job+student mapping | Projection rebuilt by v2 sync; can shrink |
| Offer evidence | `offers` → `offer_students` | one offer batch → named students | FK cascade; no unique offer key |
| Company identity | `companies` | one row per raw name | Canonical key is `fn_norm_company_v1(name)`, not unique |
| Mail/notice | `emails` → `email_attachments`, `offers`, `opportunities`, `shortlist_events`, `student_placement_events`, `funnel_counts` | one canonical email | FKs cascade; only `is_canonical` is surfaced |
| Shortlist/events | `shortlist_events` → `shortlist_students` | one event → students | Shortlist ≠ placement |
| Student lookup | `student_branch_campus` | one row per roll | No student master; rebuilt from observations |
| Raw ingestion | `gmailmessages` → `gmailattachments`, `emailextractions` | one raw Gmail message | Admin/PII; logical links only |
| Admin/workers | `admin_script_runs`, `admin_workers`, `admin_worker_logs` | one run / worker / log line | No FKs; admin-only |
| Archive | `hist.*` | season-scoped | 0 FKs; static unless imported |

## 5. Relationship model in one paragraph

Eighteen foreign keys are enforced, all in `public`: email children cascade from `emails`; `offers` cascade from `emails`; `offer_students` cascade from `offers`; `shortlist_students` cascade from `shortlist_events`; `job_placed_students` cascade from `jobs` and `emails`; company links in extraction tables are `ON DELETE SET NULL`; `emails.dedup_of`/`revision_of` are self-FKs `SET NULL`; `opportunities.is_revision_of` references `emails`. Everything else — most importantly job→eligibility children, company normalisation, roll→student lookup, Gmail reconciliation and every `hist` join — is **logical/inferred** and documented separately.

## 6. Access, safety and PII

- Database is not internet-exposed; only the proxy publishes ports. The application uses `SECURITY INVOKER` functions; no RLS.
- The anonymous public chatbot scope is read-only public/company/job/placement/notice/archive data.
- Admin/worker/mail/extraction tables and all write/delete functions are out of scope for anonymous users.
- High-PII tables: `emails`, `email_attachments`, `gmail*`, `emailextractions`, `offer_students`, `shortlist_students`, `student_placement_events`, `job_placed_students`, `hist.placed_students`.
- Never quote raw mail bodies or student contact data in a public answer.

## 7. Freshness and confidence

The audit is a **2026-11-12 snapshot**, not a live feed. Row counts and sizes in table files are snapshot values. The KB distinguishes VERIFIED schema facts from DOCUMENTED business meaning, INFERRED links and UNKNOWN gaps. It contains no credentials, connection strings, tokens, private IPs or real student PII.
