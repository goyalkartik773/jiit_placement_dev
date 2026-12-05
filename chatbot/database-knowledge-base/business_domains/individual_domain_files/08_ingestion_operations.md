# Ingestion, Workers & Admin Operations

**Domain ID:** `ingestion_operations`  
**Module:** Operations  
**Purpose:** Raw Gmail cache, legacy extraction, worker state/logs and admin run history that keep the data pipeline observable.

## Tables

- [`public.gmailmessages`](../../tables/individual_table_files/public__gmailmessages.md) — Raw Gmail message cache (headers, bodies, snippet, labels, source group). Written by fn_api_insert_gmailmessage_v001; unique gmailmessageid; drives the mailbox status counters.
- [`public.gmailattachments`](../../tables/individual_table_files/public__gmailattachments.md) — Raw attachment cache written by the Gmail sync path: unique gmailattachmentid, owning message UUID, on-disk filepath and extracted text.
- [`public.emailextractions`](../../tables/individual_table_files/public__emailextractions.md) — Legacy/secondary extraction store keyed by Gmail message UUID (39 columns covering job, event, student and validation fields). One row per message; still written by fn_api_save_emailextraction_v001.
- [`public.admin_script_runs`](../../tables/individual_table_files/public__admin_script_runs.md) — Audit trail of admin-triggered long-running jobs (gmail_sync, jobs_sync, offer_sync and the delete jobs). Written by fn_api_script_run_begin_v1 / fn_api_script_run_finish_v1 / fn_api_script_run_log_v1; read by fn_api_select_script_runs_v1 and the Admin Activity screen.
- [`public.admin_worker_logs`](../../tables/individual_table_files/public__admin_worker_logs.md) — Append-only worker log (the largest table). Written by fn_api_worker_log_v1 from the worker supervisor; read by fn_api_worker_logs_since_v1 for the SSE stream and catch-up.
- [`public.admin_workers`](../../tables/individual_table_files/public__admin_workers.md) — One row per supervised background worker (imap, matching, superset): desired_state, observed state, host id, metrics JSON, restart count and heartbeat timestamps. Written by the fn_api_worker_* functions; read by fn_api_workers_v1.
- [`public.studentplacements`](../../tables/individual_table_files/public__studentplacements.md) — LEGACY camelCase table from the original Gmail parser (gmailmessageid, studentname, companyname, status). Currently EMPTY (0 rows); superseded by job_placed_students.
- [`public.alembic_version`](../../tables/individual_table_files/public__alembic_version.md) — Alembic revision stamp of the Python placement pipeline. Single row, not read by the API.
- [`public.__EFMigrationsHistory`](../../tables/individual_table_files/public____EFMigrationsHistory.md) — EF Core migration ledger from the pre-function data layer. The current application never reads it (the .NET data access is raw SQL over functions).

## Functions

- [`fn_api_insert_gmailmessage_v001`](../../functions/individual_function_files/public__fn_api_insert_gmailmessage_v001.md) — WRITE; validates that the Gmail id is present, then upserts the cached message; timestamps are set server-side; `processingstatus` starts at `RECEIVED`.
- [`fn_api_insert_gmailattachment_v001`](../../functions/individual_function_files/public__fn_api_insert_gmailattachment_v001.md) — WRITE; an `ON CONFLICT (gmailattachmentid) DO UPDATE` that **preserves an existing `extractedtext`** when the incoming value is null/empty - so a re-sync cannot wipe OCR/text already produced.
- [`fn_api_update_gmailmessage_status_v001`](../../functions/individual_function_files/public__fn_api_update_gmailmessage_status_v001.md) — WRITE; status transition only (e.g.
- [`fn_api_save_emailextraction_v001`](../../functions/individual_function_files/public__fn_api_save_emailextraction_v001.md) — WRITE; one row per message carrying the **whole** LLM extraction as typed columns; `_students` is stored as JSON text.
- [`fn_api_select_gmailmessages_v1`](../../functions/individual_function_files/public__fn_api_select_gmailmessages_v1.md) — READ_ONLY; the raw-mailbox browser with three independent filters.
- [`fn_api_select_gmailmessage_v1`](../../functions/individual_function_files/public__fn_api_select_gmailmessage_v1.md) — READ_ONLY; one message with its attachments and legacy extraction; `status` reports found/not-found.
- [`fn_api_select_emailextraction_v1`](../../functions/individual_function_files/public__fn_api_select_emailextraction_v1.md) — READ_ONLY; simple lookup by `sysgmailmessageuuid`.
- [`fn_api_select_reviewqueue_v1`](../../functions/individual_function_files/public__fn_api_select_reviewqueue_v1.md) — READ_ONLY; filters on the extraction's processing/validation state; paginated.
- [`fn_api_select_script_runs_v1`](../../functions/individual_function_files/public__fn_api_select_script_runs_v1.md) — READ_ONLY; run history, newest first, optional exact `script` filter.
- [`fn_api_worker_heartbeat_v1`](../../functions/individual_function_files/public__fn_api_worker_heartbeat_v1.md) — WRITE; Definition documented; purpose not separately described.
- [`fn_api_worker_success_v1`](../../functions/individual_function_files/public__fn_api_worker_success_v1.md) — WRITE; Definition documented; purpose not separately described.
- [`fn_api_worker_set_state_v1`](../../functions/individual_function_files/public__fn_api_worker_set_state_v1.md) — WRITE; Definition documented; purpose not separately described.
- [`fn_api_worker_set_desired_v1`](../../functions/individual_function_files/public__fn_api_worker_set_desired_v1.md) — WRITE; Definition documented; purpose not separately described.
- [`fn_api_worker_log_v1`](../../functions/individual_function_files/public__fn_api_worker_log_v1.md) — WRITE; Definition documented; purpose not separately described.
- [`fn_api_worker_logs_since_v1`](../../functions/individual_function_files/public__fn_api_worker_logs_since_v1.md) — READ_ONLY; powers the SSE stream's catch-up; never offsets, so log growth cannot cause duplicates/skips.
- [`fn_api_worker_log_prune_v1`](../../functions/individual_function_files/public__fn_api_worker_log_prune_v1.md) — DESTRUCTIVE; Definition documented; purpose not separately described.
- [`fn_api_workers_v1`](../../functions/individual_function_files/public__fn_api_workers_v1.md) — READ_ONLY; Definition documented; purpose not separately described.
- [`fn_api_delete_all_gmail_v001`](../../functions/individual_function_files/public__fn_api_delete_all_gmail_v001.md) — DESTRUCTIVE; destructive mailbox reset.
- [`fn_api_delete_all_jobs_v001`](../../functions/individual_function_files/public__fn_api_delete_all_jobs_v001.md) — DESTRUCTIVE; returns the on-disk paths so the API can delete the files after the transaction; `job_placed_students` rows disappear via the cascading FK.
- [`fn_api_delete_all_placed_students_v001`](../../functions/individual_function_files/public__fn_api_delete_all_placed_students_v001.md) — DESTRUCTIVE; clears the dashboard mapping only; source offers/extractions remain.

## Answerable questions

- Is mail ingestion healthy?
- What did the last sync do?
- How many messages are cached?
- Which worker is running/failed?

## Boundaries and cautions

- Admin/worker data is not part of the public chatbot scope.
- Raw mail and extractions contain PII and must not be exposed.
- studentplacements is a legacy empty table and is not a source of truth.

## Relevant join paths

- **JP-09 Raw Gmail reconciliation:** public.gmailmessages → public.gmailattachments → public.emailextractions → public.emails; `gmailmessages.gmailmessageid = emails.gmail_message_id; gmailmessages.id = child.sysgmailmessageuuid` (logical)

## Source references

- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/COMPLETE_TABLE_CATALOG.md`
- `docs/system-audit/POSTGRES_FUNCTION_CATALOG.md`
- `docs/system-audit/BUSINESS_LOGIC.md`, `TABLE_RELATIONSHIPS.md`, `CHATBOT_KNOWLEDGE_MAP.md`
