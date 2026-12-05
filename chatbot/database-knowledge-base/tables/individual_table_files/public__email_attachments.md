# `public.email_attachments`

> **Object ID:** `TBL-public-email_attachments` | **Domain:** `notices_email` | **Entity:** Email attachment  
> **Verification:** VERIFIED (schema) | **Snapshot:** 624 rows / 1200 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.email_attachments')`

## Purpose

One row per attachment of a pipeline email (path, mime type, size, extracted text). FK email_id -> emails(id) ON DELETE CASCADE.

## Business entity and domain

This table represents **Email attachment** in the **notices_email** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | character varying(32) | no | — | Surrogate primary identifier for a email attachment row. | DOCUMENTED |
| 2 | `email_id` | character varying(32) | no | — | Foreign/technical identifier linking this email attachment row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 3 | `gmail_attachment_id` | character varying(512) | yes | — | Foreign/technical identifier linking this email attachment row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 4 | `filename` | text | yes | — | Name attribute of the email attachment. | DOCUMENTED |
| 5 | `mime_type` | character varying(255) | yes | — | `mime_type` is named in the documented purpose of this email attachment. | DOCUMENTED |
| 6 | `file_size` | integer | yes | — | Size in bytes for the email attachment. | DOCUMENTED |
| 7 | `extracted_text` | text | yes | — | `extracted_text` is named in the documented purpose of this email attachment. | DOCUMENTED |
| 8 | `method` | character varying(32) | yes | — | Extraction/detection method label for the email attachment; vocabulary not documented. | INFERRED |
| 9 | `created_at` | timestamp with time zone | no | — | Creation timestamp for the email attachment row (UTC where documented). | DOCUMENTED |

### Column constraints and notes

- **`id`** — character varying(32); NOT NULL; PRIMARY KEY: pk_email_attachments - PRIMARY KEY (id)
- **`email_id`** — character varying(32); NOT NULL; FOREIGN KEY: fk_email_attachments_email_id_emails - FOREIGN KEY (email_id) REFERENCES emails(id) ON DELETE CASCADE
- **`gmail_attachment_id`** — character varying(512); NULL
- **`filename`** — text; NULL
- **`mime_type`** — character varying(255); NULL
- **`file_size`** — integer; NULL
- **`extracted_text`** — text; NULL
- **`method`** — character varying(32); NULL
- **`created_at`** — timestamp with time zone; NOT NULL

## Keys and indexes

- FOREIGN KEY: `fk_email_attachments_email_id_emails` — `FOREIGN KEY (email_id) REFERENCES emails(id) ON DELETE CASCADE`
- PRIMARY KEY: `pk_email_attachments` — `PRIMARY KEY (id)`

**Indexes:**

- `ix_email_attachments_email_id`

## Relationships

### Physically enforced

- **fk_email_attachments_email_id_emails** — `public.email_attachments(email_id)` → `public.emails(id)`; ON DELETE CASCADE (`FK-01`).

### Logical / inferred

- None documented beyond the enforced FKs.

## Query capabilities

**Can answer:**
- List attachment metadata and extracted text for an email.
- Count attachments per email.

**Cannot answer independently:**
- Download the binary; files are on disk, not in the DB.

**Useful filters:** `email_id`, `mime_type`, `filename`, `created_at`

**Useful aggregations:** `COUNT(*)`, `sum(file_size)`

**Relevant joins:** emails.id = email_attachments.email_id (FK CASCADE)

## Natural-language questions

- Show this email notice.
- How many students per round?

## SQL examples

```sql
SELECT * FROM public.email_attachments LIMIT 25;
```

**Status:** SCHEMA-DERIVED CATALOG INSPECTION — **NOT_EXECUTED**. This is not a business answer; it only shows the object's shape.

## Caveats

- extracted_text can be large; avoid selecting it for list queries.

**PII/sensitivity:** attachment text may contain PII.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.email_attachments')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
