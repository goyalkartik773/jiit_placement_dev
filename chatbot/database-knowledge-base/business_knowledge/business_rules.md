# Business Rules

Each rule is a constraint on interpretation, not a database CHECK unless stated. Rules are DOCUMENTED from the audit; none is independently re-validated against live rows.

## Jobs & freshness

### R-01 — Open job definition

A job is open only when status = 'Active' AND deadline is in the future. status alone is not enough.

- **Applies to:** `public.jobs`, `INT-001`, `INT-002`
- **Status:** DOCUMENTED
- **Source:** `CHATBOT_KNOWLEDGE_MAP §2; fn_api_select_jobs_v1`

## Counts & grain

### R-02 — Mappings vs unique students

job_placed_students is one row per job+student mapping. A student with two jobs counts twice in mappings and once in distinct students. Always state which count is used.

- **Applies to:** `public.job_placed_students`, `INT-007`, `INT-011`
- **Status:** DOCUMENTED
- **Source:** `CHATBOT_KNOWLEDGE_MAP §1`

## Company identity

### R-03 — Company normalisation

Cross-table company identity uses fn_norm_company_v1(name), not raw name equality. companies.name is unique raw text, but the normalised key is not unique.

- **Applies to:** `public.companies`, `public.jobs`, `public.job_placed_students`, `INT-021`
- **Status:** DOCUMENTED
- **Source:** `BUSINESS_LOGIC §4; TABLE_RELATIONSHIPS §5`

## Packages

### R-04 — Job package basis

jobs.package is a real numeric INR value (annual CTC) for live postings, not LPA. A small set of verified internship postings store a monthly stipend in the same column. Divide by 100000 to express it in LPA, and never apply a raw LPA threshold to the column. When packageinfo is shown, do not also present it as a numeric CTC.

- **Applies to:** `public.jobs`, `INT-002`, `INT-003`
- **Status:** DOCUMENTED
- **Source:** `CHATBOT_KNOWLEDGE_MAP §2; fn_api_select_jobdetail_v1`

### R-05 — Missing package

A posting without a numeric package cannot satisfy a numeric package filter; it is not zero. Use packageinfo as text where available.

- **Applies to:** `public.jobs`, `INT-003`
- **Status:** DOCUMENTED
- **Source:** `CHATBOT_KNOWLEDGE_MAP §2`

### R-06 — Offer CTC basis

offers.ctc_total is numeric rupees; offers.ctc_raw is text; ctc_basis records the basis. Do not compare it directly to jobs.package (INR) without unit conversion.

- **Applies to:** `public.offers`, `public.jobs`, `INT-013`
- **Status:** DOCUMENTED
- **Source:** `CHATBOT_KNOWLEDGE_MAP §2; schema types`

## Dates

### R-07 — Deadline boundaries

Deadlines are timestamptz for jobs but date for offers. 'This week'/'today' requires an explicit timezone and boundary; a NULL deadline is not classifiable as open without a business decision.

- **Applies to:** `public.jobs`, `public.offers`, `INT-004`
- **Status:** DOCUMENTED
- **Source:** `schema; chatbot contract`

### R-15 — Mapping time vs mail time

job_placed_students.placed_at is the mapping timestamp, not necessarily the offer-mail date. Mail-year questions use emails.received_at.

- **Applies to:** `public.job_placed_students`, `public.emails`, `INT-014`
- **Status:** DOCUMENTED
- **Source:** `CHATBOT_KNOWLEDGE_MAP §1; schema`

## Eligibility

### R-08 — Eligibility criterion units

jobeligibilities.criteria > 10 means percentage; <= 10 means CGPA on 10-point scale; 0 means no bar.

- **Applies to:** `public.jobeligibilities`, `INT-005`
- **Status:** DOCUMENTED
- **Source:** `BUSINESS_LOGIC §7`

### R-09 — Missing eligibility is unknown

Only stored criteria are evaluated. A missing course/gender/criterion is UNKNOWN, never automatically a pass. No backlog or graduation-year rule exists.

- **Applies to:** `public.jobeligibilities`, `public.jobeligibilitycourses`, `public.jobgenders`, `INT-005`, `INT-006`
- **Status:** DOCUMENTED
- **Source:** `BUSINESS_LOGIC §7; CHATBOT_KNOWLEDGE_MAP §2`

### R-10 — Eligibility is deterministic

Eligibility is computed by the backend evaluator from stored level/criteria/course/gender; it is not an LLM judgement.

- **Applies to:** `INT-005`, `INT-006`
- **Status:** DOCUMENTED
- **Source:** `BUSINESS_LOGIC §7`

## Placements

### R-11 — Placement projection can shrink

job_placed_students is rebuilt by v2 sync (insert and delete); counts are as-of the last sync and can decrease.

- **Applies to:** `public.job_placed_students`, `INT-007`, `INT-008`
- **Status:** DOCUMENTED
- **Source:** `BUSINESS_LOGIC §6; fn_api_sync_offer_students_v2`

## Students

### R-12 — No student master

There is no student table. Student identity is a roll string plus denormalised name/email/branch fields; duplicate or missing rolls are possible.

- **Applies to:** `public.student_branch_campus`, `public.offer_students`, `public.job_placed_students`, `INT-010`
- **Status:** DOCUMENTED
- **Source:** `DATABASE_OVERVIEW; schema`

## Statistics

### R-13 — Per-head statistics

Placement percentages/medians use one best package per student head, not one row per offer/mapping.

- **Applies to:** `public.offer_students`, `public.job_placed_students`, `INT-012`
- **Status:** DOCUMENTED
- **Source:** `CHATBOT_KNOWLEDGE_MAP §2; branch stats`

### R-14 — Package distribution

Distribution/timeline arrays come from the branch-stats contract; do not recompute a conflicting median from a different row grain.

- **Applies to:** `INT-012`, `INT-013`, `INT-014`
- **Status:** DOCUMENTED
- **Source:** `fn_api_select_branch_stats_v1`

## Notices

### R-16 — Notice status

Notices are written with status 'Active'; notices are announcements, not placements.

- **Applies to:** `public.notices`, `INT-015`
- **Status:** DOCUMENTED
- **Source:** `fn_api_post_notice_v001; fn_api_select_notices_v1`

## Email

### R-17 — Canonical email only

The email-notice browser surfaces is_canonical = true only. Duplicates/revisions remain for audit; there is no unique constraint guaranteeing one canonical per cluster.

- **Applies to:** `public.emails`, `INT-016`
- **Status:** DOCUMENTED
- **Source:** `CHATBOT_KNOWLEDGE_MAP §3; schema`

### R-18 — Email classification is not a fact

classification/confidence come from the pipeline; the full vocabulary is not documented. Do not treat a classification as ground truth without the structured extraction.

- **Applies to:** `public.emails`, `INT-016`
- **Status:** DOCUMENTED
- **Source:** `DOCUMENTATION_GAPS; schema`

## Events

### R-19 — Shortlist ≠ placement ≠ rejection

Shortlist/rejection rows record what mail announced. A placement is only a job_placed_students mapping; absence of an event is not proof of rejection.

- **Applies to:** `public.shortlist_events`, `public.shortlist_students`, `public.student_placement_events`, `INT-018`, `INT-019`, `INT-038`
- **Status:** DOCUMENTED
- **Source:** `BUSINESS_LOGIC §6; CHATBOT_KNOWLEDGE_MAP`

### R-20 — Event vocabularies incomplete

event_type/normalized_status/stage values are not exhaustively documented. Filter known values and surface unknowns rather than guessing.

- **Applies to:** `public.student_placement_events`, `public.shortlist_events`
- **Status:** DOCUMENTED
- **Source:** `DOCUMENTATION_GAPS`

## Documents

### R-21 — Documents are metadata

The DB stores document metadata/path; the binary is on disk. Never expose an arbitrary server path to a client.

- **Applies to:** `public.jobdocuments`, `INT-020`
- **Status:** DOCUMENTED
- **Source:** `jobdocuments; SECURITY_AND_DATA_QUALITY`

## Jobs

### R-22 — Hiring-flow order

jobhiringflows.sequence is text; cast for numeric ordering. It describes the job's process, not a student's progress.

- **Applies to:** `public.jobhiringflows`, `INT-023`
- **Status:** DOCUMENTED
- **Source:** `schema; fn_api_select_jobdetail_v1`

## Seasons

### R-23 — Season isolation

Live data is in public (202627); archive data is in hist (202526). No union, shared id space or FK crosses seasons. A live jobId cannot resolve in the archive.

- **Applies to:** `public.*`, `hist.*`, `INT-024`, `INT-030`
- **Status:** DOCUMENTED
- **Source:** `BUSINESS_LOGIC §1; SESSION_ARCHITECTURE §1`

### R-24 — Archive is static

hist is a frozen snapshot unless an import is run. Do not present archive counts as current.

- **Applies to:** `hist.*`
- **Status:** DOCUMENTED
- **Source:** `DATABASE_OVERVIEW; SESSION_ARCHITECTURE`

## Archive

### R-25 — Hired-without-posting is archive-specific

fn_hist_hired_no_posting_v1 identifies archive companies with placements but no recorded posting; it is not a live-data quality claim.

- **Applies to:** `INT-029`
- **Status:** DOCUMENTED
- **Source:** `fn_hist_hired_no_posting_v1`

## Freshness

### R-26 — Freshness

The docs are a 2026-11-12 snapshot. Live row counts and sizes drift; quote the snapshot date and use as-of wording.

- **Applies to:** `all`
- **Status:** DOCUMENTED
- **Source:** `COMPLETE_TABLE_CATALOG header; COMPLETENESS_VERIFICATION`

## Data quality

### R-27 — No cross-source certainty

Email extraction, company normalisation and role matching are heuristics. State confidence and link to evidence rather than presenting a derived label as a legal/HR fact.

- **Applies to:** `all derived tables`
- **Status:** DOCUMENTED
- **Source:** `SECURITY_AND_DATA_QUALITY; BUSINESS_LOGIC`

## Security

### R-28 — Admin boundary

Admin/worker tables and write/delete functions are not part of the anonymous public chatbot scope. Public answers must not expose usernames, logs, raw mail or PII.

- **Applies to:** `admin_*`, `gmail*`, `emailextractions`, `studentplacements`
- **Status:** DOCUMENTED
- **Source:** `SECURITY_AND_DATA_QUALITY; SESSION_ARCHITECTURE`

### R-29 — Writes are admin-only

Sync/upsert functions write data. They require admin authorization and explicit intent; a question like 'refresh placements' is not an anonymous read.

- **Applies to:** `fn_api_sync_*`, `fn_refresh_*`, `fn_api_post_*`, `fn_api_insert_*`
- **Status:** DOCUMENTED
- **Source:** `function catalog; API auth`

### R-30 — Destructive operations need approval

Delete-all functions are destructive and shared-admin-scoped. Never execute them from a chatbot or agent without explicit human approval and a backup.

- **Applies to:** `fn_api_delete_all_*`, `fn_api_worker_log_prune_v1`
- **Status:** DOCUMENTED
- **Source:** `SECURITY_AND_DATA_QUALITY S1; function catalog`

## Unsupported

### R-31 — No applications

There is no application/registration table or endpoint. The system ingests mail and syncs a catalogue; it does not track student applications.

- **Applies to:** `INT-036`
- **Status:** DOCUMENTED
- **Source:** `DOCUMENTATION_GAPS; schema inventory`

### R-32 — Skills unavailable

public.jobskills is empty at snapshot, so skill-requirement questions are unsupported. Do not infer skills from free-text JDs.

- **Applies to:** `public.jobskills`, `INT-037`
- **Status:** DOCUMENTED
- **Source:** `COMPLETE_TABLE_CATALOG jobskills`

### R-33 — No predictions

The KB has no documented predictive model, student CGPA history or application funnel per student. It must not invent placement probabilities.

- **Applies to:** `INT-039`
- **Status:** DOCUMENTED
- **Source:** `DOCUMENTATION_GAPS`
