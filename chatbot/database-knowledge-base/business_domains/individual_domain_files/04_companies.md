# Company Identity & Rollups

**Domain ID:** `companies`  
**Module:** Companies  
**Purpose:** Canonical company registry and the normalisation key that collapses display-name variants across jobs, offers and the archive.

## Tables

- [`public.companies`](../../tables/individual_table_files/public__companies.md) — Canonical company registry: unique normalised name, aliases array, creation time. Referenced by every extraction table; read by the company-wise and notice queries.

## Functions

- [`fn_api_select_company_placements_v1`](../../functions/individual_function_files/public__fn_api_select_company_placements_v1.md) — READ_ONLY; builds a per-company rollup.
- [`fn_norm_company_v1`](../../functions/individual_function_files/public__fn_norm_company_v1.md) — PURE; canonical company key: lowercases, strips punctuation/legal suffixes (`pvt`, `ltd`, `inc`, `technologies`, …), collapses whitespace.
- [`fn_api_hist_company_v1`](../../functions/individual_function_files/public__fn_api_hist_company_v1.md) — READ_ONLY; archived company rollup, same shape as the live company-wise endpoint so the frontend can switch seasons without changing its parser.
- [`fn_hist_company_names_v1`](../../functions/individual_function_files/public__fn_hist_company_names_v1.md) — READ_ONLY; Definition documented; purpose not separately described.

## Answerable questions

- Which company is this?
- How many jobs and placements does company X have?
- Are 'Amazon' and 'Amazon India' the same company?
- Which companies hired in the archive?

## Boundaries and cautions

- companies.name is unique as raw text; the canonical key is fn_norm_company_v1(name).
- Two rows can normalise to the same key, so id-based and text-based joins can disagree.
- Company rollups count mappings, not necessarily unique heads.

## Rules that apply

- **R-03 Company normalisation:** Cross-table company identity uses fn_norm_company_v1(name), not raw name equality. companies.name is unique raw text, but the normalised key is not unique.

## Relevant join paths

- **JP-03 Offer → students → company:** public.offers → public.offer_students → public.companies; `offers.id = offer_students.offer_id; offers.company_id = companies.id` (FK)
- **JP-04 Normalised company rollup:** public.jobs → public.companies; `fn_norm_company_v1(jobs.company) = fn_norm_company_v1(companies.name)` (logical)
- **JP-07 Email → funnel/round counts:** public.emails → public.funnel_counts → public.companies; `emails.id = funnel_counts.email_id; funnel_counts.company_id = companies.id` (FK)
- **JP-08 Email → opportunity:** public.emails → public.opportunities → public.companies; `emails.id = opportunities.email_id; opportunities.company_id = companies.id` (FK)

## Source references

- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/COMPLETE_TABLE_CATALOG.md`
- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md`
- `docs/system-audit/BUSINESS_LOGIC.md`, `TABLE_RELATIONSHIPS.md`, `CHATBOT_KNOWLEDGE_MAP.md`
