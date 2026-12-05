# `public.studentplacements`

> **Object ID:** `TBL-public-studentplacements` | **Domain:** `ingestion_operations` | **Entity:** Legacy Gmail-parser placement  
> **Verification:** VERIFIED (schema) | **Snapshot:** 0 rows / 48 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.studentplacements')`

## Purpose

LEGACY camelCase table from the original Gmail parser (gmailmessageid, studentname, companyname, status). Currently EMPTY (0 rows); superseded by job_placed_students.

## Business entity and domain

This table represents **Legacy Gmail-parser placement** in the **ingestion_operations** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | text | no | `(gen_random_uuid())::text` | Surrogate primary identifier for a legacy gmail-parser placement row. | DOCUMENTED |
| 2 | `gmailmessageid` | text | yes | — | `gmailmessageid` is named in the documented purpose of this legacy gmail-parser placement. | DOCUMENTED |
| 3 | `gmailmessageuuid` | text | yes | — | UUID-style external/technical identifier for this legacy gmail-parser placement. | DOCUMENTED |
| 4 | `sourcegroup` | text | yes | — | Attribute `sourcegroup` of a legacy gmail-parser placement. The source documents the name/type but not a separate business definition; treat it as sourcegroup and verify before use. | UNKNOWN |
| 5 | `sourcegroupemail` | text | yes | — | Email address/contact field for the legacy gmail-parser placement; may contain PII. | DOCUMENTED |
| 6 | `studentname` | text | yes | — | Name attribute of the legacy gmail-parser placement. | DOCUMENTED |
| 7 | `studentemail` | text | yes | — | Email address/contact field for the legacy gmail-parser placement; may contain PII. | DOCUMENTED |
| 8 | `companyname` | text | yes | — | Name attribute of the legacy gmail-parser placement. | DOCUMENTED |
| 9 | `jobprofile` | text | yes | — | Attribute `jobprofile` of a legacy gmail-parser placement. The source documents the name/type but not a separate business definition; treat it as jobprofile and verify before use. | UNKNOWN |
| 10 | `package` | text | yes | — | Numeric amount/package field for the legacy gmail-parser placement; confirm the unit/basis from the table notes before comparing. | DOCUMENTED |
| 11 | `location` | text | yes | — | Attribute `location` of a legacy gmail-parser placement. The source documents the name/type but not a separate business definition; treat it as location and verify before use. | UNKNOWN |
| 12 | `batch` | text | yes | — | Attribute `batch` of a legacy gmail-parser placement. The source documents the name/type but not a separate business definition; treat it as batch and verify before use. | UNKNOWN |
| 13 | `placementtype` | text | yes | — | Attribute `placementtype` of a legacy gmail-parser placement. The source documents the name/type but not a separate business definition; treat it as placementtype and verify before use. | UNKNOWN |
| 14 | `status` | text | yes | `'EXTRACTED'::text` | State/status field for the legacy gmail-parser placement; exact value vocabulary is not documented unless stated in the table notes. | INFERRED |
| 15 | `notes` | text | yes | — | Attribute `notes` of a legacy gmail-parser placement. The source documents the name/type but not a separate business definition; treat it as notes and verify before use. | UNKNOWN |
| 16 | `createdat` | timestamp with time zone | yes | `now()` | Creation timestamp for the legacy gmail-parser placement row (UTC where documented). | DOCUMENTED |
| 17 | `updatedat` | timestamp with time zone | yes | — | Last-update timestamp for the legacy gmail-parser placement row (UTC where documented). | DOCUMENTED |
| 18 | `jobuuid` | text | yes | — | UUID-style external/technical identifier for this legacy gmail-parser placement. | DOCUMENTED |

### Column constraints and notes

- **`id`** — text; NOT NULL; DEFAULT (gen_random_uuid())::text; PRIMARY KEY: studentplacements_pkey - PRIMARY KEY (id)
- **`gmailmessageid`** — text; NULL
- **`gmailmessageuuid`** — text; NULL
- **`sourcegroup`** — text; NULL
- **`sourcegroupemail`** — text; NULL
- **`studentname`** — text; NULL
- **`studentemail`** — text; NULL
- **`companyname`** — text; NULL
- **`jobprofile`** — text; NULL
- **`package`** — text; NULL
- **`location`** — text; NULL
- **`batch`** — text; NULL
- **`placementtype`** — text; NULL
- **`status`** — text; NULL; DEFAULT 'EXTRACTED'::text
- **`notes`** — text; NULL
- **`createdat`** — timestamp with time zone; NULL; DEFAULT now()
- **`updatedat`** — timestamp with time zone; NULL
- **`jobuuid`** — text; NULL

## Keys and indexes

- PRIMARY KEY: `studentplacements_pkey` — `PRIMARY KEY (id)`

**Indexes:**

- `idx_studentplacements_company`
- `idx_studentplacements_jobuuid`
- `idx_studentplacements_messageid`
- `idx_studentplacements_student`

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- None documented beyond the enforced FKs.

## Query capabilities

**Can answer:**
- Only historical/legacy inspection; table is empty.

**Cannot answer independently:**
- Answer current placement questions.

**Useful filters:** `gmailmessageid`, `studentname`, `companyname`, `status`

**Useful aggregations:** `COUNT(*)`

**Relevant joins:** none documented.

## SQL examples

```sql
SELECT * FROM public.studentplacements LIMIT 25;
```

**Status:** SCHEMA-DERIVED CATALOG INSPECTION — **NOT_EXECUTED**. This is not a business answer; it only shows the object's shape.

## Caveats

- 0 rows; superseded by job_placed_students; do not use as a source.

**PII/sensitivity:** high.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.studentplacements')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
