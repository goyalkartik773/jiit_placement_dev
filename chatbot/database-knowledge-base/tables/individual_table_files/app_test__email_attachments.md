# `app_test.email_attachments`

> **Object ID:** `TBL-app_test-email_attachments` | **Domain:** `test_and_backup` | **Entity:** Test mirror of email_attachments  
> **Verification:** DOCUMENTED (mirror parity; types not captured) | **Snapshot:** not captured rows / not captured  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'app_test' schema)`

## Purpose

Pytest scratch table; mirrors public.email_attachments with 9 columns. Not used in production.

## Business entity and domain

This table represents **Test mirror of email_attachments** in the **test_and_backup** domain. It is a test or backup artifact.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | not captured (mirror parity) | not captured | not captured | Surrogate primary identifier for a email attachment row. Mirror of `public.email_attachments.id`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 2 | `email_id` | not captured (mirror parity) | not captured | not captured | Foreign/technical identifier linking this email attachment row to another entity; the documented relationship determines the target. Mirror of `public.email_attachments.email_id`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 3 | `gmail_attachment_id` | not captured (mirror parity) | not captured | not captured | Foreign/technical identifier linking this email attachment row to another entity; the documented relationship determines the target. Mirror of `public.email_attachments.gmail_attachment_id`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 4 | `filename` | not captured (mirror parity) | not captured | not captured | Name attribute of the email attachment. Mirror of `public.email_attachments.filename`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 5 | `mime_type` | not captured (mirror parity) | not captured | not captured | `mime_type` is named in the documented purpose of this email attachment. Mirror of `public.email_attachments.mime_type`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 6 | `file_size` | not captured (mirror parity) | not captured | not captured | Size in bytes for the email attachment. Mirror of `public.email_attachments.file_size`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 7 | `extracted_text` | not captured (mirror parity) | not captured | not captured | `extracted_text` is named in the documented purpose of this email attachment. Mirror of `public.email_attachments.extracted_text`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 8 | `method` | not captured (mirror parity) | not captured | not captured | Extraction/detection method label for the email attachment; vocabulary not documented. Mirror of `public.email_attachments.method`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | INFERRED |
| 9 | `created_at` | not captured (mirror parity) | not captured | not captured | Creation timestamp for the email attachment row (UTC where documented). Mirror of `public.email_attachments.created_at`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |

### Column constraints and notes

- **`id`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NOT NULL; PRIMARY KEY: pk_email_attachments - PRIMARY KEY (id)
- **`email_id`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NOT NULL; FOREIGN KEY: fk_email_attachments_email_id_emails - FOREIGN KEY (email_id) REFERENCES emails(id) ON DELETE CASCADE
- **`gmail_attachment_id`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(512); NULL
- **`filename`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`mime_type`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(255); NULL
- **`file_size`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> integer; NULL
- **`extracted_text`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`method`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NULL
- **`created_at`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> timestamp with time zone; NOT NULL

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

**Relevant joins:** mirrors public.email_attachments

## SQL examples

```sql
SELECT * FROM app_test.email_attachments LIMIT 25;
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
