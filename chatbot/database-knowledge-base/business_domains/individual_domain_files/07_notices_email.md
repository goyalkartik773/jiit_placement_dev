# Notices & Email Intelligence

**Domain ID:** `notices_email`  
**Module:** Notices  
**Purpose:** Placement-cell notices and the canonical email record: classifications, opportunities, shortlist events and public notice detail.

## Tables

- [`public.notices`](../../tables/individual_table_files/public__notices.md) — Placement-cell notices synced from Superset (unique supersetidentifier, title, content, author, posted date).
- [`public.emails`](../../tables/individual_table_files/public__emails.md) — Canonical pipeline email: Gmail/thread ids, sender/recipients, subject, bodies, classification and confidence, canonical/dedup/revision links, processing status. Central fact table of the ingestion model.
- [`public.email_attachments`](../../tables/individual_table_files/public__email_attachments.md) — One row per attachment of a pipeline email (path, mime type, size, extracted text). FK email_id -> emails(id) ON DELETE CASCADE.
- [`public.opportunities`](../../tables/individual_table_files/public__opportunities.md) — Opportunity/event rows extracted from emails (job postings, deadlines, eligibility, stages, links, team rules). Linked to emails and companies.

## Functions

- [`fn_api_select_notices_v1`](../../functions/individual_function_files/public__fn_api_select_notices_v1.md) — READ_ONLY; paginated notice feed, optional free-text search over title/content, newest first.
- [`fn_api_select_email_notices_v1`](../../functions/individual_function_files/public__fn_api_select_email_notices_v1.md) — READ_ONLY; the email-notice browser.
- [`fn_api_select_email_notice_detail_v1`](../../functions/individual_function_files/public__fn_api_select_email_notice_detail_v1.md) — READ_ONLY; one canonical email with its attachment metadata, funnel rounds and shortlisted students.

## Answerable questions

- Show the latest notices.
- Any shortlist/offer emails?
- What did company X announce?
- Show attachments for a notice.

## Boundaries and cautions

- Only canonical emails are surfaced; duplicates remain for audit.
- Email bodies are raw mail content and can contain PII; the chatbot should not quote them wholesale.
- A notice is not proof of a placement; use job_placed_students for outcomes.

## Rules that apply

- **R-15 Mapping time vs mail time:** job_placed_students.placed_at is the mapping timestamp, not necessarily the offer-mail date. Mail-year questions use emails.received_at.
- **R-16 Notice status:** Notices are written with status 'Active'; notices are announcements, not placements.
- **R-17 Canonical email only:** The email-notice browser surfaces is_canonical = true only. Duplicates/revisions remain for audit; there is no unique constraint guaranteeing one canonical per cluster.
- **R-18 Email classification is not a fact:** classification/confidence come from the pipeline; the full vocabulary is not documented. Do not treat a classification as ground truth without the structured extraction.

## Relevant join paths

- **JP-02 Placement → offer email:** public.job_placed_students → public.emails; `job_placed_students.offer_email_id = emails.id` (FK CASCADE)
- **JP-06 Email → shortlist → students:** public.emails → public.shortlist_events → public.shortlist_students; `emails.id = shortlist_events.email_id; shortlist_events.id = shortlist_students.shortlist_event_id` (FK)
- **JP-07 Email → funnel/round counts:** public.emails → public.funnel_counts → public.companies; `emails.id = funnel_counts.email_id; funnel_counts.company_id = companies.id` (FK)
- **JP-08 Email → opportunity:** public.emails → public.opportunities → public.companies; `emails.id = opportunities.email_id; opportunities.company_id = companies.id` (FK)
- **JP-09 Raw Gmail reconciliation:** public.gmailmessages → public.gmailattachments → public.emailextractions → public.emails; `gmailmessages.gmailmessageid = emails.gmail_message_id; gmailmessages.id = child.sysgmailmessageuuid` (logical)

## Source references

- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/COMPLETE_TABLE_CATALOG.md`
- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md`
- `docs/system-audit/BUSINESS_LOGIC.md`, `TABLE_RELATIONSHIPS.md`, `CHATBOT_KNOWLEDGE_MAP.md`
