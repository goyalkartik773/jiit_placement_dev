# Eligibility Rules

**Domain ID:** `eligibility`  
**Module:** Eligibility  
**Purpose:** Recorded eligibility marks, eligible courses and gender rules for each job, evaluated deterministically by the API.

## Tables

- [`public.jobeligibilities`](../../tables/individual_table_files/public__jobeligibilities.md) — Per-job eligibility marks (level + criteria text + status) synced from Superset; input to the eligibility dashboard and chatbot.
- [`public.jobeligibilitycourses`](../../tables/individual_table_files/public__jobeligibilitycourses.md) — Eligible course names per job (large: 1,192 rows / 353 MB because of wide text payloads).
- [`public.jobgenders`](../../tables/individual_table_files/public__jobgenders.md) — Gender rule per job (large table, 432 rows / 120 MB).

## Functions

- [`fn_api_post_jobeligibility_v001`](../../functions/individual_function_files/public__fn_api_post_jobeligibility_v001.md) — WRITE; stores one eligibility mark per (job, level); `_criteria` arrives as text and is cast to numeric.
- [`fn_api_post_jobeligibilitycourse_v001`](../../functions/individual_function_files/public__fn_api_post_jobeligibilitycourse_v001.md) — WRITE; Definition documented; purpose not separately described.
- [`fn_api_post_jobgender_v001`](../../functions/individual_function_files/public__fn_api_post_jobgender_v001.md) — WRITE; Definition documented; purpose not separately described.

## Answerable questions

- Am I eligible for company X with CGPA 7?
- Which courses are eligible for this job?
- What class X/XII cutoff does this job require?
- Is there a gender restriction?

## Boundaries and cautions

- Only recorded criteria are evaluated; no backlog, graduation-year or application logic exists.
- criteria > 10 is a percentage; <= 10 is CGPA on the 10-point scale; 0 means no bar.
- A missing course list is not proof that every course is eligible.

## Rules that apply

- **R-08 Eligibility criterion units:** jobeligibilities.criteria > 10 means percentage; <= 10 means CGPA on 10-point scale; 0 means no bar.
- **R-09 Missing eligibility is unknown:** Only stored criteria are evaluated. A missing course/gender/criterion is UNKNOWN, never automatically a pass. No backlog or graduation-year rule exists.

## Relevant join paths

- **JP-05 Job detail children:** public.jobs → public.jobeligibilities → public.jobeligibilitycourses → public.jobgenders → public.jobhiringflows → public.jobdocuments; `jobs.id = child.sysjobuuid` (logical)

## Source references

- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/COMPLETE_TABLE_CATALOG.md`
- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md`
- `docs/system-audit/BUSINESS_LOGIC.md`, `TABLE_RELATIONSHIPS.md`, `CHATBOT_KNOWLEDGE_MAP.md`
