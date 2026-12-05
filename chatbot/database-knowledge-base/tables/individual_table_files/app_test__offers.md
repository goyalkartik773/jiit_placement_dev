# `app_test.offers`

> **Object ID:** `TBL-app_test-offers` | **Domain:** `test_and_backup` | **Entity:** Test mirror of offers  
> **Verification:** DOCUMENTED (mirror parity; types not captured) | **Snapshot:** not captured rows / not captured  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'app_test' schema)`

## Purpose

Pytest scratch table; mirrors public.offers with 16 columns. Not used in production.

## Business entity and domain

This table represents **Test mirror of offers** in the **test_and_backup** domain. It is a test or backup artifact.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | not captured (mirror parity) | not captured | not captured | Surrogate identifier for one offer batch extracted from an email. Mirror of `public.offers.id`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 2 | `email_id` | not captured (mirror parity) | not captured | not captured | The email from which this offer was extracted. FK to emails(id) ON DELETE CASCADE. Mirror of `public.offers.email_id`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 3 | `company_id` | not captured (mirror parity) | not captured | not captured | Company registry row for the offer; FK to companies(id) ON DELETE SET NULL. May be NULL when company extraction failed. Mirror of `public.offers.company_id`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 4 | `role` | not captured (mirror parity) | not captured | not captured | Role/designation named in the offer. Compared to jobs.jobprofile through fn_norm_role_v1/fn_role_job_score_v1, not a FK. Mirror of `public.offers.role`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 5 | `employment_type` | not captured (mirror parity) | not captured | not captured | Employment type label (for example full-time/internship); exact vocabulary is not enumerated. Mirror of `public.offers.employment_type`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 6 | `duration` | not captured (mirror parity) | not captured | not captured | Attribute `duration` of a offer batch. The source documents the name/type but not a separate business definition; treat it as duration and verify before use. Mirror of `public.offers.duration`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | UNKNOWN |
| 7 | `stipend` | not captured (mirror parity) | not captured | not captured | Stipend amount for an internship/offer, where recorded. Unit/period is not explicitly documented. Mirror of `public.offers.stipend`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 8 | `ctc_total` | not captured (mirror parity) | not captured | not captured | Numeric total CTC for the offer, documented in rupees (not LPA). Read functions prefer it over ctc_raw and suppress packageinfo when it exists. Mirror of `public.offers.ctc_total`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 9 | `ctc_raw` | not captured (mirror parity) | not captured | not captured | Original CTC text from the mail when a clean numeric total is unavailable (for example '12 LPA + bonus'). Mirror of `public.offers.ctc_raw`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 10 | `ctc_basis` | not captured (mirror parity) | not captured | not captured | Records what the CTC number represents (for example fixed/total); exact vocabulary is not enumerated. Mirror of `public.offers.ctc_basis`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 11 | `location` | not captured (mirror parity) | not captured | not captured | Attribute `location` of a offer batch. The source documents the name/type but not a separate business definition; treat it as location and verify before use. Mirror of `public.offers.location`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | UNKNOWN |
| 12 | `deadline` | not captured (mirror parity) | not captured | not captured | Deadline associated with the offer/acceptance, as a date (not timestamptz). Mirror of `public.offers.deadline`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 13 | `evidence` | not captured (mirror parity) | not captured | not captured | Attribute `evidence` of a offer batch. The source documents the name/type but not a separate business definition; treat it as evidence and verify before use. Mirror of `public.offers.evidence`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | UNKNOWN |
| 14 | `confidence` | not captured (mirror parity) | not captured | not captured | Confidence of the offer extraction. Mirror of `public.offers.confidence`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 15 | `method` | not captured (mirror parity) | not captured | not captured | Method used to extract the offer (exact vocabulary not documented). Mirror of `public.offers.method`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |
| 16 | `created_at` | not captured (mirror parity) | not captured | not captured | Creation timestamp for the offer batch row (UTC where documented). Mirror of `public.offers.created_at`; the column name and count are verified identical to public, but the app_test type/nullability/default were not captured. | DOCUMENTED |

### Column constraints and notes

- **`id`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NOT NULL; PRIMARY KEY: pk_offers - PRIMARY KEY (id)
- **`email_id`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NOT NULL; FOREIGN KEY: fk_offers_email_id_emails - FOREIGN KEY (email_id) REFERENCES emails(id) ON DELETE CASCADE
- **`company_id`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(32); NULL; FOREIGN KEY: fk_offers_company_id_companies - FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE SET NULL
- **`role`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`employment_type`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(64); NULL
- **`duration`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`stipend`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> Nullable numeric; period not documented.
- **`ctc_total`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> Nullable numeric; rupees. Do not compare directly to jobs.package (LPA).
- **`ctc_raw`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> Nullable text.
- **`ctc_basis`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> character varying(16); NULL
- **`location`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`deadline`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> Nullable date.
- **`evidence`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> text; NULL
- **`confidence`** — not captured (mirror parity; app_test declares no keys/indexes of its own). public column -> double precision; NOT NULL double.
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

**Relevant joins:** mirrors public.offers

## SQL examples

```sql
SELECT * FROM app_test.offers LIMIT 25;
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
