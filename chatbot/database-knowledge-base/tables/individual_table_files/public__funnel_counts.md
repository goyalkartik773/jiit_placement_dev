# `public.funnel_counts`

> **Object ID:** `TBL-public-funnel_counts` | **Domain:** `student_events` | **Entity:** Hiring-funnel round count  
> **Verification:** VERIFIED (schema) | **Snapshot:** 12 rows / 80 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.funnel_counts')`

## Purpose

Per-email hiring-funnel counts (round name/order, count, method, confidence). FK to emails (cascade) and companies (set null).

## Business entity and domain

This table represents **Hiring-funnel round count** in the **student_events** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | character varying(32) | no | — | Surrogate primary identifier for a hiring-funnel round count row. | DOCUMENTED |
| 2 | `email_id` | character varying(32) | no | — | Foreign/technical identifier linking this hiring-funnel round count row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 3 | `company_id` | character varying(32) | yes | — | Foreign/technical identifier linking this hiring-funnel round count row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 4 | `round_name` | text | no | — | Name attribute of the hiring-funnel round count. | DOCUMENTED |
| 5 | `round_order` | integer | no | — | Ordering/sequence value for the hiring-funnel round count. | DOCUMENTED |
| 6 | `count` | integer | no | — | Count/aggregate value for the hiring-funnel round count. | DOCUMENTED |
| 7 | `evidence` | text | yes | — | Attribute `evidence` of a hiring-funnel round count. The source documents the name/type but not a separate business definition; treat it as evidence and verify before use. | UNKNOWN |
| 8 | `confidence` | double precision | no | — | Extraction/classification confidence for the hiring-funnel round count. | DOCUMENTED |
| 9 | `method` | character varying(32) | no | — | Extraction/detection method label for the hiring-funnel round count; vocabulary not documented. | INFERRED |
| 10 | `created_at` | timestamp with time zone | no | — | Creation timestamp for the hiring-funnel round count row (UTC where documented). | DOCUMENTED |

### Column constraints and notes

- **`id`** — character varying(32); NOT NULL; PRIMARY KEY: pk_funnel_counts - PRIMARY KEY (id)
- **`email_id`** — character varying(32); NOT NULL; FOREIGN KEY: fk_funnel_counts_email_id_emails - FOREIGN KEY (email_id) REFERENCES emails(id) ON DELETE CASCADE
- **`company_id`** — character varying(32); NULL; FOREIGN KEY: fk_funnel_counts_company_id_companies - FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE SET NULL
- **`round_name`** — text; NOT NULL
- **`round_order`** — integer; NOT NULL
- **`count`** — integer; NOT NULL
- **`evidence`** — text; NULL
- **`confidence`** — double precision; NOT NULL
- **`method`** — character varying(32); NOT NULL
- **`created_at`** — timestamp with time zone; NOT NULL

## Keys and indexes

- FOREIGN KEY: `fk_funnel_counts_company_id_companies` — `FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE SET NULL`
- FOREIGN KEY: `fk_funnel_counts_email_id_emails` — `FOREIGN KEY (email_id) REFERENCES emails(id) ON DELETE CASCADE`
- PRIMARY KEY: `pk_funnel_counts` — `PRIMARY KEY (id)`

**Indexes:**

- `ix_funnel_counts_company_id`
- `ix_funnel_counts_created_at`
- `ix_funnel_counts_email_id`

## Relationships

### Physically enforced

- **fk_funnel_counts_company_id_companies** — `public.funnel_counts(company_id)` → `public.companies(id)`; ON DELETE SET NULL (`FK-04`).
- **fk_funnel_counts_email_id_emails** — `public.funnel_counts(email_id)` → `public.emails(id)`; ON DELETE CASCADE (`FK-05`).

### Logical / inferred

- None documented beyond the enforced FKs.

## Query capabilities

**Can answer:**
- Show round-by-round counts for an email.
- Compare funnel stages for a company.

**Cannot answer independently:**
- Identify individual students; use shortlist_students for that.

**Useful filters:** `email_id`, `company_id`, `round_name`, `round_order`

**Useful aggregations:** `sum(count)`, `COUNT(*)`

**Relevant joins:** emails.id; companies.id

## Natural-language questions

- Show shortlist emails.
- Any offer mail from Amazon?
- Show this email notice.
- How many students per round?

## SQL examples

### Canonical offer emails (`QE-13`)

```sql
SELECT subject, sender, received_at, classification
FROM public.emails
WHERE is_canonical = true AND classification = 'offer'
ORDER BY received_at DESC NULLS LAST
LIMIT 20;
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: email rows. Caveat: 'offer' is an observed classification, not an enum.

## Caveats

- Field semantics are inferred from names; the writer was not read line-by-line.

**PII/sensitivity:** low.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.funnel_counts')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
