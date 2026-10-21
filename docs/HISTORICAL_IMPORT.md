# Historical Season Import — 2025-26 (runbook)

Imports an archived placement season (e.g. 2025-26) from a snapshot folder into the
isolated `hist` schema of the single `jiit_placement` database. Historical data never
touches the live 2026-27 tables: the importer writes only `hist.*`, and every live
`fn_api_*` aggregation is hard-scoped to `public`.

## Layout

- Migration: `backend/SQL/migration_hist_202526.sql` (idempotent; `CREATE ... IF NOT
  EXISTS` / `CREATE OR REPLACE`). Creates schema `hist`, 11 tables, the
  `hist.seasons` registry and the four season-scoped read functions
  `fn_hist_overview_v1`, `fn_hist_company_placements_v1`, `fn_hist_branch_stats_v1`,
  `fn_hist_placed_students_v1`.
- Importer: `backend/Services/Historical/HistoricalImportService.cs` — one
  transaction per run; idempotent by `DELETE season + re-INSERT`; fully
  parameterized SQL; writes an audit row to `hist.import_log` (counts only, never
  student PII).
- API: `backend/Controllers/HistoricalController.cs`
  - `POST /api/admin/hist/import` (admin JWT) — body
    `{"sourcePath": "<server-local folder with csv/ and raw/>", "seasonId": "202526"}`
  - `GET  /api/admin/hist/imports` (admin JWT) — audit trail
  - `GET  /api/placements/hist/overview|company-wise|branch-stats|companies/{company}/placed-students`
    (public, `?season=202526`)

## Expected 2025-26 numbers (source snapshot 2026-10-20)

jobs 93 · offers 169 · placed rows 1340 · companies 165 (167 raw − 2 exact
duplicates) · eligibility 83 · courses 475 · summary 1 · branches 5 · timeline 151.
Authoritative headline: **734 placed / 946 offers**, avg 11.38 LPA, highest 94.25 LPA.
The detailed roster (1340 rows / ~1059 distinct students) is intentionally NOT
reconciled with the headline; `fn_hist_overview_v1` returns a `discrepancy` block
documenting this.

## Production steps (in order — stop if any step fails)

1. **Backup** (mandatory):
   `pg_dump -Fc -f /home/ubuntu/backup/jiit_placement_pre_hist_YYYYMMDD.dump jiit_placement`
2. **Apply the migration** (safe to re-run):
   `cd /home/ubuntu/jiit_placement_alerts && docker compose exec -T db psql -U postgres -d jiit_placement -f - < backend/SQL/migration_hist_202526.sql`
3. **Transfer the snapshot** to the EC2 host (server-local path required by the API).
4. **Import**: `POST /api/admin/hist/import` with an admin JWT
   (`POST /api/admin/login` first). The call is synchronous; retrying is safe —
   the whole run is one transaction, and a re-run replaces the season's rows.
5. **Verify**:
   - `GET /api/admin/hist/imports` → latest row `SUCCESS`, counts as above,
     `validation` all `true`.
   - `SELECT public.fn_hist_overview_v1('202526');` → `status: SUCCESS`, headline 734/946.
   - Live invariance: `jobs`, `offers`, `job_placed_students`, `offer_students`,
     `companies` counts unchanged from the pre-import backup snapshot.
6. **Rollback** (historical data only, never touches live tables):
   `DROP SCHEMA hist CASCADE;` — the four `fn_hist_*` functions drop with it.

## Notes

- `hist.offers` has no email column by design: the snapshot source has no mailbox,
  and no emails are fabricated.
- 3 placed-student rows have blank enrollment numbers (kept as NULL); 100
  `matched_job_id` values point outside the 93 exported postings — both are faithful
  to the source and logged as import warnings.
- Requires an application restart to expose the new endpoints.
