# Student Directory & Analytics

**Domain ID:** `students_analytics`  
**Module:** Placements  
**Purpose:** Student-level search, roll-to-branch/campus resolution and the per-head statistics the public dashboards use.

## Tables

- [`public.student_branch_campus`](../../tables/individual_table_files/public__student_branch_campus.md) — Roll-number lookup table giving branch, campus and batch year; rebuilt by fn_refresh_student_branch_campus_v1 and used to attribute placed students.
- [`public.job_placed_students`](../../tables/individual_table_files/public__job_placed_students.md) — THE placement mapping that feeds the public UI: one row per (job_id, roll number) with company/role/package and attribution to the offer email. Written only by fn_api_sync_offer_students_v2; deleted by fn_api_delete_all_placed_students_v001.
- [`public.offer_students`](../../tables/individual_table_files/public__offer_students.md) — Student-level offer membership extracted from email (roll, student, company, role, CTC, branch/campus). This is the INPUT of fn_api_sync_offer_students_v2, which projects it into job_placed_students.
- [`public.offers`](../../tables/individual_table_files/public__offers.md) — One row per offer batch found in an email (company, role, CTC total/raw/basis, stipend, employment type, offer date, confidence, method). Linked to emails (cascade) and companies (set null).
- [`public.emails`](../../tables/individual_table_files/public__emails.md) — Canonical pipeline email: Gmail/thread ids, sender/recipients, subject, bodies, classification and confidence, canonical/dedup/revision links, processing status. Central fact table of the ingestion model.

## Functions

- [`fn_api_select_student_search_v1`](../../functions/individual_function_files/public__fn_api_select_student_search_v1.md) — READ_ONLY; a `UNION ALL` of the *placed* view (mapping joined to job/offer) and the *offer-only* view (student with an offer but no mapping).
- [`fn_api_select_branch_stats_v1`](../../functions/individual_function_files/public__fn_api_select_branch_stats_v1.md) — READ_ONLY; the analytics engine.
- [`fn_refresh_student_branch_campus_v1`](../../functions/individual_function_files/public__fn_refresh_student_branch_campus_v1.md) — WRITE; rebuilds the roll→branch/campus/batch lookup from every roll observed in the pipeline plus the deterministic roll mapper; records `batch_year` and `updated_at`.
- [`fn_branch_from_roll_v1`](../../functions/individual_function_files/public__fn_branch_from_roll_v1.md) — PURE; deterministic roll→branch mapper.
- [`fn_batch_year_from_roll_v1`](../../functions/individual_function_files/public__fn_batch_year_from_roll_v1.md) — PURE; strips non-digits; rejects alphabetic rolls; MTech `24…` wins over the JUIT 9-digit rule; `99…` prefix is stripped only when a real roll remains; year = `2000 + first two digits`, accepted only in **2015-2035**; otherwise `NULL`.
- [`fn_campus_from_roll_v1`](../../functions/individual_function_files/public__fn_campus_from_roll_v1.md) — PURE; maps roll prefixes to JIIT campuses (Sector 62 vs Sector 128); 10-digit `99…` rolls resolve to Sector 128; non-numeric rolls return `NULL`.
- [`fn_campus_resolved_v1`](../../functions/individual_function_files/public__fn_campus_resolved_v1.md) — PURE; when the pipeline recorded a campus/“cell” string (e.g.

## Answerable questions

- Show roll 99XXXXXXXX.
- What is the branch-wise placement percentage?
- What is the median package?
- How many unique students are placed?
- Which branch does this roll belong to?

## Boundaries and cautions

- There is no student master table; identity is the roll string with denormalised name/email.
- Stats use one best package per head, never one row per offer.
- Branch/campus can be inferred from roll; unresolved rolls yield NULL.

## Rules that apply

- **R-02 Mappings vs unique students:** job_placed_students is one row per job+student mapping. A student with two jobs counts twice in mappings and once in distinct students. Always state which count is used.
- **R-03 Company normalisation:** Cross-table company identity uses fn_norm_company_v1(name), not raw name equality. companies.name is unique raw text, but the normalised key is not unique.
- **R-06 Offer CTC basis:** offers.ctc_total is numeric rupees; offers.ctc_raw is text; ctc_basis records the basis. Do not compare it directly to jobs.package (LPA) without conversion.
- **R-07 Deadline boundaries:** Deadlines are timestamptz for jobs but date for offers. 'This week'/'today' requires an explicit timezone and boundary; a NULL deadline is not classifiable as open without a business decision.
- **R-11 Placement projection can shrink:** job_placed_students is rebuilt by v2 sync (insert and delete); counts are as-of the last sync and can decrease.
- **R-12 No student master:** There is no student table. Student identity is a roll string plus denormalised name/email/branch fields; duplicate or missing rolls are possible.
- **R-13 Per-head statistics:** Placement percentages/medians use one best package per student head, not one row per offer/mapping.
- **R-15 Mapping time vs mail time:** job_placed_students.placed_at is the mapping timestamp, not necessarily the offer-mail date. Mail-year questions use emails.received_at.
- **R-17 Canonical email only:** The email-notice browser surfaces is_canonical = true only. Duplicates/revisions remain for audit; there is no unique constraint guaranteeing one canonical per cluster.
- **R-18 Email classification is not a fact:** classification/confidence come from the pipeline; the full vocabulary is not documented. Do not treat a classification as ground truth without the structured extraction.

## Relevant join paths

- **JP-01 Job → placements → students:** public.jobs → public.job_placed_students → public.student_branch_campus; `jobs.id = job_placed_students.job_id; student_branch_campus.roll_no = job_placed_students.student_roll_no` (FK + logical)
- **JP-02 Placement → offer email:** public.job_placed_students → public.emails; `job_placed_students.offer_email_id = emails.id` (FK CASCADE)
- **JP-03 Offer → students → company:** public.offers → public.offer_students → public.companies; `offers.id = offer_students.offer_id; offers.company_id = companies.id` (FK)
- **JP-06 Email → shortlist → students:** public.emails → public.shortlist_events → public.shortlist_students; `emails.id = shortlist_events.email_id; shortlist_events.id = shortlist_students.shortlist_event_id` (FK)
- **JP-07 Email → funnel/round counts:** public.emails → public.funnel_counts → public.companies; `emails.id = funnel_counts.email_id; funnel_counts.company_id = companies.id` (FK)
- **JP-08 Email → opportunity:** public.emails → public.opportunities → public.companies; `emails.id = opportunities.email_id; opportunities.company_id = companies.id` (FK)
- **JP-09 Raw Gmail reconciliation:** public.gmailmessages → public.gmailattachments → public.emailextractions → public.emails; `gmailmessages.gmailmessageid = emails.gmail_message_id; gmailmessages.id = child.sysgmailmessageuuid` (logical)

## Source references

- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/COMPLETE_TABLE_CATALOG.md`
- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md`
- `docs/system-audit/BUSINESS_LOGIC.md`, `TABLE_RELATIONSHIPS.md`, `CHATBOT_KNOWLEDGE_MAP.md`
