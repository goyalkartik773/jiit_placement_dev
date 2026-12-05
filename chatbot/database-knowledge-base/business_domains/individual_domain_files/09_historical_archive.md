# Historical Season Archive (2025-26)

**Domain ID:** `historical_archive`  
**Module:** Historical Seasons  
**Purpose:** A frozen, season-keyed snapshot of the 2025-26 placement season, isolated in the hist schema and served only by fn_hist_*/fn_api_hist_* functions.

## Tables

- [`hist.seasons`](../../tables/individual_table_files/hist__seasons.md) — Season registry for the archive (one row: 202526 with label and batch year).
- [`hist.companies`](../../tables/individual_table_files/hist__companies.md) — Per-season company aggregate for the 2025-26 archive: students_count, avg_package, fallback_package, on-campus confidence and campus JSON.
- [`hist.jobs`](../../tables/individual_table_files/hist__jobs.md) — Archived job postings for 2025-26 (company, profile, category, deadline, location, package).
- [`hist.offers`](../../tables/individual_table_files/hist__offers.md) — Archived offer rows for 2025-26 (company, role, CTC total/raw/basis, stipend, employment type).
- [`hist.placed_students`](../../tables/individual_table_files/hist__placed_students.md) — Archived placement roster for 2025-26: one row per placed student with roll, company, package and job id.
- [`hist.job_eligibility`](../../tables/individual_table_files/hist__job_eligibility.md) — Archived eligibility marks (level, numeric criteria) per archived job.
- [`hist.job_eligibility_courses`](../../tables/individual_table_files/hist__job_eligibility_courses.md) — Archived eligible course names per archived job.
- [`hist.stats_summary`](../../tables/individual_table_files/hist__stats_summary.md) — Precomputed season headline statistics (one row per season).
- [`hist.stats_branches`](../../tables/individual_table_files/hist__stats_branches.md) — Precomputed per-branch headline statistics used by the historical overview.
- [`hist.stats_timeline`](../../tables/individual_table_files/hist__stats_timeline.md) — Precomputed timeline series (monthly placement counts) for the historical overview.
- [`hist.import_log`](../../tables/individual_table_files/hist__import_log.md) — Audit log of the historical CSV import: source path, timing, status, per-source counts, inserted/duplicate/validation JSON and error text.

## Functions

- [`fn_api_hist_company_v1`](../../functions/individual_function_files/public__fn_api_hist_company_v1.md) — READ_ONLY; archived company rollup, same shape as the live company-wise endpoint so the frontend can switch seasons without changing its parser.
- [`fn_api_hist_students_v1`](../../functions/individual_function_files/public__fn_api_hist_students_v1.md) — READ_ONLY; archived student directory; builds offers per student from the roster rows, deduped and aggregated.
- [`fn_api_hist_branchstats_v1`](../../functions/individual_function_files/public__fn_api_hist_branchstats_v1.md) — READ_ONLY; reads the precomputed archive statistics rather than recomputing; re-shapes `stats_summary` + `stats_branches` + `stats_timeline` into the live JSON contract.
- [`fn_api_hist_roster_v1`](../../functions/individual_function_files/public__fn_api_hist_roster_v1.md) — READ_ONLY; company roster for the archive; company matched on the normalised key.
- [`fn_api_hist_jobs_v1`](../../functions/individual_function_files/public__fn_api_hist_jobs_v1.md) — READ_ONLY; archived job feed, same pagination/search contract as live.
- [`fn_api_hist_jobdetail_v1`](../../functions/individual_function_files/public__fn_api_hist_jobdetail_v1.md) — READ_ONLY; lookup by archived `job_id`; deliberately returns no download links.
- [`fn_hist_overview_v1`](../../functions/individual_function_files/public__fn_hist_overview_v1.md) — READ_ONLY; the authoritative archive headline; merges the precomputed summary with live counts from the roster so the two cannot drift silently.
- [`fn_hist_hired_no_posting_v1`](../../functions/individual_function_files/public__fn_hist_hired_no_posting_v1.md) — READ_ONLY; anti-join between the roster and the company posting list.
- [`fn_hist_company_names_v1`](../../functions/individual_function_files/public__fn_hist_company_names_v1.md) — READ_ONLY; Definition documented; purpose not separately described.
- [`fn_hist_branch_stats_v1`](../../functions/individual_function_files/public__fn_hist_branch_stats_v1.md) — READ_ONLY; thin reader of the precomputed branch table; used as an internal building block by the archive overview.
- [`fn_hist_company_placements_v1`](../../functions/individual_function_files/public__fn_hist_company_placements_v1.md) — READ_ONLY; alternate company rollup used by the archive helpers.
- [`fn_hist_placed_students_v1`](../../functions/individual_function_files/public__fn_hist_placed_students_v1.md) — READ_ONLY; roster reader used by the archive company endpoints.

## Answerable questions

- What happened in 2025-26?
- Show the 2025-26 company roster.
- Which companies hired in 2025-26?
- What was the 2025-26 median package?

## Boundaries and cautions

- Never mix hist and public rows; there is no FK, join or union across seasons.
- The archive is static unless an import is run; one season (202526) exists.
- hist has no FKs; all joins are logical and function-enforced.

## Relevant join paths

- **JP-10 Archive jobs → eligibility:** hist.jobs → hist.job_eligibility → hist.job_eligibility_courses; `season_id = season_id AND job_id = job_id` (logical)
- **JP-11 Archive company → roster:** hist.companies → hist.placed_students → hist.offers; `normalised company_key/display company; season_id must match` (logical)
- **JP-12 Archive season scope:** hist.seasons → hist.stats_summary → hist.stats_branches → hist.stats_timeline; `seasons.season_id = stats.season_id` (logical)

## Source references

- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/COMPLETE_TABLE_CATALOG.md`
- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md`
- `docs/system-audit/BUSINESS_LOGIC.md`, `TABLE_RELATIONSHIPS.md`, `CHATBOT_KNOWLEDGE_MAP.md`
