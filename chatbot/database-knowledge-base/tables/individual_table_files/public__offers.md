# `public.offers`

> **Object ID:** `TBL-public-offers` | **Domain:** `placements` | **Entity:** Offer batch  
> **Verification:** VERIFIED (schema) | **Snapshot:** 128 rows / 168 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.offers')`

## Purpose

One row per offer batch found in an email (company, role, CTC total/raw/basis, stipend, employment type, offer date, confidence, method). Linked to emails (cascade) and companies (set null).

## Business entity and domain

This table represents **Offer batch** in the **placements** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | character varying(32) | no | — | Surrogate identifier for one offer batch extracted from an email. | DOCUMENTED |
| 2 | `email_id` | character varying(32) | no | — | The email from which this offer was extracted. FK to emails(id) ON DELETE CASCADE. | DOCUMENTED |
| 3 | `company_id` | character varying(32) | yes | — | Company registry row for the offer; FK to companies(id) ON DELETE SET NULL. May be NULL when company extraction failed. | DOCUMENTED |
| 4 | `role` | text | yes | — | Role/designation named in the offer. Compared to jobs.jobprofile through fn_norm_role_v1/fn_role_job_score_v1, not a FK. | DOCUMENTED |
| 5 | `employment_type` | character varying(64) | yes | — | Employment type label (for example full-time/internship); exact vocabulary is not enumerated. | DOCUMENTED |
| 6 | `duration` | text | yes | — | Attribute `duration` of a offer batch. The source documents the name/type but not a separate business definition; treat it as duration and verify before use. | UNKNOWN |
| 7 | `stipend` | numeric | yes | — | Stipend amount for an internship/offer, where recorded. Unit/period is not explicitly documented. | DOCUMENTED |
| 8 | `ctc_total` | numeric | yes | — | Numeric total CTC for the offer, documented in rupees (not LPA). Read functions prefer it over ctc_raw and suppress packageinfo when it exists. | DOCUMENTED |
| 9 | `ctc_raw` | text | yes | — | Original CTC text from the mail when a clean numeric total is unavailable (for example '12 LPA + bonus'). | DOCUMENTED |
| 10 | `ctc_basis` | character varying(16) | yes | — | Records what the CTC number represents (for example fixed/total); exact vocabulary is not enumerated. | DOCUMENTED |
| 11 | `location` | text | yes | — | Attribute `location` of a offer batch. The source documents the name/type but not a separate business definition; treat it as location and verify before use. | UNKNOWN |
| 12 | `deadline` | date | yes | — | Deadline associated with the offer/acceptance, as a date (not timestamptz). | DOCUMENTED |
| 13 | `evidence` | text | yes | — | Attribute `evidence` of a offer batch. The source documents the name/type but not a separate business definition; treat it as evidence and verify before use. | UNKNOWN |
| 14 | `confidence` | double precision | no | — | Confidence of the offer extraction. | DOCUMENTED |
| 15 | `method` | character varying(32) | no | — | Method used to extract the offer (exact vocabulary not documented). | DOCUMENTED |
| 16 | `created_at` | timestamp with time zone | no | — | Creation timestamp for the offer batch row (UTC where documented). | DOCUMENTED |

### Column constraints and notes

- **`id`** — character varying(32); NOT NULL; PRIMARY KEY: pk_offers - PRIMARY KEY (id)
- **`email_id`** — character varying(32); NOT NULL; FOREIGN KEY: fk_offers_email_id_emails - FOREIGN KEY (email_id) REFERENCES emails(id) ON DELETE CASCADE
- **`company_id`** — character varying(32); NULL; FOREIGN KEY: fk_offers_company_id_companies - FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE SET NULL
- **`role`** — text; NULL
- **`employment_type`** — character varying(64); NULL
- **`duration`** — text; NULL
- **`stipend`** — Nullable numeric; period not documented.
- **`ctc_total`** — Nullable numeric; rupees. Do not compare directly to jobs.package (LPA).
- **`ctc_raw`** — Nullable text.
- **`ctc_basis`** — character varying(16); NULL
- **`location`** — text; NULL
- **`deadline`** — Nullable date.
- **`evidence`** — text; NULL
- **`confidence`** — double precision; NOT NULL double.
- **`method`** — character varying(32); NOT NULL
- **`created_at`** — timestamp with time zone; NOT NULL

## Keys and indexes

- FOREIGN KEY: `fk_offers_company_id_companies` — `FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE SET NULL`
- FOREIGN KEY: `fk_offers_email_id_emails` — `FOREIGN KEY (email_id) REFERENCES emails(id) ON DELETE CASCADE`
- PRIMARY KEY: `pk_offers` — `PRIMARY KEY (id)`

**Indexes:**

- `ix_offers_company_id`
- `ix_offers_created_at`
- `ix_offers_email_id`

## Relationships

### Physically enforced

- **fk_offer_students_offer_id_offers** — `public.offer_students(offer_id)` → `public.offers(id)`; ON DELETE CASCADE (`FK-08`).
- **fk_offers_company_id_companies** — `public.offers(company_id)` → `public.companies(id)`; ON DELETE SET NULL (`FK-09`).
- **fk_offers_email_id_emails** — `public.offers(email_id)` → `public.emails(id)`; ON DELETE CASCADE (`FK-10`).

### Logical / inferred

- **IR-16** — `public.offers.role` ↔ `public.jobs.jobprofile` via `fn_norm_role_v1 + fn_role_job_score_v1`; confidence MEDIUM. This is a matching heuristic, not a relational join. Never use equality as a substitute.

## Query capabilities

**Can answer:**
- Show company/role/CTC/stipend/employment type per offer.
- Link an offer to its email/company.
- Feed the placement projection.

**Cannot answer independently:**
- Guarantee uniqueness; re-extraction can duplicate.

**Useful filters:** `company_id`, `email_id`, `role`, `employment_type`, `ctc_total`, `deadline`

**Useful aggregations:** `COUNT(*)`, `avg(ctc_total)`, `min(ctc_total)`, `max(ctc_total)`

**Relevant joins:** emails.id; companies.id; offer_students.offer_id (FK CASCADE)

## Natural-language questions

- Show roll 99XXXXXXXX.
- Is this student placed?
- What is the CSE placement percentage?
- Branch-wise median package?
- What is the median package?
- Highest package this season?

## SQL examples

### Branch placement counts (`QE-09`)

```sql
SELECT s.branch, count(DISTINCT p.student_roll_no) AS placed
FROM public.job_placed_students p
LEFT JOIN public.student_branch_campus s ON s.roll_no = p.student_roll_no
GROUP BY s.branch
ORDER BY placed DESC;
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: branch counts. Caveat: NULL branch groups unresolved rolls.

### Median offer CTC (`QE-10`)

```sql
SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY ctc_total) AS median_ctc_rupees
FROM public.offers
WHERE ctc_total IS NOT NULL;
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: one numeric. Caveat: Rupees; do not mix with LPA.

## Caveats

- ctc_total is numeric rupees per CHATBOT_KNOWLEDGE_MAP; ctc_raw is text; ctc_basis records the basis.
- No unique key; duplicate offers are possible.

**PII/sensitivity:** low.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.offers')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
