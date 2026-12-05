# `public.emails`

> **Object ID:** `TBL-public-emails` | **Domain:** `notices_email` | **Entity:** Canonical pipeline email  
> **Verification:** VERIFIED (schema) | **Snapshot:** 747 rows / 13 MB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.emails')`

## Purpose

Canonical pipeline email: Gmail/thread ids, sender/recipients, subject, bodies, classification and confidence, canonical/dedup/revision links, processing status. Central fact table of the ingestion model.

## Business entity and domain

This table represents **Canonical pipeline email** in the **notices_email** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | character varying(32) | no | — | Surrogate identifier for the canonical pipeline email; used by child extraction rows and offer email attribution. | DOCUMENTED |
| 2 | `gmail_message_id` | character varying(64) | no | — | Gmail API message identifier; unique and used to reconcile the normalized email with the raw gmailmessages cache. | DOCUMENTED |
| 3 | `thread_id` | character varying(64) | yes | — | Gmail thread grouping identifier. Messages in one thread share it; it is not an FK. | DOCUMENTED |
| 4 | `message_id_header` | character varying(512) | yes | — | Attribute `message_id_header` of a canonical pipeline email. The source documents the name/type but not a separate business definition; treat it as message id header and verify before use. | UNKNOWN |
| 5 | `in_reply_to` | character varying(512) | yes | — | Attribute `in_reply_to` of a canonical pipeline email. The source documents the name/type but not a separate business definition; treat it as in reply to and verify before use. | UNKNOWN |
| 6 | `source_group` | character varying(255) | yes | — | Mailbox/source-group name from which the message was ingested. | DOCUMENTED |
| 7 | `source_group_email` | character varying(255) | yes | — | Email address/contact field for the canonical pipeline email; may contain PII. | DOCUMENTED |
| 8 | `sender` | text | yes | — | Display name/address of the sender as recorded in the mail. | DOCUMENTED |
| 9 | `sender_email` | character varying(320) | yes | — | Email address of the sender. | DOCUMENTED |
| 10 | `recipient` | text | yes | — | Recipient header text (may contain multiple addresses). | DOCUMENTED |
| 11 | `cc` | text | yes | — | CC header text, if present. | DOCUMENTED |
| 12 | `subject` | text | no | — | Subject line of the email; used by the notice browser search. | DOCUMENTED |
| 13 | `received_raw` | text | yes | — | Attribute `received_raw` of a canonical pipeline email. The source documents the name/type but not a separate business definition; treat it as received raw and verify before use. | UNKNOWN |
| 14 | `received_at` | timestamp with time zone | yes | — | When the email arrived (UTC timestamptz). The chatbot uses the offer-mail arrival year for year questions, not the academic season. | DOCUMENTED |
| 15 | `body_text` | text | no | — | Plain-text body of the email. Raw mail content; may contain PII and large text. | DOCUMENTED |
| 16 | `body_html` | text | yes | — | HTML body of the email, where available. | DOCUMENTED |
| 17 | `body_clean` | text | yes | — | Cleaned/normalised body text used by extraction. | DOCUMENTED |
| 18 | `snippet` | text | yes | — | Short preview/snippet of the email. | DOCUMENTED |
| 19 | `has_attachments` | boolean | no | — | Boolean flag indicating whether the email has attachments. | DOCUMENTED |
| 20 | `label_ids` | json | no | — | Attribute `label_ids` of a canonical pipeline email. The source documents the name/type but not a separate business definition; treat it as label ids and verify before use. | UNKNOWN |
| 21 | `cluster_key` | character varying(600) | yes | — | Attribute `cluster_key` of a canonical pipeline email. The source documents the name/type but not a separate business definition; treat it as cluster key and verify before use. | UNKNOWN |
| 22 | `is_canonical` | boolean | no | — | Whether this email is the canonical representative of its duplicate/revision cluster. Only canonical emails are surfaced in the email-notice browser. | DOCUMENTED |
| 23 | `dedup_of` | character varying(32) | yes | — | Self-FK pointing to the email this row duplicates. ON DELETE SET NULL. | DOCUMENTED |
| 24 | `revision_of` | character varying(32) | yes | — | Self-FK pointing to the earlier email this row revises. ON DELETE SET NULL. | DOCUMENTED |
| 25 | `classification` | character varying(64) | yes | — | Pipeline classification of the email (job/offer/shortlist/event/notice/irrelevant etc.). The notice browser facets by this value; the full vocabulary is not enumerated. | DOCUMENTED |
| 26 | `classification_confidence` | double precision | yes | — | Model/extractor confidence for the classification, as a double. | DOCUMENTED |
| 27 | `classification_signals` | json | no | — | Attribute `classification_signals` of a canonical pipeline email. The source documents the name/type but not a separate business definition; treat it as classification signals and verify before use. | UNKNOWN |
| 28 | `classification_method` | character varying(32) | yes | — | Extraction/detection method label for the canonical pipeline email; vocabulary not documented. | INFERRED |
| 29 | `processing_status` | character varying(16) | no | — | Pipeline processing state for the email (for example RECEIVED/PROCESSED/REVIEW_REQUIRED). Exact enum is not fully documented. | DOCUMENTED |
| 30 | `error_message` | text | yes | — | Free-text content field for the canonical pipeline email. | DOCUMENTED |
| 31 | `retry_count` | integer | no | — | Number of processing retries recorded for the email. | DOCUMENTED |
| 32 | `created_at` | timestamp with time zone | no | — | Creation timestamp for the canonical pipeline email row (UTC where documented). | DOCUMENTED |
| 33 | `updated_at` | timestamp with time zone | no | — | Last-update timestamp for the canonical pipeline email row (UTC where documented). | DOCUMENTED |

### Column constraints and notes

- **`id`** — character varying(32); NOT NULL; PRIMARY KEY: pk_emails - PRIMARY KEY (id)
- **`gmail_message_id`** — character varying(64); NOT NULL; UNIQUE index. Logical join to gmailmessages.gmailmessageid (no FK).; unique secondary index ix_emails_gmail_message_id (column inferred from the index name)
- **`thread_id`** — character varying(64); Nullable; logical grouping only.
- **`message_id_header`** — character varying(512); NULL
- **`in_reply_to`** — character varying(512); NULL
- **`source_group`** — character varying(255); NULL
- **`source_group_email`** — character varying(255); NULL
- **`sender`** — Nullable text; may contain PII.
- **`sender_email`** — character varying(320); Nullable; PII.
- **`recipient`** — Nullable text; PII.
- **`cc`** — Nullable text; PII.
- **`subject`** — NOT NULL text.
- **`received_raw`** — text; NULL
- **`received_at`** — timestamp with time zone; Nullable timestamptz; year logic must handle NULL.
- **`body_text`** — NOT NULL text; do not expose wholesale.
- **`body_html`** — text; Nullable; raw HTML.
- **`body_clean`** — text; NULL
- **`snippet`** — text; NULL
- **`has_attachments`** — boolean; NOT NULL
- **`label_ids`** — json; NOT NULL
- **`cluster_key`** — character varying(600); NULL
- **`is_canonical`** — NOT NULL boolean; no unique guarantee of one canonical per cluster.
- **`dedup_of`** — character varying(32); NULL; FOREIGN KEY: fk_emails_dedup_of_emails - FOREIGN KEY (dedup_of) REFERENCES emails(id) ON DELETE SET NULL
- **`revision_of`** — character varying(32); NULL; FOREIGN KEY: fk_emails_revision_of_emails - FOREIGN KEY (revision_of) REFERENCES emails(id) ON DELETE SET NULL
- **`classification`** — character varying(64); Nullable text; no CHECK.
- **`classification_confidence`** — double precision; Nullable double.
- **`classification_signals`** — json; NOT NULL
- **`classification_method`** — character varying(32); NULL
- **`processing_status`** — character varying(16); NOT NULL
- **`error_message`** — text; NULL
- **`retry_count`** — integer; NOT NULL
- **`created_at`** — timestamp with time zone; NOT NULL
- **`updated_at`** — timestamp with time zone; NOT NULL

## Keys and indexes

- FOREIGN KEY: `fk_emails_dedup_of_emails` — `FOREIGN KEY (dedup_of) REFERENCES emails(id) ON DELETE SET NULL`
- FOREIGN KEY: `fk_emails_revision_of_emails` — `FOREIGN KEY (revision_of) REFERENCES emails(id) ON DELETE SET NULL`
- PRIMARY KEY: `pk_emails` — `PRIMARY KEY (id)`

**Indexes:**

- `ix_emails_classification`
- `ix_emails_cluster_key`
- `ix_emails_created_at`
- `ix_emails_gmail_message_id` — unique
- `ix_emails_processing_status`
- `ix_emails_received_at`
- `ix_emails_thread_id`

## Relationships

### Physically enforced

- **fk_email_attachments_email_id_emails** — `public.email_attachments(email_id)` → `public.emails(id)`; ON DELETE CASCADE (`FK-01`).
- **fk_emails_dedup_of_emails** — `public.emails(dedup_of)` → `public.emails(id)`; ON DELETE SET NULL (`FK-02`).
- **fk_emails_revision_of_emails** — `public.emails(revision_of)` → `public.emails(id)`; ON DELETE SET NULL (`FK-03`).
- **fk_funnel_counts_email_id_emails** — `public.funnel_counts(email_id)` → `public.emails(id)`; ON DELETE CASCADE (`FK-05`).
- **fk_job_placed_students_emails** — `public.job_placed_students(offer_email_id)` → `public.emails(id)`; ON DELETE CASCADE (`FK-06`).
- **fk_offers_email_id_emails** — `public.offers(email_id)` → `public.emails(id)`; ON DELETE CASCADE (`FK-10`).
- **fk_opportunities_email_id_emails** — `public.opportunities(email_id)` → `public.emails(id)`; ON DELETE CASCADE (`FK-12`).
- **fk_opportunities_is_revision_of_emails** — `public.opportunities(is_revision_of)` → `public.emails(id)`; ON DELETE SET NULL (`FK-13`).
- **fk_shortlist_events_email_id_emails** — `public.shortlist_events(email_id)` → `public.emails(id)`; ON DELETE CASCADE (`FK-15`).
- **fk_student_placement_events_email_id_emails** — `public.student_placement_events(email_id)` → `public.emails(id)`; ON DELETE CASCADE (`FK-18`).

### Logical / inferred

- **IR-08** — `public.gmailmessages.gmailmessageid` ↔ `public.emails.gmail_message_id` via `gmailmessages.gmailmessageid = emails.gmail_message_id`; confidence HIGH. A cached message may have no canonical email yet.
- **IR-17** — `public.emails.id` ↔ `public.emails.thread_id` via `thread_id groups messages; no parent key`; confidence MEDIUM. Thread membership is not a parent-child guarantee.
- **IR-18** — `public.emails.id` ↔ `public.emails.cluster_key` via `cluster_key groups duplicates/revisions`; confidence HIGH. 

## Query capabilities

**Can answer:**
- Browse canonical placement emails.
- Filter by classification, sender, received date.
- Link an offer/shortlist/placement to its source mail.

**Cannot answer independently:**
- Prove an outcome by itself; extraction rows are the structured evidence.
- Guarantee one canonical row per cluster (no unique constraint).

**Useful filters:** `classification`, `is_canonical`, `received_at`, `sender_email`, `source_group`, `processing_status`

**Useful aggregations:** `COUNT(*)`, `COUNT(*) FILTER (WHERE is_canonical)`, `date_trunc('month', received_at)`

**Relevant joins:** offers.email_id; opportunities.email_id; shortlist_events.email_id; student_placement_events.email_id; funnel_counts.email_id; job_placed_students.offer_email_id; email_attachments.email_id; gmailmessages.gmailmessageid = emails.gmail_message_id (logical)

## Natural-language questions

- Who was selected by Amazon?
- Show the roster for this company.
- What is the CSE placement percentage?
- Branch-wise median package?
- Show placements by month.
- When did most students get placed?
- Show shortlist emails.
- Any offer mail from Amazon?
- Show this email notice.
- How many students per round?
- Who was shortlisted by Amazon?
- Shortlist for this company?

## SQL examples

### Company roster with branch (`QE-06`)

```sql
SELECT p.student_roll_no, p.student_name, s.branch, s.campus, p.placed_at
FROM public.job_placed_students p
LEFT JOIN public.student_branch_campus s ON s.roll_no = p.student_roll_no
WHERE fn_norm_company_v1(p.company_name) = fn_norm_company_v1('Amazon')
ORDER BY p.student_roll_no;
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: student rows. Caveat: LEFT JOIN keeps unresolved rolls.

### Branch placement counts (`QE-09`)

```sql
SELECT s.branch, count(DISTINCT p.student_roll_no) AS placed
FROM public.job_placed_students p
LEFT JOIN public.student_branch_campus s ON s.roll_no = p.student_roll_no
GROUP BY s.branch
ORDER BY placed DESC;
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: branch counts. Caveat: NULL branch groups unresolved rolls.

### Monthly mapping timeline (`QE-11`)

```sql
SELECT date_trunc('month', placed_at) AS month,
       count(*) AS mappings,
       count(DISTINCT student_roll_no) AS students
FROM public.job_placed_students
GROUP BY 1 ORDER BY 1;
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: monthly rows. Caveat: placed_at is mapping time, not mail time.

## Caveats

- Only is_canonical=true is surfaced in the notice browser.
- Body columns are raw mail; do not quote without need.

**PII/sensitivity:** high (sender/recipient/body).

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.emails')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
