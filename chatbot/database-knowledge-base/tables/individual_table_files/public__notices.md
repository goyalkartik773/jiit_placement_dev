# `public.notices`

> **Object ID:** `TBL-public-notices` | **Domain:** `notices_email` | **Entity:** Placement-cell notice  
> **Verification:** VERIFIED (schema) | **Snapshot:** 138 rows / 352 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.notices')`

## Purpose

Placement-cell notices synced from Superset (unique supersetidentifier, title, content, author, posted date).

## Business entity and domain

This table represents **Placement-cell notice** in the **notices_email** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | text | no | — | Surrogate primary identifier for a placement-cell notice row. | DOCUMENTED |
| 2 | `supersetidentifier` | text | no | — | Natural key from Superset; unique and used for idempotent notice upsert. | DOCUMENTED |
| 3 | `title` | text | no | — | Headline of the placement notice. | DOCUMENTED |
| 4 | `content` | text | no | — | Body of the placement notice. | DOCUMENTED |
| 5 | `author` | text | no | — | Author/owner recorded for the notice. | DOCUMENTED |
| 6 | `createdat` | timestamp with time zone | yes | — | Creation timestamp for the placement-cell notice row (UTC where documented). | DOCUMENTED |
| 7 | `updatedat` | timestamp with time zone | yes | — | Last-update timestamp for the placement-cell notice row (UTC where documented). | DOCUMENTED |
| 8 | `status` | text | no | — | Status of the notice. The sync forces the value to Active on write. | DOCUMENTED |
| 9 | `posteddatetime` | timestamp with time zone | no | — | When the notice was published upstream (UTC). | DOCUMENTED |
| 10 | `updateddatetime` | timestamp with time zone | yes | — | Date/time value for the placement-cell notice (UTC where documented). | DOCUMENTED |

### Column constraints and notes

- **`id`** — text; NOT NULL; PRIMARY KEY: PK_Notices - PRIMARY KEY (id)
- **`supersetidentifier`** — text; NOT NULL; UNIQUE index.; unique secondary index IX_Notices_SuperSetIdentifier (column inferred from the index name)
- **`title`** — text; NOT NULL
- **`content`** — NOT NULL text.
- **`author`** — text; NOT NULL
- **`createdat`** — timestamp with time zone; NULL
- **`updatedat`** — timestamp with time zone; NULL
- **`status`** — text; NOT NULL; values: 'Active' on write (documented).
- **`posteddatetime`** — timestamp with time zone; NOT NULL
- **`updateddatetime`** — timestamp with time zone; NULL

## Keys and indexes

- PRIMARY KEY: `PK_Notices` — `PRIMARY KEY (id)`

**Indexes:**

- `IX_Notices_SuperSetIdentifier` — unique

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- None documented beyond the enforced FKs.

## Query capabilities

**Can answer:**
- List/search placement notices.
- Show title/content/author/posted date.

**Cannot answer independently:**
- Show attachments/rounds; those are on email notices.

**Useful filters:** `supersetidentifier`, `status`, `posteddatetime`, `createdat`

**Useful aggregations:** `COUNT(*)`, `max(posteddatetime)`

**Relevant joins:** none documented.

## Natural-language questions

- Show the latest notices.
- Any notice about Amazon?

## SQL examples

### Latest notices (`QE-12`)

```sql
SELECT title, author, posteddatetime
FROM public.notices
WHERE status = 'Active'
ORDER BY posteddatetime DESC NULLS LAST
LIMIT 20;
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: notice rows. Caveat: Notices are not placements.

## Caveats

- Unique supersetidentifier; status is forced Active on write.

**PII/sensitivity:** low.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.notices')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
