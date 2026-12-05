# `app_test.emails`

> **Object ID:** `TBL-app_test-emails` | **Domain:** `test_and_backup` | **Entity:** Test mirror of emails  
> **Verification:** DOCUMENTED (mirror parity; types not captured) | **Snapshot:** not captured rows / not captured  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'app_test' schema)`

## Purpose

Pytest scratch table; mirrors public.emails with 33 columns. Not used in production.

## Business entity and domain

This table represents **Test mirror of emails** in the **test_and_backup** domain. It is a test or backup artifact.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | not captured (mirror parity) | not captured | not captured | Surrogate identifier for the canonical pipeline email; used by child extraction rows and offer email attribution. Mirror of `public.emails.id`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 2 | `gmail_message_id` | not captured (mirror parity) | not captured | not captured | Gmail API message identifier; unique and used to reconcile the normalized email with the raw gmailmessages cache. Mirror of `public.emails.gmail_message_id`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 3 | `thread_id` | not captured (mirror parity) | not captured | not captured | Gmail thread grouping identifier. Messages in one thread share it; it is not an FK. Mirror of `public.emails.thread_id`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 4 | `message_id_header` | not captured (mirror parity) | not captured | not captured | Attribute `message_id_header` of a canonical pipeline email. The source documents the name/type but not a separate business definition; treat it as message id header and verify before use. Mirror of `public.emails.message_id_header`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | UNKNOWN |
| 5 | `in_reply_to` | not captured (mirror parity) | not captured | not captured | Attribute `in_reply_to` of a canonical pipeline email. The source documents the name/type but not a separate business definition; treat it as in reply to and verify before use. Mirror of `public.emails.in_reply_to`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | UNKNOWN |
| 6 | `source_group` | not captured (mirror parity) | not captured | not captured | Mailbox/source-group name from which the message was ingested. Mirror of `public.emails.source_group`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 7 | `source_group_email` | not captured (mirror parity) | not captured | not captured | Email address/contact field for the canonical pipeline email; may contain PII. Mirror of `public.emails.source_group_email`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 8 | `sender` | not captured (mirror parity) | not captured | not captured | Display name/address of the sender as recorded in the mail. Mirror of `public.emails.sender`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 9 | `sender_email` | not captured (mirror parity) | not captured | not captured | Email address of the sender. Mirror of `public.emails.sender_email`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 10 | `recipient` | not captured (mirror parity) | not captured | not captured | Recipient header text (may contain multiple addresses). Mirror of `public.emails.recipient`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 11 | `cc` | not captured (mirror parity) | not captured | not captured | CC header text, if present. Mirror of `public.emails.cc`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 12 | `subject` | not captured (mirror parity) | not captured | not captured | Subject line of the email; used by the notice browser search. Mirror of `public.emails.subject`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 13 | `received_raw` | not captured (mirror parity) | not captured | not captured | Attribute `received_raw` of a canonical pipeline email. The source documents the name/type but not a separate business definition; treat it as received raw and verify before use. Mirror of `public.emails.received_raw`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | UNKNOWN |
| 14 | `received_at` | not captured (mirror parity) | not captured | not captured | When the email arrived (UTC timestamptz). The chatbot uses the offer-mail arrival year for year questions, not the academic season. Mirror of `public.emails.received_at`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 15 | `body_text` | not captured (mirror parity) | not captured | not captured | Plain-text body of the email. Raw mail content; may contain PII and large text. Mirror of `public.emails.body_text`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 16 | `body_html` | not captured (mirror parity) | not captured | not captured | HTML body of the email, where available. Mirror of `public.emails.body_html`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 17 | `body_clean` | not captured (mirror parity) | not captured | not captured | Cleaned/normalised body text used by extraction. Mirror of `public.emails.body_clean`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 18 | `snippet` | not captured (mirror parity) | not captured | not captured | Short preview/snippet of the email. Mirror of `public.emails.snippet`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 19 | `has_attachments` | not captured (mirror parity) | not captured | not captured | Boolean flag indicating whether the email has attachments. Mirror of `public.emails.has_attachments`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 20 | `label_ids` | not captured (mirror parity) | not captured | not captured | Attribute `label_ids` of a canonical pipeline email. The source documents the name/type but not a separate business definition; treat it as label ids and verify before use. Mirror of `public.emails.label_ids`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | UNKNOWN |
| 21 | `cluster_key` | not captured (mirror parity) | not captured | not captured | Attribute `cluster_key` of a canonical pipeline email. The source documents the name/type but not a separate business definition; treat it as cluster key and verify before use. Mirror of `public.emails.cluster_key`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | UNKNOWN |
| 22 | `is_canonical` | not captured (mirror parity) | not captured | not captured | Whether this email is the canonical representative of its duplicate/revision cluster. Only canonical emails are surfaced in the email-notice browser. Mirror of `public.emails.is_canonical`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 23 | `dedup_of` | not captured (mirror parity) | not captured | not captured | Self-FK pointing to the email this row duplicates. ON DELETE SET NULL. Mirror of `public.emails.dedup_of`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 24 | `revision_of` | not captured (mirror parity) | not captured | not captured | Self-FK pointing to the earlier email this row revises. ON DELETE SET NULL. Mirror of `public.emails.revision_of`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 25 | `classification` | not captured (mirror parity) | not captured | not captured | Pipeline classification of the email (job/offer/shortlist/event/notice/irrelevant etc.). The notice browser facets by this value; the full vocabulary is not enumerated. Mirror of `public.emails.classification`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 26 | `classification_confidence` | not captured (mirror parity) | not captured | not captured | Model/extractor confidence for the classification, as a double. Mirror of `public.emails.classification_confidence`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 27 | `classification_signals` | not captured (mirror parity) | not captured | not captured | Attribute `classification_signals` of a canonical pipeline email. The source documents the name/type but not a separate business definition; treat it as classification signals and verify before use. Mirror of `public.emails.classification_signals`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | UNKNOWN |
| 28 | `classification_method` | not captured (mirror parity) | not captured | not captured | Extraction/detection method label for the canonical pipeline email; vocabulary not documented. Mirror of `public.emails.classification_method`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | INFERRED |
| 29 | `processing_status` | not captured (mirror parity) | not captured | not captured | Pipeline processing state for the email (for example RECEIVED/PROCESSED/REVIEW_REQUIRED). Exact enum is not fully documented. Mirror of `public.emails.processing_status`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 30 | `error_message` | not captured (mirror parity) | not captured | not captured | Free-text content field for the canonical pipeline email. Mirror of `public.emails.error_message`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 31 | `retry_count` | not captured (mirror parity) | not captured | not captured | Number of processing retries recorded for the email. Mirror of `public.emails.retry_count`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 32 | `created_at` | not captured (mirror parity) | not captured | not captured | Creation timestamp for the canonical pipeline email row (UTC where documented). Mirror of `public.emails.created_at`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 33 | `updated_at` | not captured (mirror parity) | not captured | not captured | Last-update timestamp for the canonical pipeline email row (UTC where documented). Mirror of `public.emails.updated_at`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |

### Column constraints and notes

- **`id`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NOT NULL; PRIMARY KEY: pk_emails - PRIMARY KEY (id)
- **`gmail_message_id`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(64); NOT NULL; UNIQUE index. Logical join to gmailmessages.gmailmessageid (no FK).; unique secondary index ix_emails_gmail_message_id (column inferred from the index name)
- **`thread_id`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(64); Nullable; logical grouping only.
- **`message_id_header`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(512); NULL
- **`in_reply_to`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(512); NULL
- **`source_group`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(255); NULL
- **`source_group_email`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(255); NULL
- **`sender`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> Nullable text; may contain PII.
- **`sender_email`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(320); Nullable; PII.
- **`recipient`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> Nullable text; PII.
- **`cc`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> Nullable text; PII.
- **`subject`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> NOT NULL text.
- **`received_raw`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`received_at`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> timestamp with time zone; Nullable timestamptz; year logic must handle NULL.
- **`body_text`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> NOT NULL text; do not expose wholesale.
- **`body_html`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; Nullable; raw HTML.
- **`body_clean`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`snippet`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`has_attachments`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> boolean; NOT NULL
- **`label_ids`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> json; NOT NULL
- **`cluster_key`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(600); NULL
- **`is_canonical`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> NOT NULL boolean; no unique guarantee of one canonical per cluster.
- **`dedup_of`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NULL; FOREIGN KEY: fk_emails_dedup_of_emails - FOREIGN KEY (dedup_of) REFERENCES emails(id) ON DELETE SET NULL
- **`revision_of`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NULL; FOREIGN KEY: fk_emails_revision_of_emails - FOREIGN KEY (revision_of) REFERENCES emails(id) ON DELETE SET NULL
- **`classification`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(64); Nullable text; no CHECK.
- **`classification_confidence`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> double precision; Nullable double.
- **`classification_signals`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> json; NOT NULL
- **`classification_method`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NULL
- **`processing_status`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(16); NOT NULL
- **`error_message`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`retry_count`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> integer; NOT NULL
- **`created_at`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> timestamp with time zone; NOT NULL
- **`updated_at`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> timestamp with time zone; NOT NULL

## Keys and indexes

- No primary key, foreign key or CHECK constraint documented for this table.

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- None documented beyond the enforced FKs.

## Query capabilities

**Can answer:**
- Only test-fixture inspection.

**Cannot answer independently:**
- Answer any production business question.

**Useful filters:** (none — test artifact)

**Useful aggregations:** (none — test artifact)

**Relevant joins:** mirrors public.emails

## SQL examples

```sql
SELECT * FROM app_test.emails LIMIT 25;
```

**Status:** SCHEMA-DERIVED CATALOG INSPECTION — **NOT_EXECUTED**. This is not a business answer; it only shows the object's shape.

## Caveats

- Column names/counts verified identical to public; types were not separately captured.
- Never use app_test for production answers.

**PII/sensitivity:** same shape as public; test data only.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'app_test' schema)`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
