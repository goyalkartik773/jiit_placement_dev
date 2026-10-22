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
  - `GET  /api/placements/hist/overview?season=202526` (public) — the ONLY
    endpoint for the authoritative season headline (734 placed / 946 offers);
    the live season has no equivalent, so this is historical-only by design.

The other historical reads are season-scoped on the regular placement
endpoints (see `migration_hist_season_api.sql` + `PlacementController`), which
take an optional `season` query param and return the SAME envelope as live:
  - `GET /api/placements/company-wise?season=202526`
  - `GET /api/placements/students?season=202526`
  - `GET /api/placements/branch-stats?season=202526`
  - `GET /api/placements/companies/{company}/placed-students?season=202526`
  - `GET /api/jobs?season=202526` — the snapshot's frozen job feed (93 rows);
    the archived detail `GET /api/jobs/{id}?season=202526` serves the
    snapshot's own ids (a live id answers 404 there, and vice versa, so the
    two seasons can never cross-contaminate)
  - `GET /api/eligibility?cgpa=…&course=…&program=…&classx=…&classxii=…
    &gapyear=…&season=202526` — the SAME evaluator over the snapshot's
    recorded rules (hist.jobs + hist.job_eligibility + hist.job_eligibility_courses);
    only the data source changes, never the business rules
Absent season or `202627` = live (unchanged); any other value = 400.
Document downloads stay live-only by nature: the archived job detail returns
an empty `documents` array (nothing downloadable survives the snapshot).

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
3. **Apply the season-API migration** (safe to re-run; adds the same-shape
   `fn_api_hist_*` read functions the `?season=` endpoints call — live tables
   untouched):
   `cd /home/ubuntu/jiit_placement_alerts && docker compose exec -T db psql -U postgres -d jiit_placement -f - < backend/SQL/migration_hist_season_api.sql`
4. **Transfer the snapshot** to the EC2 host (server-local path required by the API).
5. **Import**: `POST /api/admin/hist/import` with an admin JWT
   (`POST /api/admin/login` first). The call is synchronous; retrying is safe —
   the whole run is one transaction, and a re-run replaces the season's rows.
6. **Verify**:
   - `GET /api/admin/hist/imports` → latest row `SUCCESS`, counts as above,
     `validation` all `true`.
   - `SELECT public.fn_hist_overview_v1('202526');` → `status: SUCCESS`, headline 734/946.
   - `GET /api/placements/company-wise?season=202526` → same envelope, archived
     rows; `?season=202627` and a no-season call stay identical to the
     pre-change live baseline.
7. **Rollback** (historical data only, never touches live tables):
   drop the `public.fn_api_hist_*` functions, then `DROP SCHEMA hist CASCADE;`
   (the live `fn_api_*` functions and all live tables are untouched).

## Notes

- `hist.offers` has no email column by design: the snapshot source has no mailbox,
  and no emails are fabricated.
- 3 placed-student rows have blank enrollment numbers (kept as NULL); 100
  `matched_job_id` values point outside the 93 exported postings — both are faithful
  to the source and logged as import warnings.
- Requires an application restart to expose the new endpoints.
