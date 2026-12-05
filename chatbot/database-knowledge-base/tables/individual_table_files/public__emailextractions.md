# `public.emailextractions`

> **Object ID:** `TBL-public-emailextractions` | **Domain:** `ingestion_operations` | **Entity:** Legacy per-message extraction  
> **Verification:** VERIFIED (schema) | **Snapshot:** 24 rows / 176 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.emailextractions')`

## Purpose

Legacy/secondary extraction store keyed by Gmail message UUID (39 columns covering job, event, student and validation fields). One row per message; still written by fn_api_save_emailextraction_v001.

## Business entity and domain

This table represents **Legacy per-message extraction** in the **ingestion_operations** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | text | no | — | Surrogate primary identifier for a legacy per-message extraction row. | DOCUMENTED |
| 2 | `sysgmailmessageuuid` | text | no | — | UUID-style external/technical identifier for this legacy per-message extraction. | DOCUMENTED |
| 3 | `category` | text | no | `'irrelevant'::text` | Attribute `category` of a legacy per-message extraction. The source documents the name/type but not a separate business definition; treat it as category and verify before use. | UNKNOWN |
| 4 | `isrelevant` | boolean | no | `false` | Attribute `isrelevant` of a legacy per-message extraction. The source documents the name/type but not a separate business definition; treat it as isrelevant and verify before use. | UNKNOWN |
| 5 | `rejectionreason` | text | yes | — | Attribute `rejectionreason` of a legacy per-message extraction. The source documents the name/type but not a separate business definition; treat it as rejectionreason and verify before use. | UNKNOWN |
| 6 | `title` | text | yes | — | Free-text content field for the legacy per-message extraction. | DOCUMENTED |
| 7 | `content` | text | yes | — | Free-text content field for the legacy per-message extraction. | DOCUMENTED |
| 8 | `source` | text | yes | — | Attribute `source` of a legacy per-message extraction. The source documents the name/type but not a separate business definition; treat it as source and verify before use. | UNKNOWN |
| 9 | `company` | text | yes | — | Attribute `company` of a legacy per-message extraction. The source documents the name/type but not a separate business definition; treat it as company and verify before use. | UNKNOWN |
| 10 | `role` | text | yes | — | Attribute `role` of a legacy per-message extraction. The source documents the name/type but not a separate business definition; treat it as role and verify before use. | UNKNOWN |
| 11 | `packagelpa` | numeric | yes | — | Attribute `packagelpa` of a legacy per-message extraction. The source documents the name/type but not a separate business definition; treat it as packagelpa and verify before use. | UNKNOWN |
| 12 | `packagedetails` | text | yes | — | Attribute `packagedetails` of a legacy per-message extraction. The source documents the name/type but not a separate business definition; treat it as packagedetails and verify before use. | UNKNOWN |
| 13 | `jobtype` | text | yes | — | Attribute `jobtype` of a legacy per-message extraction. The source documents the name/type but not a separate business definition; treat it as jobtype and verify before use. | UNKNOWN |
| 14 | `location` | text | yes | — | Attribute `location` of a legacy per-message extraction. The source documents the name/type but not a separate business definition; treat it as location and verify before use. | UNKNOWN |
| 15 | `joiningdate` | text | yes | — | Date/time value for the legacy per-message extraction (UTC where documented). | DOCUMENTED |
| 16 | `deadline` | text | yes | — | Deadline/date by which the legacy per-message extraction action must happen. | DOCUMENTED |
| 17 | `interviewdate` | text | yes | — | Date/time value for the legacy per-message extraction (UTC where documented). | DOCUMENTED |
| 18 | `round` | text | yes | — | Attribute `round` of a legacy per-message extraction. The source documents the name/type but not a separate business definition; treat it as round and verify before use. | UNKNOWN |
| 19 | `venue` | text | yes | — | Attribute `venue` of a legacy per-message extraction. The source documents the name/type but not a separate business definition; treat it as venue and verify before use. | UNKNOWN |
| 20 | `eventname` | text | yes | — | Name attribute of the legacy per-message extraction. | DOCUMENTED |
| 21 | `topic` | text | yes | — | Attribute `topic` of a legacy per-message extraction. The source documents the name/type but not a separate business definition; treat it as topic and verify before use. | UNKNOWN |
| 22 | `speaker` | text | yes | — | Attribute `speaker` of a legacy per-message extraction. The source documents the name/type but not a separate business definition; treat it as speaker and verify before use. | UNKNOWN |
| 23 | `startdate` | text | yes | — | Date/time value for the legacy per-message extraction (UTC where documented). | DOCUMENTED |
| 24 | `enddate` | text | yes | — | Date/time value for the legacy per-message extraction (UTC where documented). | DOCUMENTED |
| 25 | `registrationdeadline` | text | yes | — | Deadline/date by which the legacy per-message extraction action must happen. | DOCUMENTED |
| 26 | `registrationlink` | text | yes | — | Attribute `registrationlink` of a legacy per-message extraction. The source documents the name/type but not a separate business definition; treat it as registrationlink and verify before use. | UNKNOWN |
| 27 | `prizepool` | text | yes | — | Attribute `prizepool` of a legacy per-message extraction. The source documents the name/type but not a separate business definition; treat it as prizepool and verify before use. | UNKNOWN |
| 28 | `teamsize` | text | yes | — | Size in bytes for the legacy per-message extraction. | DOCUMENTED |
| 29 | `organizer` | text | yes | — | Attribute `organizer` of a legacy per-message extraction. The source documents the name/type but not a separate business definition; treat it as organizer and verify before use. | UNKNOWN |
| 30 | `eligibilitycriteria` | text | yes | — | Numeric eligibility criterion/cutoff for the legacy per-message extraction. | DOCUMENTED |
| 31 | `hiringflow` | text | yes | — | Attribute `hiringflow` of a legacy per-message extraction. The source documents the name/type but not a separate business definition; treat it as hiringflow and verify before use. | UNKNOWN |
| 32 | `students` | text | yes | — | Attribute `students` of a legacy per-message extraction. The source documents the name/type but not a separate business definition; treat it as students and verify before use. | UNKNOWN |
| 33 | `totalstudents` | integer | no | `0` | Count/aggregate value for the legacy per-message extraction. | DOCUMENTED |
| 34 | `links` | text | yes | — | JSON/structured payload for the legacy per-message extraction; element schema is not documented unless stated. | INFERRED |
| 35 | `additionalinfo` | text | yes | — | Attribute `additionalinfo` of a legacy per-message extraction. The source documents the name/type but not a separate business definition; treat it as additionalinfo and verify before use. | UNKNOWN |
| 36 | `processingstatus` | text | no | `'RECEIVED'::text` | State/status field for the legacy per-message extraction; exact value vocabulary is not documented unless stated in the table notes. | INFERRED |
| 37 | `validationmessage` | text | yes | — | Free-text content field for the legacy per-message extraction. | DOCUMENTED |
| 38 | `createdat` | timestamp with time zone | no | `now()` | Creation timestamp for the legacy per-message extraction row (UTC where documented). | DOCUMENTED |
| 39 | `updatedat` | timestamp with time zone | yes | — | Last-update timestamp for the legacy per-message extraction row (UTC where documented). | DOCUMENTED |

### Column constraints and notes

- **`id`** — text; NOT NULL; PRIMARY KEY: pk_emailextractions - PRIMARY KEY (id)
- **`sysgmailmessageuuid`** — text; NOT NULL; unique secondary index ix_emailextractions_sysgmailmessageuuid (column inferred from the index name)
- **`category`** — text; NOT NULL; DEFAULT 'irrelevant'::text
- **`isrelevant`** — boolean; NOT NULL; DEFAULT false
- **`rejectionreason`** — text; NULL
- **`title`** — text; NULL
- **`content`** — text; NULL
- **`source`** — text; NULL
- **`company`** — text; NULL
- **`role`** — text; NULL
- **`packagelpa`** — numeric; NULL
- **`packagedetails`** — text; NULL
- **`jobtype`** — text; NULL
- **`location`** — text; NULL
- **`joiningdate`** — text; NULL
- **`deadline`** — text; NULL
- **`interviewdate`** — text; NULL
- **`round`** — text; NULL
- **`venue`** — text; NULL
- **`eventname`** — text; NULL
- **`topic`** — text; NULL
- **`speaker`** — text; NULL
- **`startdate`** — text; NULL
- **`enddate`** — text; NULL
- **`registrationdeadline`** — text; NULL
- **`registrationlink`** — text; NULL
- **`prizepool`** — text; NULL
- **`teamsize`** — text; NULL
- **`organizer`** — text; NULL
- **`eligibilitycriteria`** — text; NULL
- **`hiringflow`** — text; NULL
- **`students`** — text; NULL
- **`totalstudents`** — integer; NOT NULL; DEFAULT 0
- **`links`** — text; NULL
- **`additionalinfo`** — text; NULL
- **`processingstatus`** — text; NOT NULL; DEFAULT 'RECEIVED'::text
- **`validationmessage`** — text; NULL
- **`createdat`** — timestamp with time zone; NOT NULL; DEFAULT now()
- **`updatedat`** — timestamp with time zone; NULL

## Keys and indexes

- PRIMARY KEY: `pk_emailextractions` — `PRIMARY KEY (id)`

**Indexes:**

- `ix_emailextractions_category`
- `ix_emailextractions_processingstatus`
- `ix_emailextractions_sysgmailmessageuuid` — unique

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- **IR-10** — `public.gmailmessages.id` ↔ `public.emailextractions.sysgmailmessageuuid` via `gmailmessages.id = emailextractions.sysgmailmessageuuid`; confidence HIGH. 

## Query capabilities

**Can answer:**
- Inspect the legacy LLM extraction for one Gmail message.
- Count extractions by category/status.

**Cannot answer independently:**
- Represent the current normalized offer/shortlist model; it is a legacy 39-column store.

**Useful filters:** `sysgmailmessageuuid`, `category`, `isrelevant`, `processingstatus`

**Useful aggregations:** `COUNT(*)`

**Relevant joins:** gmailmessages.id = emailextractions.sysgmailmessageuuid (logical, no FK)

## SQL examples

```sql
SELECT * FROM public.emailextractions LIMIT 25;
```

**Status:** SCHEMA-DERIVED CATALOG INSPECTION — **NOT_EXECUTED**. This is not a business answer; it only shows the object's shape.

## Caveats

- Only 24 rows at snapshot; not the pipeline's durable normalized output.

**PII/sensitivity:** high (mail/extraction text).

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.emailextractions')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
