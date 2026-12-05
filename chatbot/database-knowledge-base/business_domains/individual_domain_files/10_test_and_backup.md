# Test Fixtures & Backup Tables

**Domain ID:** `test_and_backup`  
**Module:** Quality / Housekeeping  
**Purpose:** Pytest scratch tables and frozen pre-fix snapshots that mirror or preserve production data but are not production sources.

## Tables

- [`app_test.companies`](../../tables/individual_table_files/app_test__companies.md) — Pytest scratch table; mirrors public.companies with 5 columns. Not used in production.
- [`app_test.email_attachments`](../../tables/individual_table_files/app_test__email_attachments.md) — Pytest scratch table; mirrors public.email_attachments with 9 columns. Not used in production.
- [`app_test.emails`](../../tables/individual_table_files/app_test__emails.md) — Pytest scratch table; mirrors public.emails with 33 columns. Not used in production.
- [`app_test.funnel_counts`](../../tables/individual_table_files/app_test__funnel_counts.md) — Pytest scratch table; mirrors public.funnel_counts with 10 columns. Not used in production.
- [`app_test.offer_students`](../../tables/individual_table_files/app_test__offer_students.md) — Pytest scratch table; mirrors public.offer_students with 11 columns. Not used in production.
- [`app_test.offers`](../../tables/individual_table_files/app_test__offers.md) — Pytest scratch table; mirrors public.offers with 16 columns. Not used in production.
- [`app_test.opportunities`](../../tables/individual_table_files/app_test__opportunities.md) — Pytest scratch table; mirrors public.opportunities with 18 columns. Not used in production.
- [`app_test.shortlist_events`](../../tables/individual_table_files/app_test__shortlist_events.md) — Pytest scratch table; mirrors public.shortlist_events with 14 columns. Not used in production.
- [`app_test.shortlist_students`](../../tables/individual_table_files/app_test__shortlist_students.md) — Pytest scratch table; mirrors public.shortlist_students with 9 columns. Not used in production.
- [`app_test.student_placement_events`](../../tables/individual_table_files/app_test__student_placement_events.md) — Pytest scratch table; mirrors public.student_placement_events with 13 columns. Not used in production.
- [`public.job_placed_students_phase0_backup`](../../tables/individual_table_files/public__job_placed_students_phase0_backup.md) — Frozen copy of job_placed_students taken before the Phase 0 cleanup (906 rows). Not read by the application.
- [`public.job_placed_students_rockwell_20261020_bak`](../../tables/individual_table_files/public__job_placed_students_rockwell_20261020_bak.md) — Frozen pre-fix copy of job_placed_students (2 rows) kept for audit. Not read by the application.
- [`public.offer_students_rockwell_20261020_bak`](../../tables/individual_table_files/public__offer_students_rockwell_20261020_bak.md) — No documented purpose.
- [`public.offers_rockwell_20261020_bak`](../../tables/individual_table_files/public__offers_rockwell_20261020_bak.md) — No documented purpose.
- [`public.student_placement_events_rockwell_20261020_bak`](../../tables/individual_table_files/public__student_placement_events_rockwell_20261020_bak.md) — No documented purpose.

## Functions


## Answerable questions

- Which table is the live source?
- What was the pre-fix value?

## Boundaries and cautions

- Never use app_test or backup tables for production answers.
- Backups have no PK/FK and may be stale.
- app_test column names/counts match public, but types were not separately captured.

## Relevant join paths

- No cross-table join is required for the core questions; see the table files.

## Source references

- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/COMPLETE_TABLE_CATALOG.md`
- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md`
- `docs/system-audit/BUSINESS_LOGIC.md`, `TABLE_RELATIONSHIPS.md`, `CHATBOT_KNOWLEDGE_MAP.md`
