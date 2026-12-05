# Business Domain Catalog

The database is organised into ten business domains. Domains are a retrieval aid, not a physical schema boundary.

| ID | Domain | Primary tables | Primary functions |
|---|---|---|---|
| `placements` | Placement Outcomes & Offers | `public.job_placed_students`, `public.offer_students`, `public.offers` | `fn_api_select_company_placements_v1`, `fn_api_select_student_search_v1`, `fn_api_select_branch_stats_v1`… |
| `jobs_catalogue` | Job Catalogue & Hiring Drives | `public.jobs`, `public.jobdocuments`, `public.jobhiringflows`, `public.jobskills` | `fn_api_select_jobs_v1`, `fn_api_select_jobdetail_v1`, `fn_api_count_jobs_v001`… |
| `eligibility` | Eligibility Rules | `public.jobeligibilities`, `public.jobeligibilitycourses`, `public.jobgenders` | `fn_api_post_jobeligibility_v001`, `fn_api_post_jobeligibilitycourse_v001`, `fn_api_post_jobgender_v001` |
| `companies` | Company Identity & Rollups | `public.companies` | `fn_api_select_company_placements_v1`, `fn_norm_company_v1`, `fn_api_hist_company_v1`… |
| `student_events` | Shortlists, Funnel & Student Events | `public.shortlist_events`, `public.shortlist_students`, `public.funnel_counts`, `public.student_placement_events` | `fn_api_select_email_notices_v1`, `fn_api_select_email_notice_detail_v1` |
| `students_analytics` | Student Directory & Analytics | `public.student_branch_campus`, `public.job_placed_students`, `public.offer_students`, `public.offers`… | `fn_api_select_student_search_v1`, `fn_api_select_branch_stats_v1`, `fn_refresh_student_branch_campus_v1`… |
| `notices_email` | Notices & Email Intelligence | `public.notices`, `public.emails`, `public.email_attachments`, `public.opportunities` | `fn_api_select_notices_v1`, `fn_api_select_email_notices_v1`, `fn_api_select_email_notice_detail_v1` |
| `ingestion_operations` | Ingestion, Workers & Admin Operations | `public.gmailmessages`, `public.gmailattachments`, `public.emailextractions`, `public.admin_script_runs`… | `fn_api_insert_gmailmessage_v001`, `fn_api_insert_gmailattachment_v001`, `fn_api_update_gmailmessage_status_v001`… |
| `historical_archive` | Historical Season Archive (2025-26) | `hist.seasons`, `hist.companies`, `hist.jobs`, `hist.offers`… | `fn_api_hist_company_v1`, `fn_api_hist_students_v1`, `fn_api_hist_branchstats_v1`… |
| `test_and_backup` | Test Fixtures & Backup Tables | `app_test.companies`, `app_test.email_attachments`, `app_test.emails`, `app_test.funnel_counts`… |  |

## How to use domains

Use the domain to narrow candidate tables, then load the specific table and intent chunks. Do not assume a table belongs only to one domain: `job_placed_students` is both a placement outcome and a student-analytics input; `emails` is both a notice source and an evidence link.

Individual domain files are in `business_domains/individual_domain_files/`.
