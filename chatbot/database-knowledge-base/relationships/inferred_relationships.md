# Inferred / Logical Relationships

These links are **not foreign keys**. They are inferred from documented function bodies, column names and business flows. Treat them as join guidance, not referential guarantees. Orphan rows, NULLs and text drift are possible.

| ID | Left | Right | Via | Confidence | Evidence / caveat |
|---|---|---|---|---|---|
| `IR-01` | `public.jobs.company` | `public.companies.name` | `fn_norm_company_v1(jobs.company) = fn_norm_company_v1(companies.name)` | HIGH | BUSINESS_LOGIC §4 and fn_api_select_company_placements_v1 join live jobs to companies through the normaliser. No FK exists. Normalisation can collapse distinct raw names; not a referential guarantee. |
| `IR-02` | `public.jobs.id` | `public.jobeligibilities.sysjobuuid` | `jobs.id = jobeligibilities.sysjobuuid` | HIGH | Column name sysjobuuid and fn_api_select_jobdetail_v1 reads both tables. No FK. Orphan child rows are possible. |
| `IR-03` | `public.jobs.id` | `public.jobeligibilitycourses.sysjobuuid` | `jobs.id = jobeligibilitycourses.sysjobuuid` | HIGH | fn_api_select_jobdetail_v1 and post functions. No FK.  |
| `IR-04` | `public.jobs.id` | `public.jobgenders.sysjobuuid` | `jobs.id = jobgenders.sysjobuuid` | HIGH | fn_api_select_jobdetail_v1 and fn_api_post_jobgender_v001. No FK.  |
| `IR-05` | `public.jobs.id` | `public.jobhiringflows.sysjobuuid` | `jobs.id = jobhiringflows.sysjobuuid` | HIGH | fn_api_select_jobdetail_v1 and post function. No FK.  |
| `IR-06` | `public.jobs.id` | `public.jobskills.sysjobuuid` | `jobs.id = jobskills.sysjobuuid` | HIGH | Post function exists; table empty. No FK.  |
| `IR-07` | `public.jobs.id` | `public.jobdocuments.sysjobuuid` | `jobs.id = jobdocuments.sysjobuuid` | HIGH | fn_api_select_jobdetail_v1 returns document metadata; delete function reads this link. No FK.  |
| `IR-08` | `public.gmailmessages.gmailmessageid` | `public.emails.gmail_message_id` | `gmailmessages.gmailmessageid = emails.gmail_message_id` | HIGH | Unique keys on both sides and the pipeline reconciliation flow. No FK. A cached message may have no canonical email yet. |
| `IR-09` | `public.gmailmessages.id` | `public.gmailattachments.sysgmailmessageuuid` | `gmailmessages.id = gmailattachments.sysgmailmessageuuid` | HIGH | Insert attachment takes _sysgmailmessageuuid; no FK.  |
| `IR-10` | `public.gmailmessages.id` | `public.emailextractions.sysgmailmessageuuid` | `gmailmessages.id = emailextractions.sysgmailmessageuuid` | HIGH | Upsert key and detail function read. No FK.  |
| `IR-11` | `public.student_branch_campus.roll_no` | `public.job_placed_students.student_roll_no` | `roll_no = student_roll_no` | HIGH | Branch stats function joins the lookup to mappings. No FK. Unresolved rolls are absent; use LEFT JOIN. |
| `IR-12` | `public.student_branch_campus.roll_no` | `public.offer_students.roll_no` | `roll_no = roll_no` | HIGH | Student search/branch stats use offer rows and the lookup. No FK.  |
| `IR-13` | `public.student_branch_campus.roll_no` | `public.shortlist_students.roll_no` | `roll_no = roll_no` | MEDIUM | fn_refresh_student_branch_campus_v1 reads shortlist_students. No FK.  |
| `IR-14` | `public.job_placed_students.company_name` | `public.companies.name` | `fn_norm_company_v1(company_name) = fn_norm_company_v1(name)` | HIGH | Company rollups normalise both sides. No company_id on the mapping. Text redundancy can drift. |
| `IR-15` | `public.job_placed_students.company_name` | `public.jobs.company` | `fn_norm_company_v1(company_name) = fn_norm_company_v1(jobs.company)` | MEDIUM | Company placement function groups by normalised company. Company may have multiple jobs; this is a company-level link, not a job link. |
| `IR-16` | `public.offers.role` | `public.jobs.jobprofile` | `fn_norm_role_v1 + fn_role_job_score_v1` | MEDIUM | v2 sync matches offers to jobs by role score, not equality. No FK. This is a matching heuristic, not a relational join. Never use equality as a substitute. |
| `IR-17` | `public.emails.id` | `public.emails.thread_id` | `thread_id groups messages; no parent key` | MEDIUM | Gmail thread id column and ingestion model. No FK. Thread membership is not a parent-child guarantee. |
| `IR-18` | `public.emails.id` | `public.emails.cluster_key` | `cluster_key groups duplicates/revisions` | HIGH | Dedup/revision model in BUSINESS_LOGIC §3. No unique key.  |
| `IR-19` | `hist.jobs (season_id, job_id)` | `hist.job_eligibility (season_id, job_id)` | `season_id = season_id AND job_id = job_id` | HIGH | fn_api_hist_jobdetail_v1 and TABLE_RELATIONSHIPS. No FK.  |
| `IR-20` | `hist.jobs (season_id, job_id)` | `hist.job_eligibility_courses (season_id, job_id)` | `season_id = season_id AND job_id = job_id` | HIGH | Same archive detail contract. No FK.  |
| `IR-21` | `hist.offers.matched_job_id` | `hist.jobs.job_id` | `offers.season_id = jobs.season_id AND offers.matched_job_id = jobs.job_id` | LOW | Column name only; documented archive schema, not an enforced link. Treat as inferred; validate before relying on it. |
| `IR-22` | `hist.companies.company_key` | `hist.placed_students.company / hist.offers.company` | `company_key = normalised display company` | MEDIUM | Archive rollups key on company_key; raw archive rows carry display company. No FK. Exact archive normalisation rule is not fully documented. |
| `IR-23` | `hist.seasons.season_id` | `all hist tables.season_id` | `season_id = season_id` | HIGH | Season-keyed archive design and all hist PKs. No FK. Always filter season_id; do not cross-join seasons. |

## Rules for using inferred links

1. Never call an inferred link a foreign key or say it is enforced.
2. Use `LEFT JOIN` when the right side may be missing (especially student lookup and company registry).
3. For company identity, normalise both sides with `fn_norm_company_v1`; do not use raw equality as a substitute.
4. For role matching, use `fn_norm_role_v1`/`fn_role_job_score_v1`, not equality.
5. For archive joins, always include `season_id`; never cross seasons.
6. If an inferred link affects a numeric answer, state the assumption and offer the conservative alternative.
