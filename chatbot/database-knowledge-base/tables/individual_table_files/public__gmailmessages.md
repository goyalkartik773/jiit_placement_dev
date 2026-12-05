# `public.gmailmessages`

> **Object ID:** `TBL-public-gmailmessages` | **Domain:** `ingestion_operations` | **Entity:** Raw Gmail message cache  
> **Verification:** VERIFIED (schema) | **Snapshot:** 583 rows / 18 MB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.gmailmessages')`

## Purpose

Raw Gmail message cache (headers, bodies, snippet, labels, source group). Written by fn_api_insert_gmailmessage_v001; unique gmailmessageid; drives the mailbox status counters.

## Business entity and domain

This table represents **Raw Gmail message cache** in the **ingestion_operations** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | text | no | — | Surrogate primary identifier for a raw gmail message cache row. | DOCUMENTED |
| 2 | `gmailmessageid` | text | no | — | `gmailmessageid` is named in the documented purpose of this raw gmail message cache. | DOCUMENTED |
| 3 | `gmailthreadid` | text | no | `''::text` | Attribute `gmailthreadid` of a raw gmail message cache. The source documents the name/type but not a separate business definition; treat it as gmailthreadid and verify before use. | UNKNOWN |
| 4 | `sourcegroup` | text | yes | — | `sourcegroup` is named in the documented purpose of this raw gmail message cache. | DOCUMENTED |
| 5 | `sourcegroupemail` | text | yes | — | Email address/contact field for the raw gmail message cache; may contain PII. | DOCUMENTED |
| 6 | `sender` | text | yes | — | Email address/contact field for the raw gmail message cache; may contain PII. | DOCUMENTED |
| 7 | `recipient` | text | yes | — | Email address/contact field for the raw gmail message cache; may contain PII. | DOCUMENTED |
| 8 | `cc` | text | yes | — | Email address/contact field for the raw gmail message cache; may contain PII. | DOCUMENTED |
| 9 | `bcc` | text | yes | — | Email address/contact field for the raw gmail message cache; may contain PII. | DOCUMENTED |
| 10 | `replyto` | text | yes | — | Attribute `replyto` of a raw gmail message cache. The source documents the name/type but not a separate business definition; treat it as replyto and verify before use. | UNKNOWN |
| 11 | `subject` | text | yes | — | Free-text content field for the raw gmail message cache. | DOCUMENTED |
| 12 | `receivedat` | text | yes | — | Attribute `receivedat` of a raw gmail message cache. The source documents the name/type but not a separate business definition; treat it as receivedat and verify before use. | UNKNOWN |
| 13 | `bodytext` | text | yes | — | Attribute `bodytext` of a raw gmail message cache. The source documents the name/type but not a separate business definition; treat it as bodytext and verify before use. | UNKNOWN |
| 14 | `bodyhtml` | text | yes | — | Attribute `bodyhtml` of a raw gmail message cache. The source documents the name/type but not a separate business definition; treat it as bodyhtml and verify before use. | UNKNOWN |
| 15 | `snippet` | text | yes | — | `snippet` is named in the documented purpose of this raw gmail message cache. | DOCUMENTED |
| 16 | `hasattachments` | boolean | no | `false` | Attribute `hasattachments` of a raw gmail message cache. The source documents the name/type but not a separate business definition; treat it as hasattachments and verify before use. | UNKNOWN |
| 17 | `labelids` | text | yes | — | Attribute `labelids` of a raw gmail message cache. The source documents the name/type but not a separate business definition; treat it as labelids and verify before use. | UNKNOWN |
| 18 | `rawpayload` | text | yes | — | Attribute `rawpayload` of a raw gmail message cache. The source documents the name/type but not a separate business definition; treat it as rawpayload and verify before use. | UNKNOWN |
| 19 | `processingstatus` | text | no | `'RECEIVED'::text` | State/status field for the raw gmail message cache; exact value vocabulary is not documented unless stated in the table notes. | INFERRED |
| 20 | `createdat` | timestamp with time zone | no | `now()` | Creation timestamp for the raw gmail message cache row (UTC where documented). | DOCUMENTED |
| 21 | `updatedat` | timestamp with time zone | yes | — | Last-update timestamp for the raw gmail message cache row (UTC where documented). | DOCUMENTED |

### Column constraints and notes

- **`id`** — text; NOT NULL; PRIMARY KEY: pk_gmailmessages - PRIMARY KEY (id)
- **`gmailmessageid`** — text; NOT NULL; unique secondary index ix_gmailmessages_gmailmessageid (column inferred from the index name)
- **`gmailthreadid`** — text; NOT NULL; DEFAULT ''::text
- **`sourcegroup`** — text; NULL
- **`sourcegroupemail`** — text; NULL
- **`sender`** — text; NULL
- **`recipient`** — text; NULL
- **`cc`** — text; NULL
- **`bcc`** — text; NULL
- **`replyto`** — text; NULL
- **`subject`** — text; NULL
- **`receivedat`** — text; NULL
- **`bodytext`** — text; NULL
- **`bodyhtml`** — text; NULL
- **`snippet`** — text; NULL
- **`hasattachments`** — boolean; NOT NULL; DEFAULT false
- **`labelids`** — text; NULL
- **`rawpayload`** — text; NULL
- **`processingstatus`** — text; NOT NULL; DEFAULT 'RECEIVED'::text
- **`createdat`** — timestamp with time zone; NOT NULL; DEFAULT now()
- **`updatedat`** — timestamp with time zone; NULL

## Keys and indexes

- PRIMARY KEY: `pk_gmailmessages` — `PRIMARY KEY (id)`

**Indexes:**

- `ix_gmailmessages_gmailmessageid` — unique
- `ix_gmailmessages_processingstatus`
- `ix_gmailmessages_sourcegroup`

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- **IR-08** — `public.gmailmessages.gmailmessageid` ↔ `public.emails.gmail_message_id` via `gmailmessages.gmailmessageid = emails.gmail_message_id`; confidence HIGH. A cached message may have no canonical email yet.
- **IR-09** — `public.gmailmessages.id` ↔ `public.gmailattachments.sysgmailmessageuuid` via `gmailmessages.id = gmailattachments.sysgmailmessageuuid`; confidence HIGH. 
- **IR-10** — `public.gmailmessages.id` ↔ `public.emailextractions.sysgmailmessageuuid` via `gmailmessages.id = emailextractions.sysgmailmessageuuid`; confidence HIGH. 

## Query capabilities

**Can answer:**
- Browse the raw mailbox cache.
- Check processing status counts.
- Link to legacy extraction.

**Cannot answer independently:**
- Serve as the canonical email model; that is emails.

**Useful filters:** `gmailmessageid`, `sourcegroup`, `processingstatus`, `createdat`

**Useful aggregations:** `COUNT(*)`, `COUNT(*) FILTER (WHERE processingstatus=...)`

**Relevant joins:** gmailattachments.sysgmailmessageuuid; emailextractions.sysgmailmessageuuid; emails.gmail_message_id (logical)

## Natural-language questions

- Delete all jobs.
- Reset placement mappings.

## SQL examples

```sql
SELECT * FROM public.gmailmessages LIMIT 25;
```

**Status:** SCHEMA-DERIVED CATALOG INSPECTION — **NOT_EXECUTED**. This is not a business answer; it only shows the object's shape.

## Caveats

- Unique gmailmessageid; body/rawpayload can be large.

**PII/sensitivity:** high.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.gmailmessages')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
