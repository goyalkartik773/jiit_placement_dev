# `public.opportunities`

> **Object ID:** `TBL-public-opportunities` | **Domain:** `notices_email` | **Entity:** Extracted opportunity/event  
> **Verification:** VERIFIED (schema) | **Snapshot:** 237 rows / 448 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.opportunities')`

## Purpose

Opportunity/event rows extracted from emails (job postings, deadlines, eligibility, stages, links, team rules). Linked to emails and companies.

## Business entity and domain

This table represents **Extracted opportunity/event** in the **notices_email** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | character varying(32) | no | — | Surrogate primary identifier for a extracted opportunity/event row. | DOCUMENTED |
| 2 | `email_id` | character varying(32) | no | — | Foreign/technical identifier linking this extracted opportunity/event row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 3 | `company_id` | character varying(32) | yes | — | Foreign/technical identifier linking this extracted opportunity/event row to another entity; the documented relationship determines the target. | DOCUMENTED |
| 4 | `organization_name` | text | yes | — | Name attribute of the extracted opportunity/event. | DOCUMENTED |
| 5 | `event_name` | text | yes | — | Name attribute of the extracted opportunity/event. | DOCUMENTED |
| 6 | `event_type` | character varying(64) | yes | — | Attribute `event_type` of a extracted opportunity/event. The source documents the name/type but not a separate business definition; treat it as event type and verify before use. | UNKNOWN |
| 7 | `stages` | json | no | — | JSON/structured payload for the extracted opportunity/event; element schema is not documented unless stated. | INFERRED |
| 8 | `eligibility` | json | no | — | JSON/structured payload for the extracted opportunity/event; element schema is not documented unless stated. | INFERRED |
| 9 | `team_rules` | json | no | — | JSON/structured payload for the extracted opportunity/event; element schema is not documented unless stated. | INFERRED |
| 10 | `links` | json | no | — | JSON/structured payload for the extracted opportunity/event; element schema is not documented unless stated. | INFERRED |
| 11 | `registration_link` | text | yes | — | Attribute `registration_link` of a extracted opportunity/event. The source documents the name/type but not a separate business definition; treat it as registration link and verify before use. | UNKNOWN |
| 12 | `deadline` | date | yes | — | Deadline/date by which the extracted opportunity/event action must happen. | DOCUMENTED |
| 13 | `career_note` | text | yes | — | Attribute `career_note` of a extracted opportunity/event. The source documents the name/type but not a separate business definition; treat it as career note and verify before use. | UNKNOWN |
| 14 | `is_revision_of` | character varying(32) | yes | — | Boolean indicator for the extracted opportunity/event. | DOCUMENTED |
| 15 | `evidence` | text | yes | — | Attribute `evidence` of a extracted opportunity/event. The source documents the name/type but not a separate business definition; treat it as evidence and verify before use. | UNKNOWN |
| 16 | `confidence` | double precision | no | — | Extraction/classification confidence for the extracted opportunity/event. | DOCUMENTED |
| 17 | `method` | character varying(32) | no | — | Extraction/detection method label for the extracted opportunity/event; vocabulary not documented. | INFERRED |
| 18 | `created_at` | timestamp with time zone | no | — | Creation timestamp for the extracted opportunity/event row (UTC where documented). | DOCUMENTED |

### Column constraints and notes

- **`id`** — character varying(32); NOT NULL; PRIMARY KEY: pk_opportunities - PRIMARY KEY (id)
- **`email_id`** — character varying(32); NOT NULL; FOREIGN KEY: fk_opportunities_email_id_emails - FOREIGN KEY (email_id) REFERENCES emails(id) ON DELETE CASCADE
- **`company_id`** — character varying(32); NULL; FOREIGN KEY: fk_opportunities_company_id_companies - FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE SET NULL
- **`organization_name`** — text; NULL
- **`event_name`** — text; NULL
- **`event_type`** — character varying(64); NULL
- **`stages`** — json; NOT NULL
- **`eligibility`** — json; NOT NULL
- **`team_rules`** — json; NOT NULL
- **`links`** — json; NOT NULL
- **`registration_link`** — text; NULL
- **`deadline`** — date; NULL
- **`career_note`** — text; NULL
- **`is_revision_of`** — character varying(32); NULL; FOREIGN KEY: fk_opportunities_is_revision_of_emails - FOREIGN KEY (is_revision_of) REFERENCES emails(id) ON DELETE SET NULL
- **`evidence`** — text; NULL
- **`confidence`** — double precision; NOT NULL
- **`method`** — character varying(32); NOT NULL
- **`created_at`** — timestamp with time zone; NOT NULL

## Keys and indexes

- FOREIGN KEY: `fk_opportunities_company_id_companies` — `FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE SET NULL`
- FOREIGN KEY: `fk_opportunities_email_id_emails` — `FOREIGN KEY (email_id) REFERENCES emails(id) ON DELETE CASCADE`
- FOREIGN KEY: `fk_opportunities_is_revision_of_emails` — `FOREIGN KEY (is_revision_of) REFERENCES emails(id) ON DELETE SET NULL`
- PRIMARY KEY: `pk_opportunities` — `PRIMARY KEY (id)`

**Indexes:**

- `ix_opportunities_company_id`
- `ix_opportunities_created_at`
- `ix_opportunities_deadline`
- `ix_opportunities_email_id`
- `ix_opportunities_event_type`

## Relationships

### Physically enforced

- **fk_opportunities_company_id_companies** — `public.opportunities(company_id)` → `public.companies(id)`; ON DELETE SET NULL (`FK-11`).
- **fk_opportunities_email_id_emails** — `public.opportunities(email_id)` → `public.emails(id)`; ON DELETE CASCADE (`FK-12`).
- **fk_opportunities_is_revision_of_emails** — `public.opportunities(is_revision_of)` → `public.emails(id)`; ON DELETE SET NULL (`FK-13`).

### Logical / inferred

- None documented beyond the enforced FKs.

## Query capabilities

**Can answer:**
- Show event/job opportunity postings from mail.
- Read stages/eligibility/team rules/links as JSON.
- Link to the source email/company.

**Cannot answer independently:**
- Replace jobs or placements; this is an extraction layer.

**Useful filters:** `event_type`, `company_id`, `email_id`, `deadline`

**Useful aggregations:** `COUNT(*)`, `COUNT(DISTINCT company_id)`

**Relevant joins:** emails.id; companies.id; emails.id via is_revision_of

## SQL examples

```sql
SELECT * FROM public.opportunities LIMIT 25;
```

**Status:** SCHEMA-DERIVED CATALOG INSPECTION — **NOT_EXECUTED**. This is not a business answer; it only shows the object's shape.

## Caveats

- JSON payload semantics are not individually documented.

**PII/sensitivity:** low.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.opportunities')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
