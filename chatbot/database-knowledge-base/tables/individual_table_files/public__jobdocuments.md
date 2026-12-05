# `public.jobdocuments`

> **Object ID:** `TBL-public-jobdocuments` | **Domain:** `jobs_catalogue` | **Entity:** Job document metadata  
> **Verification:** VERIFIED (schema) | **Snapshot:** 119 rows / 144 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.jobdocuments')`

## Purpose

Per-job document metadata synced from Superset (documentidentifier unique, name, path, content type, size). Files are streamed by the API from disk.

## Business entity and domain

This table represents **Job document metadata** in the **jobs_catalogue** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | text | no | — | Surrogate primary identifier for a job document metadata row. | DOCUMENTED |
| 2 | `sysjobuuid` | text | no | — | Links this document to jobs.id. Logical relationship; no FK. | UNKNOWN |
| 3 | `documentidentifier` | text | no | — | Natural key for the remote document; unique and used for idempotent upsert. | DOCUMENTED |
| 4 | `documentname` | text | no | — | Filename/title shown to the user. | DOCUMENTED |
| 5 | `status` | text | no | — | State/status field for the job document metadata; exact value vocabulary is not documented unless stated in the table notes. | INFERRED |
| 6 | `posteddatetime` | timestamp with time zone | no | — | Publication timestamp for the job document metadata (UTC where documented). | DOCUMENTED |
| 7 | `updateddatetime` | timestamp with time zone | yes | — | Date/time value for the job document metadata (UTC where documented). | DOCUMENTED |
| 8 | `documentpath` | text | no | `''::text` | Server-local storage path for the downloaded file. Never accept an arbitrary path from a client. | DOCUMENTED |
| 9 | `contenttype` | text | no | `'application/octet-stream'::text` | MIME type used when streaming the document. | DOCUMENTED |
| 10 | `filesize` | bigint | no | `0` | Size of the stored file in bytes. | DOCUMENTED |

### Column constraints and notes

- **`id`** — text; NOT NULL; PRIMARY KEY: PK_JobDocuments - PRIMARY KEY (id)
- **`sysjobuuid`** — text; NOT NULL
- **`documentidentifier`** — text; NOT NULL; UNIQUE index.; unique secondary index IX_JobDocuments_DocumentIdentifier (column inferred from the index name)
- **`documentname`** — text; NOT NULL
- **`status`** — text; NOT NULL
- **`posteddatetime`** — timestamp with time zone; NOT NULL
- **`updateddatetime`** — timestamp with time zone; NULL
- **`documentpath`** — DEFAULT ''::text; NOT NULL text; server-local path.
- **`contenttype`** — text; NOT NULL; DEFAULT 'application/octet-stream'::text
- **`filesize`** — bigint; NOT NULL; DEFAULT 0

## Keys and indexes

- PRIMARY KEY: `PK_JobDocuments` — `PRIMARY KEY (id)`

**Indexes:**

- `IX_JobDocuments_DocumentIdentifier` — unique
- `IX_JobDocuments_SysJobUuid`

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- **IR-07** — `public.jobs.id` ↔ `public.jobdocuments.sysjobuuid` via `jobs.id = jobdocuments.sysjobuuid`; confidence HIGH. 

## Query capabilities

**Can answer:**
- List brochures/PDFs for a job.
- Get content type/size and the download link path.

**Cannot answer independently:**
- Search document contents; the DB stores metadata/path only.

**Useful filters:** `sysjobuuid`, `documentidentifier`, `contenttype`, `status`

**Useful aggregations:** `COUNT(*)`, `sum(filesize)`

**Relevant joins:** jobs.id = jobdocuments.sysjobuuid (logical, no FK)

## Natural-language questions

- What is the package/deadline for this job?
- Show the job description.
- Give me the job brochure.
- Documents for this job?

## SQL examples

### Job detail via API function (`QE-02`)

```sql
SELECT * FROM public.fn_api_select_jobdetail_v1('<job-id>');
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: job + courses/genders/stages/eligibility/documents. Caveat: Signature documented; output shape is JSON text.

### Job documents (`QE-16`)

```sql
SELECT documentname, contenttype, filesize
FROM public.jobdocuments
WHERE sysjobuuid = '<job-id>';
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: document metadata. Caveat: No binary in DB.

## Caveats

- Unique documentidentifier; binary is on the documents volume.

**PII/sensitivity:** low.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.jobdocuments')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
