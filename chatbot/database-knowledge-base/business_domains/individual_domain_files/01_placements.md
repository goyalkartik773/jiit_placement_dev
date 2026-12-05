# Placement Outcomes & Offers

**Domain ID:** `placements`  
**Module:** Placements  
**Purpose:** The public placement result: which student was mapped to which job, and the offer evidence behind that mapping.

## Tables

- [`public.job_placed_students`](../../tables/individual_table_files/public__job_placed_students.md) — THE placement mapping that feeds the public UI: one row per (job_id, roll number) with company/role/package and attribution to the offer email. Written only by fn_api_sync_offer_students_v2; deleted by fn_api_delete_all_placed_students_v001.
- [`public.offer_students`](../../tables/individual_table_files/public__offer_students.md) — Student-level offer membership extracted from email (roll, student, company, role, CTC, branch/campus). This is the INPUT of fn_api_sync_offer_students_v2, which projects it into job_placed_students.
- [`public.offers`](../../tables/individual_table_files/public__offers.md) — One row per offer batch found in an email (company, role, CTC total/raw/basis, stipend, employment type, offer date, confidence, method). Linked to emails (cascade) and companies (set null).

## Functions

- [`fn_api_select_company_placements_v1`](../../functions/individual_function_files/public__fn_api_select_company_placements_v1.md) — READ_ONLY; builds a per-company rollup.
- [`fn_api_select_student_search_v1`](../../functions/individual_function_files/public__fn_api_select_student_search_v1.md) — READ_ONLY; a `UNION ALL` of the *placed* view (mapping joined to job/offer) and the *offer-only* view (student with an offer but no mapping).
- [`fn_api_select_branch_stats_v1`](../../functions/individual_function_files/public__fn_api_select_branch_stats_v1.md) — READ_ONLY; the analytics engine.
- [`fn_api_select_placed_students_v1`](../../functions/individual_function_files/public__fn_api_select_placed_students_v1.md) — READ_ONLY; resolves the job then returns its roster from the mapping table; falls back to the offer row for fields the mapping does not carry; an unknown job returns `status` + empty list rather than an error.
- [`fn_api_sync_offer_students_v2`](../../functions/individual_function_files/public__fn_api_sync_offer_students_v2.md) — DESTRUCTIVE; the authoritative projector.
- [`fn_api_offer_sync_changes_v1`](../../functions/individual_function_files/public__fn_api_offer_sync_changes_v1.md) — READ_ONLY; reports what the sync changed during a run, so the admin UI can show a delta rather than re-reading the whole table.

## Answerable questions

- How many students were placed at company X?
- Which students were selected for job Y?
- What offers does roll 99XXXXXXXX have?
- What is the package/CTC for an offer?
- Which companies have the most placements?

## Boundaries and cautions

- A placement is a row in job_placed_students (a mapping), not a separate 'selection' state.
- The mapping is a 10-minute projection and can shrink after a re-sync.
- Offer CTC fields are extracted from mail; they are not a payroll record.

## Rules that apply

- **R-02 Mappings vs unique students:** job_placed_students is one row per job+student mapping. A student with two jobs counts twice in mappings and once in distinct students. Always state which count is used.
- **R-03 Company normalisation:** Cross-table company identity uses fn_norm_company_v1(name), not raw name equality. companies.name is unique raw text, but the normalised key is not unique.
- **R-06 Offer CTC basis:** offers.ctc_total is numeric rupees; offers.ctc_raw is text; ctc_basis records the basis. Do not compare it directly to jobs.package (LPA) without conversion.
- **R-07 Deadline boundaries:** Deadlines are timestamptz for jobs but date for offers. 'This week'/'today' requires an explicit timezone and boundary; a NULL deadline is not classifiable as open without a business decision.
- **R-11 Placement projection can shrink:** job_placed_students is rebuilt by v2 sync (insert and delete); counts are as-of the last sync and can decrease.
- **R-12 No student master:** There is no student table. Student identity is a roll string plus denormalised name/email/branch fields; duplicate or missing rolls are possible.
- **R-13 Per-head statistics:** Placement percentages/medians use one best package per student head, not one row per offer/mapping.
- **R-15 Mapping time vs mail time:** job_placed_students.placed_at is the mapping timestamp, not necessarily the offer-mail date. Mail-year questions use emails.received_at.

## Relevant join paths

- **JP-01 Job → placements → students:** public.jobs → public.job_placed_students → public.student_branch_campus; `jobs.id = job_placed_students.job_id; student_branch_campus.roll_no = job_placed_students.student_roll_no` (FK + logical)
- **JP-02 Placement → offer email:** public.job_placed_students → public.emails; `job_placed_students.offer_email_id = emails.id` (FK CASCADE)
- **JP-03 Offer → students → company:** public.offers → public.offer_students → public.companies; `offers.id = offer_students.offer_id; offers.company_id = companies.id` (FK)

## Source references

- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/COMPLETE_TABLE_CATALOG.md`
- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md`
- `docs/system-audit/BUSINESS_LOGIC.md`, `TABLE_RELATIONSHIPS.md`, `CHATBOT_KNOWLEDGE_MAP.md`
