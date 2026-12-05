# `public.companies`

> **Object ID:** `TBL-public-companies` | **Domain:** `companies` | **Entity:** Company  
> **Verification:** VERIFIED (schema) | **Snapshot:** 153 rows / 104 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.companies')`

## Purpose

Canonical company registry: unique normalised name, aliases array, creation time. Referenced by every extraction table; read by the company-wise and notice queries.

## Business entity and domain

This table represents **Company** in the **companies** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | character varying(32) | no | — | Surrogate identifier for a company registry row; referenced by extraction tables through company_id. | DOCUMENTED |
| 2 | `name` | character varying(255) | no | — | The display name stored for the company. It is unique as raw text and is the name shown by company rollups. | DOCUMENTED |
| 3 | `raw_name` | text | yes | — | The original/un-normalised company string captured before display-name cleanup, where recorded. | DOCUMENTED |
| 4 | `aliases` | json | no | — | JSON array/list of alternate names associated with the company. Used to recognise variants; exact element schema is not documented. | DOCUMENTED |
| 5 | `created_at` | timestamp with time zone | no | — | When the company registry row was created (UTC timestamptz). | DOCUMENTED |

### Column constraints and notes

- **`id`** — NOT NULL; Primary key; character varying(32).
- **`name`** — character varying(255); NOT NULL; UNIQUE index on the raw name. Cross-table identity should use fn_norm_company_v1(name), which can collapse different raw names.; unique secondary index ix_companies_name (column inferred from the index name)
- **`raw_name`** — Nullable free text.
- **`aliases`** — JSON, NOT NULL; element schema not documented.
- **`created_at`** — timestamp with time zone; NOT NULL

## Keys and indexes

- PRIMARY KEY: `pk_companies` — `PRIMARY KEY (id)`

**Indexes:**

- `ix_companies_created_at`
- `ix_companies_name` — unique

## Relationships

### Physically enforced

- **fk_funnel_counts_company_id_companies** — `public.funnel_counts(company_id)` → `public.companies(id)`; ON DELETE SET NULL (`FK-04`).
- **fk_offers_company_id_companies** — `public.offers(company_id)` → `public.companies(id)`; ON DELETE SET NULL (`FK-09`).
- **fk_opportunities_company_id_companies** — `public.opportunities(company_id)` → `public.companies(id)`; ON DELETE SET NULL (`FK-11`).
- **fk_shortlist_events_company_id_companies** — `public.shortlist_events(company_id)` → `public.companies(id)`; ON DELETE SET NULL (`FK-14`).
- **fk_student_placement_events_company_id_companies** — `public.student_placement_events(company_id)` → `public.companies(id)`; ON DELETE SET NULL (`FK-17`).

### Logical / inferred

- **IR-01** — `public.jobs.company` ↔ `public.companies.name` via `fn_norm_company_v1(jobs.company) = fn_norm_company_v1(companies.name)`; confidence HIGH. Normalisation can collapse distinct raw names; not a referential guarantee.
- **IR-14** — `public.job_placed_students.company_name` ↔ `public.companies.name` via `fn_norm_company_v1(company_name) = fn_norm_company_v1(name)`; confidence HIGH. Text redundancy can drift.

## Query capabilities

**Can answer:**
- Resolve a company name/alias.
- Count jobs and placements per company.
- List company variants that normalise to one key.

**Cannot answer independently:**
- Prove legal entity identity; the registry is a text normalisation aid.

**Useful filters:** `name`, `raw_name`, `created_at`, `aliases`

**Useful aggregations:** `COUNT(*)`

**Relevant joins:** offers.company_id; opportunities.company_id; shortlist_events.company_id; student_placement_events.company_id; funnel_counts.company_id; jobs.company via fn_norm_company_v1 (inferred)

## Natural-language questions

- How many students did Amazon select?
- How many placements at Infosys?
- Who was shortlisted by Amazon?
- Shortlist for this company?
- Was this student rejected or selected?
- Show this student's events.
- Are Amazon and Amazon India the same?
- Which companies exist?
- Tell me about Amazon's hiring.
- How many jobs and placements at Amazon?

## SQL examples

### Mappings vs unique students for a company (`QE-05`)

```sql
SELECT count(*) AS mappings,
       count(DISTINCT student_roll_no) AS unique_students
FROM public.job_placed_students
WHERE fn_norm_company_v1(company_name) = fn_norm_company_v1('Amazon');
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: two counts. Caveat: Text company normalisation is not a FK.

### Shortlist roster (`QE-14`)

```sql
SELECT e.stage, s.roll_no, s.name, s.branch
FROM public.shortlist_events e
JOIN public.shortlist_students s ON s.shortlist_event_id = e.id
WHERE e.company_id = '<company-id>'
ORDER BY e.stage, s.roll_no;
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: shortlist rows. Caveat: Shortlist ≠ placement.

### Student events (`QE-15`)

```sql
SELECT event_type, normalized_status, event_date
FROM public.student_placement_events
WHERE roll_no = '99XXXXXXXX'
ORDER BY event_date;
```

**Status:** DOCUMENTED — **NOT_EXECUTED**. Returns: event rows. Caveat: Vocabulary not exhaustive.

## Caveats

- name is unique as raw text; fn_norm_company_v1(name) is the canonical key and is not unique.

**PII/sensitivity:** none.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.companies')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
