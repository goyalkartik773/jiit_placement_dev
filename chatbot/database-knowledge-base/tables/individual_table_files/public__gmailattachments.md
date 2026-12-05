# `public.gmailattachments`

> **Object ID:** `TBL-public-gmailattachments` | **Domain:** `ingestion_operations` | **Entity:** Raw Gmail attachment cache  
> **Verification:** VERIFIED (schema) | **Snapshot:** 559 rows / 1368 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.gmailattachments')`

## Purpose

Raw attachment cache written by the Gmail sync path: unique gmailattachmentid, owning message UUID, on-disk filepath and extracted text.

## Business entity and domain

This table represents **Raw Gmail attachment cache** in the **ingestion_operations** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | text | no | — | Surrogate primary identifier for a raw gmail attachment cache row. | DOCUMENTED |
| 2 | `sysgmailmessageuuid` | text | no | — | UUID-style external/technical identifier for this raw gmail attachment cache. | DOCUMENTED |
| 3 | `gmailattachmentid` | text | no | — | `gmailattachmentid` is named in the documented purpose of this raw gmail attachment cache. | DOCUMENTED |
| 4 | `filename` | text | no | — | Name attribute of the raw gmail attachment cache. | DOCUMENTED |
| 5 | `mimetype` | text | no | `'application/octet-stream'::text` | Attribute `mimetype` of a raw gmail attachment cache. The source documents the name/type but not a separate business definition; treat it as mimetype and verify before use. | UNKNOWN |
| 6 | `filesize` | bigint | no | `0` | Size in bytes for the raw gmail attachment cache. | DOCUMENTED |
| 7 | `filepath` | text | yes | — | `filepath` is named in the documented purpose of this raw gmail attachment cache. | DOCUMENTED |
| 8 | `extractedtext` | text | yes | — | `extractedtext` is named in the documented purpose of this raw gmail attachment cache. | DOCUMENTED |
| 9 | `status` | text | no | `'Active'::text` | State/status field for the raw gmail attachment cache; exact value vocabulary is not documented unless stated in the table notes. | INFERRED |
| 10 | `createdat` | timestamp with time zone | no | `now()` | Creation timestamp for the raw gmail attachment cache row (UTC where documented). | DOCUMENTED |
| 11 | `updatedat` | timestamp with time zone | yes | — | Last-update timestamp for the raw gmail attachment cache row (UTC where documented). | DOCUMENTED |

### Column constraints and notes

- **`id`** — text; NOT NULL; PRIMARY KEY: pk_gmailattachments - PRIMARY KEY (id)
- **`sysgmailmessageuuid`** — text; NOT NULL
- **`gmailattachmentid`** — text; NOT NULL; unique secondary index ix_gmailattachments_gmailattachmentid (column inferred from the index name)
- **`filename`** — text; NOT NULL
- **`mimetype`** — text; NOT NULL; DEFAULT 'application/octet-stream'::text
- **`filesize`** — bigint; NOT NULL; DEFAULT 0
- **`filepath`** — text; NULL
- **`extractedtext`** — text; NULL
- **`status`** — text; NOT NULL; DEFAULT 'Active'::text
- **`createdat`** — timestamp with time zone; NOT NULL; DEFAULT now()
- **`updatedat`** — timestamp with time zone; NULL

## Keys and indexes

- PRIMARY KEY: `pk_gmailattachments` — `PRIMARY KEY (id)`

**Indexes:**

- `ix_gmailattachments_gmailattachmentid` — unique
- `ix_gmailattachments_sysgmailmessageuuid`

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- **IR-09** — `public.gmailmessages.id` ↔ `public.gmailattachments.sysgmailmessageuuid` via `gmailmessages.id = gmailattachments.sysgmailmessageuuid`; confidence HIGH. 

## Query capabilities

**Can answer:**
- Check attachment cache metadata and extracted text.
- Find attachments for one message.

**Cannot answer independently:**
- Represent the normalized email_attachments model.

**Useful filters:** `sysgmailmessageuuid`, `gmailattachmentid`, `filename`, `mimetype`, `status`

**Useful aggregations:** `COUNT(*)`, `sum(filesize)`

**Relevant joins:** gmailmessages.id = gmailattachments.sysgmailmessageuuid (logical, no FK)

## SQL examples

```sql
SELECT * FROM public.gmailattachments LIMIT 25;
```

**Status:** SCHEMA-DERIVED CATALOG INSPECTION — **NOT_EXECUTED**. This is not a business answer; it only shows the object's shape.

## Caveats

- Unique gmailattachmentid; extractedtext is preserved on re-sync.

**PII/sensitivity:** high.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.gmailattachments')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
