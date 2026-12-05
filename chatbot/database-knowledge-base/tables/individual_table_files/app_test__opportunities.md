# `app_test.opportunities`

> **Object ID:** `TBL-app_test-opportunities` | **Domain:** `test_and_backup` | **Entity:** Test mirror of opportunities  
> **Verification:** DOCUMENTED (mirror parity; types not captured) | **Snapshot:** not captured rows / not captured  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'app_test' schema)`

## Purpose

Pytest scratch table; mirrors public.opportunities with 18 columns. Not used in production.

## Business entity and domain

This table represents **Test mirror of opportunities** in the **test_and_backup** domain. It is a test or backup artifact.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | not captured (mirror parity) | not captured | not captured | Surrogate primary identifier for a extracted opportunity/event row. Mirror of `public.opportunities.id`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 2 | `email_id` | not captured (mirror parity) | not captured | not captured | Foreign/technical identifier linking this extracted opportunity/event row to another entity; the documented relationship determines the target. Mirror of `public.opportunities.email_id`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 3 | `company_id` | not captured (mirror parity) | not captured | not captured | Foreign/technical identifier linking this extracted opportunity/event row to another entity; the documented relationship determines the target. Mirror of `public.opportunities.company_id`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 4 | `organization_name` | not captured (mirror parity) | not captured | not captured | Name attribute of the extracted opportunity/event. Mirror of `public.opportunities.organization_name`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 5 | `event_name` | not captured (mirror parity) | not captured | not captured | Name attribute of the extracted opportunity/event. Mirror of `public.opportunities.event_name`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 6 | `event_type` | not captured (mirror parity) | not captured | not captured | Attribute `event_type` of a extracted opportunity/event. The source documents the name/type but not a separate business definition; treat it as event type and verify before use. Mirror of `public.opportunities.event_type`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | UNKNOWN |
| 7 | `stages` | not captured (mirror parity) | not captured | not captured | JSON/structured payload for the extracted opportunity/event; element schema is not documented unless stated. Mirror of `public.opportunities.stages`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | INFERRED |
| 8 | `eligibility` | not captured (mirror parity) | not captured | not captured | JSON/structured payload for the extracted opportunity/event; element schema is not documented unless stated. Mirror of `public.opportunities.eligibility`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | INFERRED |
| 9 | `team_rules` | not captured (mirror parity) | not captured | not captured | JSON/structured payload for the extracted opportunity/event; element schema is not documented unless stated. Mirror of `public.opportunities.team_rules`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | INFERRED |
| 10 | `links` | not captured (mirror parity) | not captured | not captured | JSON/structured payload for the extracted opportunity/event; element schema is not documented unless stated. Mirror of `public.opportunities.links`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | INFERRED |
| 11 | `registration_link` | not captured (mirror parity) | not captured | not captured | Attribute `registration_link` of a extracted opportunity/event. The source documents the name/type but not a separate business definition; treat it as registration link and verify before use. Mirror of `public.opportunities.registration_link`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | UNKNOWN |
| 12 | `deadline` | not captured (mirror parity) | not captured | not captured | Deadline/date by which the extracted opportunity/event action must happen. Mirror of `public.opportunities.deadline`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 13 | `career_note` | not captured (mirror parity) | not captured | not captured | Attribute `career_note` of a extracted opportunity/event. The source documents the name/type but not a separate business definition; treat it as career note and verify before use. Mirror of `public.opportunities.career_note`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | UNKNOWN |
| 14 | `is_revision_of` | not captured (mirror parity) | not captured | not captured | Boolean indicator for the extracted opportunity/event. Mirror of `public.opportunities.is_revision_of`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 15 | `evidence` | not captured (mirror parity) | not captured | not captured | Attribute `evidence` of a extracted opportunity/event. The source documents the name/type but not a separate business definition; treat it as evidence and verify before use. Mirror of `public.opportunities.evidence`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | UNKNOWN |
| 16 | `confidence` | not captured (mirror parity) | not captured | not captured | Extraction/classification confidence for the extracted opportunity/event. Mirror of `public.opportunities.confidence`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 17 | `method` | not captured (mirror parity) | not captured | not captured | Extraction/detection method label for the extracted opportunity/event; vocabulary not documented. Mirror of `public.opportunities.method`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | INFERRED |
| 18 | `created_at` | not captured (mirror parity) | not captured | not captured | Creation timestamp for the extracted opportunity/event row (UTC where documented). Mirror of `public.opportunities.created_at`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |

### Column constraints and notes

- **`id`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NOT NULL; PRIMARY KEY: pk_opportunities - PRIMARY KEY (id)
- **`email_id`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NOT NULL; FOREIGN KEY: fk_opportunities_email_id_emails - FOREIGN KEY (email_id) REFERENCES emails(id) ON DELETE CASCADE
- **`company_id`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NULL; FOREIGN KEY: fk_opportunities_company_id_companies - FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE SET NULL
- **`organization_name`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`event_name`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`event_type`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(64); NULL
- **`stages`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> json; NOT NULL
- **`eligibility`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> json; NOT NULL
- **`team_rules`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> json; NOT NULL
- **`links`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> json; NOT NULL
- **`registration_link`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`deadline`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> date; NULL
- **`career_note`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`is_revision_of`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NULL; FOREIGN KEY: fk_opportunities_is_revision_of_emails - FOREIGN KEY (is_revision_of) REFERENCES emails(id) ON DELETE SET NULL
- **`evidence`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`confidence`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> double precision; NOT NULL
- **`method`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NOT NULL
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

**Relevant joins:** mirrors public.opportunities

## SQL examples

```sql
SELECT * FROM app_test.opportunities LIMIT 25;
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
