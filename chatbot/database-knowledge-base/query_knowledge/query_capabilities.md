# Query Capabilities

This is the answerability contract. A capability is supported only if the documented schema/functions can answer it without inventing a rule. `API function` is preferred where one exists because its filters/rules are already encoded.

## Supported capability matrix

| Intent | Capability | Tables / function | Grain / caveat |
|---|---|---|---|
| `INT-001` | Find jobs / hiring companies | `fn_api_select_jobs_v1` | paginated job list (Items, TotalCount, Page, PageSize, TotalPages); 'Open' must include the deadline test; status alone is insufficient. |
| `INT-002` | Job details | `fn_api_select_jobdetail_v1` | single job object + courses/genders/stages/eligibility/documents; package is numeric INR or text packageinfo; do not present both as one number or label raw INR as LPA. |
| `INT-003` | Jobs by package | `fn_api_select_jobs_v1` | job list; Missing numeric package cannot be treated as zero. |
| `INT-004` | Jobs by location/deadline | `fn_api_select_jobs_v1` | job list; Deadlines are timestamptz; 'this week' needs a timezone/date boundary. |
| `INT-005` | Eligibility check | `fn_api_select_jobdetail_v1` | per-criterion pass/fail/unknown; Only stored criteria can be evaluated; missing data is UNKNOWN, not pass. No backlog/graduation-year rule. |
| `INT-006` | Compare eligibility across companies | `fn_api_select_jobdetail_v1` | side-by-side criteria; A criterion not recorded must be shown as not recorded, not as passing. |
| `INT-007` | Company placement count | `fn_api_select_company_placements_v1` | per-company jobcount, activejobs, placedstudents, first/last placement; placedstudents is a mapping count, not necessarily unique heads; state which. |
| `INT-008` | Company roster | `fn_api_select_company_placements_v1`, `fn_api_select_placed_students_v1` | student rows with roll/name/branch/package/date; The public roster is a projection; it can shrink after a re-sync. |
| `INT-009` | Job roster | `fn_api_select_placed_students_v1` | job + placedCount + students[]; Count is mappings for this job; a student may appear in multiple jobs. |
| `INT-010` | Student lookup | `fn_api_select_student_search_v1` | student + offercount + bestpackage + offers[]; There is no student master table; identity is the roll string and denormalised fields. |
| `INT-011` | Unique placed students | `fn_api_select_branch_stats_v1` | COUNT(DISTINCT student_roll_no); Do not use COUNT(*) for heads; mappings can double-count a student. |
| `INT-012` | Branch-wise stats | `fn_api_select_branch_stats_v1` | batch, branches[], totals, distribution, timeline; One best package per head; branch denominators and unresolved rolls affect percentages. |
| `INT-013` | Package distribution | `fn_api_select_branch_stats_v1` | distribution + fines + totals; jobs.package is INR; offers.ctc_total is rupees; archive has package_lpa/package_rupees. Never mix units. |
| `INT-014` | Placement timeline | `fn_api_select_branch_stats_v1` | month/cumulative series; placed_at is mapping time; received_at is mail time; state which date is used. |
| `INT-015` | Latest notices | `fn_api_select_notices_v1` | paginated notices; Notices are not placements; do not infer outcomes. |
| `INT-016` | Email notices / shortlists | `fn_api_select_email_notices_v1` | paginated items + facets; classification vocabulary and facets are not exhaustively documented; use canonical only. |
| `INT-017` | Email notice detail | `fn_api_select_email_notice_detail_v1` | email + students[] + rounds[] + attachments[]; Snippet/body may contain PII; prefer metadata/summary. |
| `INT-018` | Shortlist by company | `fn_api_select_email_notices_v1` | event + student list; Shortlist is not selection; absence is not rejection. |
| `INT-019` | Student event trail | `public.student_placement_events`, `public.companies`, `public.emails` | event rows; event_type/normalized_status vocabularies are not exhaustive; absence of an event is not proof of rejection. |
| `INT-020` | Job documents | `fn_api_select_jobdetail_v1` | document metadata + download path; The chatbot can return metadata/link, not binary content; paths are server-local. |
| `INT-021` | Company identity / aliases | `fn_norm_company_v1` | canonical candidates + raw names; Normalisation is a heuristic and can merge/split names. Raw name uniqueness is not canonical uniqueness. |
| `INT-022` | Company profile | `fn_api_select_company_placements_v1` | company card + jobs/roles/branches/campuses; Job count may include inactive/duplicate postings; placements are mappings. |
| `INT-023` | Hiring stages | `fn_api_select_jobdetail_v1` | ordered stages; sequence is text; cast for numeric order. Stages are not per-student progress. |
| `INT-024` | Historical season overview | `fn_hist_overview_v1` | headline + branch/timeline; Never mix with live data; season is required. |
| `INT-025` | Historical company roster | `fn_api_hist_company_v1`, `fn_api_hist_roster_v1` | company list or roster; Archive company joins are normalised and not FK-enforced. |
| `INT-026` | Historical student search | `fn_api_hist_students_v1` | student + offers[]; Archive roll may not match live roll; do not join across seasons. |
| `INT-027` | Historical jobs/eligibility | `fn_api_hist_jobs_v1`, `fn_api_hist_jobdetail_v1` | job feed/detail; documents are empty in the archive; package units differ from live. |
| `INT-028` | Historical branch stats | `fn_api_hist_branchstats_v1`, `fn_hist_branch_stats_v1` | branch cards + totals/timeline; Precomputed snapshot; do not assume current. |
| `INT-029` | Hired without posting | `fn_hist_hired_no_posting_v1` | company + studentsplaced/avgpackage/roles; This is an archive-specific analytical gap, not a live-data claim. |
| `INT-030` | Cross-season comparison | `fn_hist_overview_v1`, `fn_api_select_branch_stats_v1` | two separate result sets + explicit labels; A single SQL union is misleading; ids/rolls are not shared and definitions may differ. |
| `INT-031` | Data freshness / as-of | `fn_api_select_script_runs_v1` | last run + data timestamps; Docs are a 2026-11-12 snapshot; live counts drift. |
| `INT-032` | Data quality / caveats | `public.emails`, `public.jobs`, `public.job_placed_students` | explanation + caveat, not a fabricated fact; The KB can state documented limitations; it cannot diagnose a specific row without data access. |
| `INT-033` | Admin/worker health | `fn_api_workers_v1`, `fn_api_worker_logs_since_v1` | worker state + log items; Admin-only, not public chatbot scope; heartbeat column naming conflict. |
| `INT-034` | Admin sync trigger | `fn_api_sync_offer_students_v2` | sync counters; Write operation; requires admin authorization and never an anonymous chatbot action. |
| `INT-035` | Delete/reset operation | `fn_api_delete_all_jobs_v001`, `fn_api_delete_all_placed_students_v001`, `fn_api_delete_all_gmail_v001` | destructive counters; Destructive admin-only operation; never execute from a chatbot without explicit human approval. |

## Explicitly unsupported questions

| Intent | Question family | Why unsupported |
|---|---|---|
| `INT-036` | Unsupported: application status | No application table/endpoint exists; only mail-derived outcomes. |
| `INT-037` | Unsupported: skills | jobskills is empty; do not infer skills from the JD. |
| `INT-038` | Unsupported: rejection reason | The schema records outcomes, not rejection reasons or feedback. |
| `INT-039` | Unsupported: predictions | The KB must not invent probabilities from historical aggregates. |

## Capability notes

- **Counts:** always distinguish mappings (`COUNT(*)`) from unique students (`COUNT(DISTINCT student_roll_no)`).
- **Open jobs:** `status='Active'` AND future deadline. A NULL deadline is not classifiable as open without a business decision.
- **Package filters:** `jobs.package` INR (1 LPA = 100000); `offers.ctc_total` rupees; archive fields differ. Do not compare across units.
- **Eligibility:** only stored criteria. Missing criterion = UNKNOWN, not pass. No backlog/graduation-year rule.
- **Company identity:** normalise with `fn_norm_company_v1`; raw name equality is not canonical identity.
- **Season:** public 202627 vs hist 202526; no union. For comparisons, run two queries and label them separately.
- **Dates:** `placed_at` is mapping time, `received_at` is mail time, `deadline` is application time. State which.
- **Freshness:** docs are a 2026-11-12 snapshot; row counts drift.
- **PII/admin:** do not expose raw mail, student contact data or admin/worker data to anonymous users.
- **No predictions:** no documented model; do not invent probabilities.

## Preferred execution order

1. Use the documented API function if it exactly matches the question (it encodes filters/rules).
2. Otherwise use raw SQL on the documented tables, with explicit grain/unit/season.
3. Validate inferred joins with LEFT JOIN and NULL handling.
4. Label the answer as snapshot/as-of and state caveats.
5. Never execute writes/deletes from an anonymous path.
