# Verified Relationships (Enforced Foreign Keys)

These 18 relationships are **physically enforced** by PostgreSQL foreign keys. They are all in `public`; `hist` has no FKs.

| ID | Constraint | Child | Parent | ON DELETE |
|---|---|---|---|---|
| `FK-01` | `fk_email_attachments_email_id_emails` | `public.email_attachments(email_id)` | `public.emails(id)` | CASCADE |
| `FK-02` | `fk_emails_dedup_of_emails` | `public.emails(dedup_of)` | `public.emails(id)` | SET NULL |
| `FK-03` | `fk_emails_revision_of_emails` | `public.emails(revision_of)` | `public.emails(id)` | SET NULL |
| `FK-04` | `fk_funnel_counts_company_id_companies` | `public.funnel_counts(company_id)` | `public.companies(id)` | SET NULL |
| `FK-05` | `fk_funnel_counts_email_id_emails` | `public.funnel_counts(email_id)` | `public.emails(id)` | CASCADE |
| `FK-06` | `fk_job_placed_students_emails` | `public.job_placed_students(offer_email_id)` | `public.emails(id)` | CASCADE |
| `FK-07` | `fk_job_placed_students_jobs` | `public.job_placed_students(job_id)` | `public.jobs(id)` | CASCADE |
| `FK-08` | `fk_offer_students_offer_id_offers` | `public.offer_students(offer_id)` | `public.offers(id)` | CASCADE |
| `FK-09` | `fk_offers_company_id_companies` | `public.offers(company_id)` | `public.companies(id)` | SET NULL |
| `FK-10` | `fk_offers_email_id_emails` | `public.offers(email_id)` | `public.emails(id)` | CASCADE |
| `FK-11` | `fk_opportunities_company_id_companies` | `public.opportunities(company_id)` | `public.companies(id)` | SET NULL |
| `FK-12` | `fk_opportunities_email_id_emails` | `public.opportunities(email_id)` | `public.emails(id)` | CASCADE |
| `FK-13` | `fk_opportunities_is_revision_of_emails` | `public.opportunities(is_revision_of)` | `public.emails(id)` | SET NULL |
| `FK-14` | `fk_shortlist_events_company_id_companies` | `public.shortlist_events(company_id)` | `public.companies(id)` | SET NULL |
| `FK-15` | `fk_shortlist_events_email_id_emails` | `public.shortlist_events(email_id)` | `public.emails(id)` | CASCADE |
| `FK-16` | `fk_shortlist_students_shortlist_event_id_shortlist_events` | `public.shortlist_students(shortlist_event_id)` | `public.shortlist_events(id)` | CASCADE |
| `FK-17` | `fk_student_placement_events_company_id_companies` | `public.student_placement_events(company_id)` | `public.companies(id)` | SET NULL |
| `FK-18` | `fk_student_placement_events_email_id_emails` | `public.student_placement_events(email_id)` | `public.emails(id)` | CASCADE |

## Cardinalities guaranteed by constraints

| Parent | Child | Cardinality |
|---|---|---|
| `public.emails.id` | `public.email_attachments.email_id` | 1 : 0..n |
| `public.emails.id` | `public.emails.dedup_of` | 1 : 0..n |
| `public.emails.id` | `public.emails.revision_of` | 1 : 0..n |
| `public.companies.id` | `public.funnel_counts.company_id` | 1 : 0..n |
| `public.emails.id` | `public.funnel_counts.email_id` | 1 : 0..n |
| `public.emails.id` | `public.job_placed_students.offer_email_id` | 1 : 0..n |
| `public.jobs.id` | `public.job_placed_students.job_id` | 1 : 0..n |
| `public.offers.id` | `public.offer_students.offer_id` | 1 : 0..n |
| `public.companies.id` | `public.offers.company_id` | 1 : 0..n |
| `public.emails.id` | `public.offers.email_id` | 1 : 0..n |
| `public.companies.id` | `public.opportunities.company_id` | 1 : 0..n |
| `public.emails.id` | `public.opportunities.email_id` | 1 : 0..n |
| `public.emails.id` | `public.opportunities.is_revision_of` | 1 : 0..n |
| `public.companies.id` | `public.shortlist_events.company_id` | 1 : 0..n |
| `public.emails.id` | `public.shortlist_events.email_id` | 1 : 0..n |
| `public.shortlist_events.id` | `public.shortlist_students.shortlist_event_id` | 1 : 0..n |
| `public.companies.id` | `public.student_placement_events.company_id` | 1 : 0..n |
| `public.emails.id` | `public.student_placement_events.email_id` | 1 : 0..n |

## Non-PK unique indexes (10)

Primary-key indexes are unique by definition and are listed with each table instead; they are not repeated here.

| Table | Index / key | Columns | Kind |
|---|---|---|---|
| `public.companies` | `ix_companies_name` | — | unique secondary index |
| `public.emailextractions` | `ix_emailextractions_sysgmailmessageuuid` | — | unique secondary index |
| `public.emails` | `ix_emails_gmail_message_id` | — | unique secondary index |
| `public.gmailattachments` | `ix_gmailattachments_gmailattachmentid` | — | unique secondary index |
| `public.gmailmessages` | `ix_gmailmessages_gmailmessageid` | — | unique secondary index |
| `public.job_placed_students` | `uq_job_placed_students` | `job_id`, `student_roll_no` | unique constraint |
| `public.jobdocuments` | `IX_JobDocuments_DocumentIdentifier` | — | unique secondary index |
| `public.jobs` | `IX_Jobs_SuperSetJobIdentifier` | — | unique secondary index |
| `public.notices` | `IX_Notices_SuperSetIdentifier` | — | unique secondary index |
| `public.student_placement_events` | `uq_student_placement_events_email` | `email_id`, `roll_no`, `event_type` | unique constraint |

> `companies.name` is unique as **raw text**. The canonical key `fn_norm_company_v1(name)` is **not** unique. A unique Gmail/message/offer key does not guarantee one business entity per real-world event; duplicates can still enter via different source keys.

## What the FKs do not cover

- Job → eligibility/courses/gender/hiring-flow/skills/documents (`sysjobuuid`) — logical only.
- Company normalisation across `jobs`, `job_placed_students`, `offers`, `hist.*` — logical only.
- Roll → `student_branch_campus` — logical only.
- Gmail message/attachment/extraction reconciliation — logical only.
- All `hist` relationships — logical only.
- `offers.role` → `jobs.jobprofile` — a scored match, not a relational key.

See `inferred_relationships.md` for evidence and confidence.
