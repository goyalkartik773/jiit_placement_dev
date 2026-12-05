# Job Catalogue & Hiring Drives

**Domain ID:** `jobs_catalogue`  
**Module:** Jobs  
**Purpose:** Live job postings synced from Superset, plus their documents, hiring stages and skills slots.

## Tables

- [`public.jobs`](../../tables/individual_table_files/public__jobs.md) — Live job postings for 2026-27 synced from Superset: 17 columns, unique supersetjobidentifier, package/deadline/location/category and full description.
- [`public.jobdocuments`](../../tables/individual_table_files/public__jobdocuments.md) — Per-job document metadata synced from Superset (documentidentifier unique, name, path, content type, size). Files are streamed by the API from disk.
- [`public.jobhiringflows`](../../tables/individual_table_files/public__jobhiringflows.md) — Ordered hiring stages per job (sequence + stage name); 726 rows / 212 MB.
- [`public.jobskills`](../../tables/individual_table_files/public__jobskills.md) — Skill rows per job. Currently EMPTY (0 rows) - the sync writes them only when Superset supplies skills.

## Functions

- [`fn_api_select_jobs_v1`](../../functions/individual_function_files/public__fn_api_select_jobs_v1.md) — READ_ONLY; page/pageSize normalisation, optional company filter and free-text search, total count computed with the same predicate, ordered for a stable feed.
- [`fn_api_select_jobdetail_v1`](../../functions/individual_function_files/public__fn_api_select_jobdetail_v1.md) — READ_ONLY; resolves the job by `id`, then aggregates the child catalogue with `json_agg`/`DISTINCT`; returns an empty/negative result rather than throwing for an unknown id.
- [`fn_api_count_jobs_v001`](../../functions/individual_function_files/public__fn_api_count_jobs_v001.md) — READ_ONLY; trivial `COUNT(*)`; no parameters, no filters.
- [`fn_api_post_job_v001`](../../functions/individual_function_files/public__fn_api_post_job_v001.md) — WRITE; the Superset catalogue upsert.
- [`fn_api_post_jobdocument_v001`](../../functions/individual_function_files/public__fn_api_post_jobdocument_v001.md) — WRITE; stores name/path/content type/size for a remote document; the binary is downloaded separately to the documents volume.
- [`fn_api_post_jobhiringflow_v001`](../../functions/individual_function_files/public__fn_api_post_jobhiringflow_v001.md) — WRITE; Definition documented; purpose not separately described.
- [`fn_api_post_jobskill_v001`](../../functions/individual_function_files/public__fn_api_post_jobskill_v001.md) — WRITE; Definition documented; purpose not separately described.

## Answerable questions

- Which companies are hiring?
- What is the package/deadline/location for a job?
- Which jobs are open?
- Show the job description or brochure link.
- What are the hiring stages for this job?

## Boundaries and cautions

- Open = status 'Active' AND deadline in the future; status alone is not enough.
- Jobs are never deleted when they disappear upstream; only an admin delete removes them.
- jobskills is empty, so skill questions cannot be answered.

## Rules that apply

- **R-01 Open job definition:** A job is open only when status = 'Active' AND deadline is in the future. status alone is not enough.
- **R-03 Company normalisation:** Cross-table company identity uses fn_norm_company_v1(name), not raw name equality. companies.name is unique raw text, but the normalised key is not unique.
- **R-04 Job package basis:** jobs.package is a real value documented as LPA for postings. When packageinfo is shown, do not also present it as a numeric CTC.
- **R-05 Missing package:** A posting without a numeric package cannot satisfy a numeric package filter; it is not zero. Use packageinfo as text where available.
- **R-06 Offer CTC basis:** offers.ctc_total is numeric rupees; offers.ctc_raw is text; ctc_basis records the basis. Do not compare it directly to jobs.package (LPA) without conversion.
- **R-07 Deadline boundaries:** Deadlines are timestamptz for jobs but date for offers. 'This week'/'today' requires an explicit timezone and boundary; a NULL deadline is not classifiable as open without a business decision.
- **R-21 Documents are metadata:** The DB stores document metadata/path; the binary is on disk. Never expose an arbitrary server path to a client.
- **R-22 Hiring-flow order:** jobhiringflows.sequence is text; cast for numeric ordering. It describes the job's process, not a student's progress.
- **R-32 Skills unavailable:** public.jobskills is empty at snapshot, so skill-requirement questions are unsupported. Do not infer skills from free-text JDs.

## Relevant join paths

- **JP-01 Job → placements → students:** public.jobs → public.job_placed_students → public.student_branch_campus; `jobs.id = job_placed_students.job_id; student_branch_campus.roll_no = job_placed_students.student_roll_no` (FK + logical)
- **JP-04 Normalised company rollup:** public.jobs → public.companies; `fn_norm_company_v1(jobs.company) = fn_norm_company_v1(companies.name)` (logical)
- **JP-05 Job detail children:** public.jobs → public.jobeligibilities → public.jobeligibilitycourses → public.jobgenders → public.jobhiringflows → public.jobdocuments; `jobs.id = child.sysjobuuid` (logical)

## Source references

- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/COMPLETE_TABLE_CATALOG.md`
- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md`
- `docs/system-audit/BUSINESS_LOGIC.md`, `TABLE_RELATIONSHIPS.md`, `CHATBOT_KNOWLEDGE_MAP.md`
