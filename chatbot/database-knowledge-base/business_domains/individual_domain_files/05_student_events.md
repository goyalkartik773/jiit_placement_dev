# Shortlists, Funnel & Student Events

**Domain ID:** `student_events`  
**Module:** Placements  
**Purpose:** The per-student outcome trail extracted from placement mail: shortlist/rejection events, round counts and normalized status events.

## Tables

- [`public.shortlist_events`](../../tables/individual_table_files/public__shortlist_events.md) — Shortlist/rejection event per email+company with stage, interview dates, selection process and confidence.
- [`public.shortlist_students`](../../tables/individual_table_files/public__shortlist_students.md) — One row per shortlisted student (roll, name, branch, status) belonging to a shortlist_events row (cascade delete).
- [`public.funnel_counts`](../../tables/individual_table_files/public__funnel_counts.md) — Per-email hiring-funnel counts (round name/order, count, method, confidence). FK to emails (cascade) and companies (set null).
- [`public.student_placement_events`](../../tables/individual_table_files/public__student_placement_events.md) — Normalised per-student status events (placed / shortlisted / rejected ...) derived from emails; unique (email_id, roll_no, event_type). Largest live event table.

## Functions

- [`fn_api_select_email_notices_v1`](../../functions/individual_function_files/public__fn_api_select_email_notices_v1.md) — READ_ONLY; the email-notice browser.
- [`fn_api_select_email_notice_detail_v1`](../../functions/individual_function_files/public__fn_api_select_email_notice_detail_v1.md) — READ_ONLY; one canonical email with its attachment metadata, funnel rounds and shortlisted students.

## Answerable questions

- Who was shortlisted for company X?
- Which stage is a student at?
- How many students were in each round?
- Was a student rejected or selected?

## Boundaries and cautions

- A shortlist row is not a placement; selection/placement lives in job_placed_students.
- Absence of a row does not prove rejection; the system records what mail said.
- Stage and event_type vocabularies are not exhaustively documented.

## Rules that apply

- **R-19 Shortlist ≠ placement ≠ rejection:** Shortlist/rejection rows record what mail announced. A placement is only a job_placed_students mapping; absence of an event is not proof of rejection.
- **R-20 Event vocabularies incomplete:** event_type/normalized_status/stage values are not exhaustively documented. Filter known values and surface unknowns rather than guessing.

## Relevant join paths

- **JP-06 Email → shortlist → students:** public.emails → public.shortlist_events → public.shortlist_students; `emails.id = shortlist_events.email_id; shortlist_events.id = shortlist_students.shortlist_event_id` (FK)
- **JP-07 Email → funnel/round counts:** public.emails → public.funnel_counts → public.companies; `emails.id = funnel_counts.email_id; funnel_counts.company_id = companies.id` (FK)

## Source references

- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/COMPLETE_TABLE_CATALOG.md`
- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md`
- `docs/system-audit/BUSINESS_LOGIC.md`, `TABLE_RELATIONSHIPS.md`, `CHATBOT_KNOWLEDGE_MAP.md`
