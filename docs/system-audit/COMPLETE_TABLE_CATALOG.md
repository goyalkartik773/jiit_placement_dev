# Complete Table Catalog

Live production database `jiit_placement` on PostgreSQL 18.6. Metadata captured **2026-11-12 (UTC)** from `pg_class`, `pg_attribute`, `pg_constraint`, `pg_indexes` and the `information_schema` views. Row counts are exact `count(*)` values at capture time; sizes are `pg_total_relation_size` including indexes and TOAST.

Scope: 34 relations in `public` (including five backup tables), 11 in `hist`, 10 in `app_test`. There are **no views, materialised views or triggers** anywhere.

Column notation: *Nullable* = whether the column accepts NULL. *Default* is the recorded `pg_get_expr` default (``—`` = none).

---

## `public` schema — live season 2026-27

### `public.__EFMigrationsHistory`

**Rows:** 1 &nbsp;|&nbsp; **Total size:** 24 kB

EF Core migration ledger from the pre-function data layer. The current application never reads it (the .NET data access is raw SQL over functions).

**Keys / checks**

- PRIMARY KEY: `PK___EFMigrationsHistory` — `PRIMARY KEY ("MigrationId")`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `MigrationId` | character varying(150) | no | — |
| 2 | `ProductVersion` | character varying(32) | no | — |

---

### `public.admin_script_runs`

**Rows:** 8497 &nbsp;|&nbsp; **Total size:** 16 MB

Audit trail of admin-triggered long-running jobs (gmail_sync, jobs_sync, offer_sync and the delete jobs). Written by fn_api_script_run_begin_v1 / fn_api_script_run_finish_v1 / fn_api_script_run_log_v1; read by fn_api_select_script_runs_v1 and the Admin Activity screen.

**Keys / checks**

- PRIMARY KEY: `pk_admin_script_runs` — `PRIMARY KEY (id)`

**Additional indexes**

- `ix_admin_script_runs_script`
- `ix_admin_script_runs_startedat`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | text | no | `(gen_random_uuid())::text` |
| 2 | `script` | text | no | — |
| 3 | `status` | text | no | — |
| 4 | `username` | text | yes | — |
| 5 | `message` | text | yes | — |
| 6 | `counters` | jsonb | yes | — |
| 7 | `output` | jsonb | yes | — |
| 8 | `error` | text | yes | — |
| 9 | `durationms` | integer | yes | — |
| 10 | `startedat` | timestamp with time zone | no | `now()` |
| 11 | `finishedat` | timestamp with time zone | yes | — |
| 12 | `run_trigger` | text | yes | — |

---

### `public.admin_worker_logs`

**Rows:** 442367 &nbsp;|&nbsp; **Total size:** 164 MB

Append-only worker log (the largest table). Written by fn_api_worker_log_v1 from the worker supervisor; read by fn_api_worker_logs_since_v1 for the SSE stream and catch-up.

**Keys / checks**

- CHECK: `ck_admin_worker_logs_severity` — `CHECK ((severity = ANY (ARRAY['DEBUG'::text, 'INFO'::text, 'WARN'::text, 'ERROR'::text])))`
- PRIMARY KEY: `pk_admin_worker_logs` — `PRIMARY KEY (id)`

**Additional indexes**

- `ix_admin_worker_logs_run`
- `ix_admin_worker_logs_ts`
- `ix_admin_worker_logs_worker`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | bigint | no | `nextval('admin_worker_logs_id_seq'::regclass)` |
| 2 | `worker` | text | no | — |
| 3 | `run_id` | text | yes | — |
| 4 | `ts` | timestamp with time zone | no | `now()` |
| 5 | `severity` | text | no | `'INFO'::text` |
| 6 | `event` | text | no | `'log'::text` |
| 7 | `message` | text | no | `''::text` |

---

### `public.admin_workers`

**Rows:** 3 &nbsp;|&nbsp; **Total size:** 104 kB

One row per supervised background worker (imap, matching, superset): desired_state, observed state, host id, metrics JSON, restart count and heartbeat timestamps. Written by the fn_api_worker_* functions; read by fn_api_workers_v1.

**Keys / checks**

- CHECK: `ck_admin_workers_desired` — `CHECK ((desired_state = ANY (ARRAY['running'::text, 'stopped'::text])))`
- CHECK: `ck_admin_workers_state` — `CHECK ((state = ANY (ARRAY['STOPPED'::text, 'STARTING'::text, 'RECONCILING'::text, 'RUNNING'::text, 'STOPPING'::text, 'FAILED'::text, 'DEGRADED'::text])))`
- PRIMARY KEY: `pk_admin_workers` — `PRIMARY KEY (worker)`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `worker` | text | no | — |
| 2 | `desired_state` | text | no | `'stopped'::text` |
| 3 | `state` | text | no | `'STOPPED'::text` |
| 4 | `state_since` | timestamp with time zone | no | `now()` |
| 5 | `heartbeat_at` | timestamp with time zone | yes | — |
| 6 | `last_success_at` | timestamp with time zone | yes | — |
| 7 | `last_error` | text | yes | — |
| 8 | `restart_count` | integer | no | `0` |
| 9 | `host_id` | text | no | `''::text` |
| 10 | `metrics` | jsonb | no | `'{}'::jsonb` |
| 11 | `updated_at` | timestamp with time zone | no | `now()` |

---

### `public.alembic_version`

**Rows:** 1 &nbsp;|&nbsp; **Total size:** 24 kB

Alembic revision stamp of the Python placement pipeline. Single row, not read by the API.

**Keys / checks**

- PRIMARY KEY: `alembic_version_pkc` — `PRIMARY KEY (version_num)`

**Additional indexes**

- `alembic_version_pkc` — unique

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `version_num` | character varying(32) | no | — |

---

### `public.companies`

**Rows:** 153 &nbsp;|&nbsp; **Total size:** 104 kB

Canonical company registry: unique normalised name, aliases array, creation time. Referenced by every extraction table; read by the company-wise and notice queries.

**Keys / checks**

- PRIMARY KEY: `pk_companies` — `PRIMARY KEY (id)`

**Additional indexes**

- `ix_companies_created_at`
- `ix_companies_name` — unique

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | character varying(32) | no | — |
| 2 | `name` | character varying(255) | no | — |
| 3 | `raw_name` | text | yes | — |
| 4 | `aliases` | json | no | — |
| 5 | `created_at` | timestamp with time zone | no | — |

---

### `public.email_attachments`

**Rows:** 624 &nbsp;|&nbsp; **Total size:** 1200 kB

One row per attachment of a pipeline email (path, mime type, size, extracted text). FK email_id -> emails(id) ON DELETE CASCADE.

**Keys / checks**

- FOREIGN KEY: `fk_email_attachments_email_id_emails` — `FOREIGN KEY (email_id) REFERENCES emails(id) ON DELETE CASCADE`
- PRIMARY KEY: `pk_email_attachments` — `PRIMARY KEY (id)`

**Additional indexes**

- `ix_email_attachments_email_id`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | character varying(32) | no | — |
| 2 | `email_id` | character varying(32) | no | — |
| 3 | `gmail_attachment_id` | character varying(512) | yes | — |
| 4 | `filename` | text | yes | — |
| 5 | `mime_type` | character varying(255) | yes | — |
| 6 | `file_size` | integer | yes | — |
| 7 | `extracted_text` | text | yes | — |
| 8 | `method` | character varying(32) | yes | — |
| 9 | `created_at` | timestamp with time zone | no | — |

---

### `public.emailextractions`

**Rows:** 24 &nbsp;|&nbsp; **Total size:** 176 kB

Legacy/secondary extraction store keyed by Gmail message UUID (39 columns covering job, event, student and validation fields). One row per message; still written by fn_api_save_emailextraction_v001.

**Keys / checks**

- PRIMARY KEY: `pk_emailextractions` — `PRIMARY KEY (id)`

**Additional indexes**

- `ix_emailextractions_category`
- `ix_emailextractions_processingstatus`
- `ix_emailextractions_sysgmailmessageuuid` — unique

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | text | no | — |
| 2 | `sysgmailmessageuuid` | text | no | — |
| 3 | `category` | text | no | `'irrelevant'::text` |
| 4 | `isrelevant` | boolean | no | `false` |
| 5 | `rejectionreason` | text | yes | — |
| 6 | `title` | text | yes | — |
| 7 | `content` | text | yes | — |
| 8 | `source` | text | yes | — |
| 9 | `company` | text | yes | — |
| 10 | `role` | text | yes | — |
| 11 | `packagelpa` | numeric | yes | — |
| 12 | `packagedetails` | text | yes | — |
| 13 | `jobtype` | text | yes | — |
| 14 | `location` | text | yes | — |
| 15 | `joiningdate` | text | yes | — |
| 16 | `deadline` | text | yes | — |
| 17 | `interviewdate` | text | yes | — |
| 18 | `round` | text | yes | — |
| 19 | `venue` | text | yes | — |
| 20 | `eventname` | text | yes | — |
| 21 | `topic` | text | yes | — |
| 22 | `speaker` | text | yes | — |
| 23 | `startdate` | text | yes | — |
| 24 | `enddate` | text | yes | — |
| 25 | `registrationdeadline` | text | yes | — |
| 26 | `registrationlink` | text | yes | — |
| 27 | `prizepool` | text | yes | — |
| 28 | `teamsize` | text | yes | — |
| 29 | `organizer` | text | yes | — |
| 30 | `eligibilitycriteria` | text | yes | — |
| 31 | `hiringflow` | text | yes | — |
| 32 | `students` | text | yes | — |
| 33 | `totalstudents` | integer | no | `0` |
| 34 | `links` | text | yes | — |
| 35 | `additionalinfo` | text | yes | — |
| 36 | `processingstatus` | text | no | `'RECEIVED'::text` |
| 37 | `validationmessage` | text | yes | — |
| 38 | `createdat` | timestamp with time zone | no | `now()` |
| 39 | `updatedat` | timestamp with time zone | yes | — |

---

### `public.emails`

**Rows:** 747 &nbsp;|&nbsp; **Total size:** 13 MB

Canonical pipeline email: Gmail/thread ids, sender/recipients, subject, bodies, classification and confidence, canonical/dedup/revision links, processing status. Central fact table of the ingestion model.

**Keys / checks**

- FOREIGN KEY: `fk_emails_dedup_of_emails` — `FOREIGN KEY (dedup_of) REFERENCES emails(id) ON DELETE SET NULL`
- FOREIGN KEY: `fk_emails_revision_of_emails` — `FOREIGN KEY (revision_of) REFERENCES emails(id) ON DELETE SET NULL`
- PRIMARY KEY: `pk_emails` — `PRIMARY KEY (id)`

**Additional indexes**

- `ix_emails_classification`
- `ix_emails_cluster_key`
- `ix_emails_created_at`
- `ix_emails_gmail_message_id` — unique
- `ix_emails_processing_status`
- `ix_emails_received_at`
- `ix_emails_thread_id`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | character varying(32) | no | — |
| 2 | `gmail_message_id` | character varying(64) | no | — |
| 3 | `thread_id` | character varying(64) | yes | — |
| 4 | `message_id_header` | character varying(512) | yes | — |
| 5 | `in_reply_to` | character varying(512) | yes | — |
| 6 | `source_group` | character varying(255) | yes | — |
| 7 | `source_group_email` | character varying(255) | yes | — |
| 8 | `sender` | text | yes | — |
| 9 | `sender_email` | character varying(320) | yes | — |
| 10 | `recipient` | text | yes | — |
| 11 | `cc` | text | yes | — |
| 12 | `subject` | text | no | — |
| 13 | `received_raw` | text | yes | — |
| 14 | `received_at` | timestamp with time zone | yes | — |
| 15 | `body_text` | text | no | — |
| 16 | `body_html` | text | yes | — |
| 17 | `body_clean` | text | yes | — |
| 18 | `snippet` | text | yes | — |
| 19 | `has_attachments` | boolean | no | — |
| 20 | `label_ids` | json | no | — |
| 21 | `cluster_key` | character varying(600) | yes | — |
| 22 | `is_canonical` | boolean | no | — |
| 23 | `dedup_of` | character varying(32) | yes | — |
| 24 | `revision_of` | character varying(32) | yes | — |
| 25 | `classification` | character varying(64) | yes | — |
| 26 | `classification_confidence` | double precision | yes | — |
| 27 | `classification_signals` | json | no | — |
| 28 | `classification_method` | character varying(32) | yes | — |
| 29 | `processing_status` | character varying(16) | no | — |
| 30 | `error_message` | text | yes | — |
| 31 | `retry_count` | integer | no | — |
| 32 | `created_at` | timestamp with time zone | no | — |
| 33 | `updated_at` | timestamp with time zone | no | — |

---

### `public.funnel_counts`

**Rows:** 12 &nbsp;|&nbsp; **Total size:** 80 kB

Per-email hiring-funnel counts (round name/order, count, method, confidence). FK to emails (cascade) and companies (set null).

**Keys / checks**

- FOREIGN KEY: `fk_funnel_counts_company_id_companies` — `FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE SET NULL`
- FOREIGN KEY: `fk_funnel_counts_email_id_emails` — `FOREIGN KEY (email_id) REFERENCES emails(id) ON DELETE CASCADE`
- PRIMARY KEY: `pk_funnel_counts` — `PRIMARY KEY (id)`

**Additional indexes**

- `ix_funnel_counts_company_id`
- `ix_funnel_counts_created_at`
- `ix_funnel_counts_email_id`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | character varying(32) | no | — |
| 2 | `email_id` | character varying(32) | no | — |
| 3 | `company_id` | character varying(32) | yes | — |
| 4 | `round_name` | text | no | — |
| 5 | `round_order` | integer | no | — |
| 6 | `count` | integer | no | — |
| 7 | `evidence` | text | yes | — |
| 8 | `confidence` | double precision | no | — |
| 9 | `method` | character varying(32) | no | — |
| 10 | `created_at` | timestamp with time zone | no | — |

---

### `public.gmailattachments`

**Rows:** 559 &nbsp;|&nbsp; **Total size:** 1368 kB

Raw attachment cache written by the Gmail sync path: unique gmailattachmentid, owning message UUID, on-disk filepath and extracted text.

**Keys / checks**

- PRIMARY KEY: `pk_gmailattachments` — `PRIMARY KEY (id)`

**Additional indexes**

- `ix_gmailattachments_gmailattachmentid` — unique
- `ix_gmailattachments_sysgmailmessageuuid`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | text | no | — |
| 2 | `sysgmailmessageuuid` | text | no | — |
| 3 | `gmailattachmentid` | text | no | — |
| 4 | `filename` | text | no | — |
| 5 | `mimetype` | text | no | `'application/octet-stream'::text` |
| 6 | `filesize` | bigint | no | `0` |
| 7 | `filepath` | text | yes | — |
| 8 | `extractedtext` | text | yes | — |
| 9 | `status` | text | no | `'Active'::text` |
| 10 | `createdat` | timestamp with time zone | no | `now()` |
| 11 | `updatedat` | timestamp with time zone | yes | — |

---

### `public.gmailmessages`

**Rows:** 583 &nbsp;|&nbsp; **Total size:** 18 MB

Raw Gmail message cache (headers, bodies, snippet, labels, source group). Written by fn_api_insert_gmailmessage_v001; unique gmailmessageid; drives the mailbox status counters.

**Keys / checks**

- PRIMARY KEY: `pk_gmailmessages` — `PRIMARY KEY (id)`

**Additional indexes**

- `ix_gmailmessages_gmailmessageid` — unique
- `ix_gmailmessages_processingstatus`
- `ix_gmailmessages_sourcegroup`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | text | no | — |
| 2 | `gmailmessageid` | text | no | — |
| 3 | `gmailthreadid` | text | no | `''::text` |
| 4 | `sourcegroup` | text | yes | — |
| 5 | `sourcegroupemail` | text | yes | — |
| 6 | `sender` | text | yes | — |
| 7 | `recipient` | text | yes | — |
| 8 | `cc` | text | yes | — |
| 9 | `bcc` | text | yes | — |
| 10 | `replyto` | text | yes | — |
| 11 | `subject` | text | yes | — |
| 12 | `receivedat` | text | yes | — |
| 13 | `bodytext` | text | yes | — |
| 14 | `bodyhtml` | text | yes | — |
| 15 | `snippet` | text | yes | — |
| 16 | `hasattachments` | boolean | no | `false` |
| 17 | `labelids` | text | yes | — |
| 18 | `rawpayload` | text | yes | — |
| 19 | `processingstatus` | text | no | `'RECEIVED'::text` |
| 20 | `createdat` | timestamp with time zone | no | `now()` |
| 21 | `updatedat` | timestamp with time zone | yes | — |

---

### `public.job_placed_students`

**Rows:** 550 &nbsp;|&nbsp; **Total size:** 488 kB

THE placement mapping that feeds the public UI: one row per (job_id, roll number) with company/role/package and attribution to the offer email. Written only by fn_api_sync_offer_students_v2; deleted by fn_api_delete_all_placed_students_v001.

**Keys / checks**

- FOREIGN KEY: `fk_job_placed_students_emails` — `FOREIGN KEY (offer_email_id) REFERENCES emails(id) ON DELETE CASCADE`
- FOREIGN KEY: `fk_job_placed_students_jobs` — `FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE`
- PRIMARY KEY: `pk_job_placed_students` — `PRIMARY KEY (id)`
- UNIQUE: `uq_job_placed_students` — `UNIQUE (job_id, student_roll_no)`

**Additional indexes**

- `ix_job_placed_students_company_name`
- `ix_job_placed_students_job_id`
- `ix_job_placed_students_offer_email_id`
- `ix_job_placed_students_placed_at`
- `ix_job_placed_students_roll_no`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | text | no | `(gen_random_uuid())::text` |
| 2 | `job_id` | text | no | — |
| 3 | `student_roll_no` | text | no | — |
| 4 | `student_name` | text | yes | — |
| 5 | `offer_email_id` | text | no | — |
| 6 | `company_name` | text | yes | — |
| 7 | `placed_at` | timestamp with time zone | no | `now()` |

---

### `public.job_placed_students_phase0_backup`

**Rows:** 906 &nbsp;|&nbsp; **Total size:** 320 kB

Frozen copy of job_placed_students taken before the Phase 0 cleanup (906 rows). Not read by the application.

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | text | yes | — |
| 2 | `job_id` | text | yes | — |
| 3 | `student_roll_no` | text | yes | — |
| 4 | `student_name` | text | yes | — |
| 5 | `offer_email_id` | text | yes | — |
| 6 | `company_name` | text | yes | — |
| 7 | `placed_at` | timestamp with time zone | yes | — |

---

### `public.job_placed_students_rockwell_20261020_bak`

**Rows:** 2 &nbsp;|&nbsp; **Total size:** 16 kB

Frozen pre-fix copy of job_placed_students (2 rows) kept for audit. Not read by the application.

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | text | yes | — |
| 2 | `job_id` | text | yes | — |
| 3 | `student_roll_no` | text | yes | — |
| 4 | `student_name` | text | yes | — |
| 5 | `offer_email_id` | text | yes | — |
| 6 | `company_name` | text | yes | — |
| 7 | `placed_at` | timestamp with time zone | yes | — |

---

### `public.jobdocuments`

**Rows:** 119 &nbsp;|&nbsp; **Total size:** 144 kB

Per-job document metadata synced from Superset (documentidentifier unique, name, path, content type, size). Files are streamed by the API from disk.

**Keys / checks**

- PRIMARY KEY: `PK_JobDocuments` — `PRIMARY KEY (id)`

**Additional indexes**

- `IX_JobDocuments_DocumentIdentifier` — unique
- `IX_JobDocuments_SysJobUuid`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | text | no | — |
| 2 | `sysjobuuid` | text | no | — |
| 3 | `documentidentifier` | text | no | — |
| 4 | `documentname` | text | no | — |
| 5 | `status` | text | no | — |
| 6 | `posteddatetime` | timestamp with time zone | no | — |
| 7 | `updateddatetime` | timestamp with time zone | yes | — |
| 8 | `documentpath` | text | no | `''::text` |
| 9 | `contenttype` | text | no | `'application/octet-stream'::text` |
| 10 | `filesize` | bigint | no | `0` |

---

### `public.jobeligibilities`

**Rows:** 138 &nbsp;|&nbsp; **Total size:** 152 kB

Per-job eligibility marks (level + criteria text + status) synced from Superset; input to the eligibility dashboard and chatbot.

**Keys / checks**

- PRIMARY KEY: `PK_JobEligibilities` — `PRIMARY KEY (id)`

**Additional indexes**

- `IX_JobEligibilities_SysJobUuid`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | text | no | — |
| 2 | `sysjobuuid` | text | no | — |
| 3 | `level` | text | no | — |
| 4 | `criteria` | text | no | — |
| 5 | `status` | text | no | — |
| 6 | `posteddatetime` | timestamp with time zone | no | — |
| 7 | `updateddatetime` | timestamp with time zone | yes | — |

---

### `public.jobeligibilitycourses`

**Rows:** 1192 &nbsp;|&nbsp; **Total size:** 353 MB

Eligible course names per job (large: 1,192 rows / 353 MB because of wide text payloads).

**Keys / checks**

- PRIMARY KEY: `PK_JobEligibilityCourses` — `PRIMARY KEY (id)`

**Additional indexes**

- `IX_JobEligibilityCourses_SysJobUuid`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | text | no | — |
| 2 | `sysjobuuid` | text | no | — |
| 3 | `coursename` | text | no | — |
| 4 | `status` | text | no | — |
| 5 | `posteddatetime` | timestamp with time zone | no | — |
| 6 | `updateddatetime` | timestamp with time zone | yes | — |

---

### `public.jobgenders`

**Rows:** 432 &nbsp;|&nbsp; **Total size:** 120 MB

Gender rule per job (large table, 432 rows / 120 MB).

**Keys / checks**

- PRIMARY KEY: `PK_JobGenders` — `PRIMARY KEY (id)`

**Additional indexes**

- `IX_JobGenders_SysJobUuid`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | text | no | — |
| 2 | `sysjobuuid` | text | no | — |
| 3 | `gender` | text | no | — |
| 4 | `status` | text | no | — |
| 5 | `posteddatetime` | timestamp with time zone | no | — |
| 6 | `updateddatetime` | timestamp with time zone | yes | — |

---

### `public.jobhiringflows`

**Rows:** 726 &nbsp;|&nbsp; **Total size:** 212 MB

Ordered hiring stages per job (sequence + stage name); 726 rows / 212 MB.

**Keys / checks**

- PRIMARY KEY: `PK_JobHiringFlows` — `PRIMARY KEY (id)`

**Additional indexes**

- `IX_JobHiringFlows_SysJobUuid`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | text | no | — |
| 2 | `sysjobuuid` | text | no | — |
| 3 | `sequence` | text | no | — |
| 4 | `stagename` | text | no | — |
| 5 | `status` | text | no | — |
| 6 | `posteddatetime` | timestamp with time zone | no | — |
| 7 | `updateddatetime` | timestamp with time zone | yes | — |

---

### `public.jobs`

**Rows:** 148 &nbsp;|&nbsp; **Total size:** 864 kB

Live job postings for 2026-27 synced from Superset: 17 columns, unique supersetjobidentifier, package/deadline/location/category and full description.

**Keys / checks**

- PRIMARY KEY: `PK_Jobs` — `PRIMARY KEY (id)`

**Additional indexes**

- `IX_Jobs_SuperSetJobIdentifier` — unique

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | text | no | — |
| 2 | `supersetjobidentifier` | text | no | — |
| 3 | `company` | text | no | — |
| 4 | `jobprofile` | text | no | — |
| 5 | `placementcategory` | text | no | — |
| 6 | `placementcategorycode` | text | no | — |
| 7 | `content` | text | no | — |
| 8 | `createdat` | timestamp with time zone | yes | — |
| 9 | `deadline` | timestamp with time zone | yes | — |
| 10 | `location` | text | no | — |
| 11 | `package` | real | no | — |
| 12 | `packageinfo` | text | no | — |
| 13 | `jobdescription` | text | no | — |
| 14 | `placementtype` | text | no | — |
| 15 | `status` | text | no | — |
| 16 | `posteddatetime` | timestamp with time zone | no | — |
| 17 | `updateddatetime` | timestamp with time zone | yes | — |

---

### `public.jobskills`

**Rows:** 0 &nbsp;|&nbsp; **Total size:** 24 kB

Skill rows per job. Currently EMPTY (0 rows) — the sync writes them only when Superset supplies skills.

**Keys / checks**

- PRIMARY KEY: `PK_JobSkills` — `PRIMARY KEY (id)`

**Additional indexes**

- `IX_JobSkills_SysJobUuid`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | text | no | — |
| 2 | `sysjobuuid` | text | no | — |
| 3 | `skillname` | text | no | — |
| 4 | `status` | text | no | — |
| 5 | `posteddatetime` | timestamp with time zone | no | — |
| 6 | `updateddatetime` | timestamp with time zone | yes | — |

---

### `public.notices`

**Rows:** 138 &nbsp;|&nbsp; **Total size:** 352 kB

Placement-cell notices synced from Superset (unique supersetidentifier, title, content, author, posted date).

**Keys / checks**

- PRIMARY KEY: `PK_Notices` — `PRIMARY KEY (id)`

**Additional indexes**

- `IX_Notices_SuperSetIdentifier` — unique

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | text | no | — |
| 2 | `supersetidentifier` | text | no | — |
| 3 | `title` | text | no | — |
| 4 | `content` | text | no | — |
| 5 | `author` | text | no | — |
| 6 | `createdat` | timestamp with time zone | yes | — |
| 7 | `updatedat` | timestamp with time zone | yes | — |
| 8 | `status` | text | no | — |
| 9 | `posteddatetime` | timestamp with time zone | no | — |
| 10 | `updateddatetime` | timestamp with time zone | yes | — |

---

### `public.offer_students`

**Rows:** 647 &nbsp;|&nbsp; **Total size:** 360 kB

Student-level offer membership extracted from email (roll, student, company, role, CTC, branch/campus). This is the INPUT of fn_api_sync_offer_students_v2, which projects it into job_placed_students.

**Keys / checks**

- FOREIGN KEY: `fk_offer_students_offer_id_offers` — `FOREIGN KEY (offer_id) REFERENCES offers(id) ON DELETE CASCADE`
- PRIMARY KEY: `pk_offer_students` — `PRIMARY KEY (id)`

**Additional indexes**

- `ix_offer_students_offer_id`
- `ix_offer_students_roll_no`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | character varying(32) | no | — |
| 2 | `offer_id` | character varying(32) | no | — |
| 3 | `roll_no` | character varying(64) | yes | — |
| 4 | `name` | text | yes | — |
| 5 | `branch` | text | yes | — |
| 6 | `program` | text | yes | — |
| 7 | `college` | text | yes | — |
| 8 | `email` | character varying(320) | yes | — |
| 9 | `role` | text | yes | — |
| 10 | `status_raw` | text | yes | — |
| 11 | `created_at` | timestamp with time zone | no | — |

---

### `public.offer_students_rockwell_20261020_bak`

**Rows:** 2 &nbsp;|&nbsp; **Total size:** 16 kB

No documented purpose.

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | character varying(32) | yes | — |
| 2 | `offer_id` | character varying(32) | yes | — |
| 3 | `roll_no` | character varying(64) | yes | — |
| 4 | `name` | text | yes | — |
| 5 | `branch` | text | yes | — |
| 6 | `program` | text | yes | — |
| 7 | `college` | text | yes | — |
| 8 | `email` | character varying(320) | yes | — |
| 9 | `role` | text | yes | — |
| 10 | `status_raw` | text | yes | — |
| 11 | `created_at` | timestamp with time zone | yes | — |

---

### `public.offers`

**Rows:** 128 &nbsp;|&nbsp; **Total size:** 168 kB

One row per offer batch found in an email (company, role, CTC total/raw/basis, stipend, employment type, offer date, confidence, method). Linked to emails (cascade) and companies (set null).

**Keys / checks**

- FOREIGN KEY: `fk_offers_company_id_companies` — `FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE SET NULL`
- FOREIGN KEY: `fk_offers_email_id_emails` — `FOREIGN KEY (email_id) REFERENCES emails(id) ON DELETE CASCADE`
- PRIMARY KEY: `pk_offers` — `PRIMARY KEY (id)`

**Additional indexes**

- `ix_offers_company_id`
- `ix_offers_created_at`
- `ix_offers_email_id`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | character varying(32) | no | — |
| 2 | `email_id` | character varying(32) | no | — |
| 3 | `company_id` | character varying(32) | yes | — |
| 4 | `role` | text | yes | — |
| 5 | `employment_type` | character varying(64) | yes | — |
| 6 | `duration` | text | yes | — |
| 7 | `stipend` | numeric | yes | — |
| 8 | `ctc_total` | numeric | yes | — |
| 9 | `ctc_raw` | text | yes | — |
| 10 | `ctc_basis` | character varying(16) | yes | — |
| 11 | `location` | text | yes | — |
| 12 | `deadline` | date | yes | — |
| 13 | `evidence` | text | yes | — |
| 14 | `confidence` | double precision | no | — |
| 15 | `method` | character varying(32) | no | — |
| 16 | `created_at` | timestamp with time zone | no | — |

---

### `public.offers_rockwell_20261020_bak`

**Rows:** 1 &nbsp;|&nbsp; **Total size:** 16 kB

No documented purpose.

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | character varying(32) | yes | — |
| 2 | `email_id` | character varying(32) | yes | — |
| 3 | `company_id` | character varying(32) | yes | — |
| 4 | `role` | text | yes | — |
| 5 | `employment_type` | character varying(64) | yes | — |
| 6 | `duration` | text | yes | — |
| 7 | `stipend` | numeric | yes | — |
| 8 | `ctc_total` | numeric | yes | — |
| 9 | `ctc_raw` | text | yes | — |
| 10 | `ctc_basis` | character varying(16) | yes | — |
| 11 | `location` | text | yes | — |
| 12 | `deadline` | date | yes | — |
| 13 | `evidence` | text | yes | — |
| 14 | `confidence` | double precision | yes | — |
| 15 | `method` | character varying(32) | yes | — |
| 16 | `created_at` | timestamp with time zone | yes | — |

---

### `public.opportunities`

**Rows:** 237 &nbsp;|&nbsp; **Total size:** 448 kB

Opportunity/event rows extracted from emails (job postings, deadlines, eligibility, stages, links, team rules). Linked to emails and companies.

**Keys / checks**

- FOREIGN KEY: `fk_opportunities_company_id_companies` — `FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE SET NULL`
- FOREIGN KEY: `fk_opportunities_email_id_emails` — `FOREIGN KEY (email_id) REFERENCES emails(id) ON DELETE CASCADE`
- FOREIGN KEY: `fk_opportunities_is_revision_of_emails` — `FOREIGN KEY (is_revision_of) REFERENCES emails(id) ON DELETE SET NULL`
- PRIMARY KEY: `pk_opportunities` — `PRIMARY KEY (id)`

**Additional indexes**

- `ix_opportunities_company_id`
- `ix_opportunities_created_at`
- `ix_opportunities_deadline`
- `ix_opportunities_email_id`
- `ix_opportunities_event_type`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | character varying(32) | no | — |
| 2 | `email_id` | character varying(32) | no | — |
| 3 | `company_id` | character varying(32) | yes | — |
| 4 | `organization_name` | text | yes | — |
| 5 | `event_name` | text | yes | — |
| 6 | `event_type` | character varying(64) | yes | — |
| 7 | `stages` | json | no | — |
| 8 | `eligibility` | json | no | — |
| 9 | `team_rules` | json | no | — |
| 10 | `links` | json | no | — |
| 11 | `registration_link` | text | yes | — |
| 12 | `deadline` | date | yes | — |
| 13 | `career_note` | text | yes | — |
| 14 | `is_revision_of` | character varying(32) | yes | — |
| 15 | `evidence` | text | yes | — |
| 16 | `confidence` | double precision | no | — |
| 17 | `method` | character varying(32) | no | — |
| 18 | `created_at` | timestamp with time zone | no | — |

---

### `public.shortlist_events`

**Rows:** 249 &nbsp;|&nbsp; **Total size:** 208 kB

Shortlist/rejection event per email+company with stage, interview dates, selection process and confidence.

**Keys / checks**

- FOREIGN KEY: `fk_shortlist_events_company_id_companies` — `FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE SET NULL`
- FOREIGN KEY: `fk_shortlist_events_email_id_emails` — `FOREIGN KEY (email_id) REFERENCES emails(id) ON DELETE CASCADE`
- PRIMARY KEY: `pk_shortlist_events` — `PRIMARY KEY (id)`

**Additional indexes**

- `ix_shortlist_events_company_id`
- `ix_shortlist_events_created_at`
- `ix_shortlist_events_email_id`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | character varying(32) | no | — |
| 2 | `email_id` | character varying(32) | no | — |
| 3 | `company_id` | character varying(32) | yes | — |
| 4 | `stage` | character varying(64) | no | — |
| 5 | `stage_raw` | text | yes | — |
| 6 | `venue` | text | yes | — |
| 7 | `reporting_at` | timestamp with time zone | yes | — |
| 8 | `selection_process` | json | no | — |
| 9 | `interview_dates` | json | no | — |
| 10 | `deadline` | date | yes | — |
| 11 | `evidence` | text | yes | — |
| 12 | `confidence` | double precision | no | — |
| 13 | `method` | character varying(32) | no | — |
| 14 | `created_at` | timestamp with time zone | no | — |

---

### `public.shortlist_students`

**Rows:** 25996 &nbsp;|&nbsp; **Total size:** 6808 kB

One row per shortlisted student (roll, name, branch, status) belonging to a shortlist_events row (cascade delete).

**Keys / checks**

- FOREIGN KEY: `fk_shortlist_students_shortlist_event_id_shortlist_events` — `FOREIGN KEY (shortlist_event_id) REFERENCES shortlist_events(id) ON DELETE CASCADE`
- PRIMARY KEY: `pk_shortlist_students` — `PRIMARY KEY (id)`

**Additional indexes**

- `ix_shortlist_students_roll_no`
- `ix_shortlist_students_shortlist_event_id`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | character varying(32) | no | — |
| 2 | `shortlist_event_id` | character varying(32) | no | — |
| 3 | `roll_no` | character varying(64) | yes | — |
| 4 | `name` | text | yes | — |
| 5 | `branch` | text | yes | — |
| 6 | `program` | text | yes | — |
| 7 | `college` | text | yes | — |
| 8 | `status_raw` | text | yes | — |
| 9 | `created_at` | timestamp with time zone | no | — |

---

### `public.student_branch_campus`

**Rows:** 2156 &nbsp;|&nbsp; **Total size:** 408 kB

Roll-number lookup table giving branch, campus and batch year; rebuilt by fn_refresh_student_branch_campus_v1 and used to attribute placed students.

**Keys / checks**

- PRIMARY KEY: `pk_student_branch_campus` — `PRIMARY KEY (roll_no)`

**Additional indexes**

- `ix_student_branch_campus_batch`
- `ix_student_branch_campus_branch`
- `ix_student_branch_campus_campus`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `roll_no` | text | no | — |
| 2 | `student_name` | text | yes | — |
| 3 | `branch` | text | no | — |
| 4 | `branch_extracted` | text | yes | — |
| 5 | `campus` | text | no | — |
| 6 | `campus_extracted` | text | yes | — |
| 7 | `batch_year` | integer | yes | — |
| 8 | `updated_at` | timestamp with time zone | no | `now()` |

---

### `public.student_placement_events`

**Rows:** 26910 &nbsp;|&nbsp; **Total size:** 18 MB

Normalised per-student status events (placed / shortlisted / rejected ...) derived from emails; unique (email_id, roll_no, event_type). Largest live event table.

**Keys / checks**

- FOREIGN KEY: `fk_student_placement_events_company_id_companies` — `FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE SET NULL`
- FOREIGN KEY: `fk_student_placement_events_email_id_emails` — `FOREIGN KEY (email_id) REFERENCES emails(id) ON DELETE CASCADE`
- PRIMARY KEY: `pk_student_placement_events` — `PRIMARY KEY (id)`
- UNIQUE: `uq_student_placement_events_email` — `UNIQUE (email_id, roll_no, event_type)`

**Additional indexes**

- `ix_student_placement_events_company_id`
- `ix_student_placement_events_created_at`
- `ix_student_placement_events_email_id`
- `ix_student_placement_events_event_type`
- `ix_student_placement_events_normalized_status`
- `ix_student_placement_events_roll_no`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | character varying(32) | no | — |
| 2 | `roll_no` | character varying(64) | yes | — |
| 3 | `name` | text | yes | — |
| 4 | `company_id` | character varying(32) | yes | — |
| 5 | `email_id` | character varying(32) | no | — |
| 6 | `event_type` | character varying(32) | no | — |
| 7 | `stage` | text | yes | — |
| 8 | `normalized_status` | character varying(32) | no | — |
| 9 | `event_date` | date | yes | — |
| 10 | `source_text` | text | yes | — |
| 11 | `confidence` | double precision | no | — |
| 12 | `method` | character varying(32) | no | — |
| 13 | `created_at` | timestamp with time zone | no | — |

---

### `public.student_placement_events_rockwell_20261020_bak`

**Rows:** 2 &nbsp;|&nbsp; **Total size:** 16 kB

No documented purpose.

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | character varying(32) | yes | — |
| 2 | `roll_no` | character varying(64) | yes | — |
| 3 | `name` | text | yes | — |
| 4 | `company_id` | character varying(32) | yes | — |
| 5 | `email_id` | character varying(32) | yes | — |
| 6 | `event_type` | character varying(32) | yes | — |
| 7 | `stage` | text | yes | — |
| 8 | `normalized_status` | character varying(32) | yes | — |
| 9 | `event_date` | date | yes | — |
| 10 | `source_text` | text | yes | — |
| 11 | `confidence` | double precision | yes | — |
| 12 | `method` | character varying(32) | yes | — |
| 13 | `created_at` | timestamp with time zone | yes | — |

---

### `public.studentplacements`

**Rows:** 0 &nbsp;|&nbsp; **Total size:** 48 kB

LEGACY camelCase table from the original Gmail parser (gmailmessageid, studentname, companyname, status). Currently EMPTY (0 rows); superseded by job_placed_students.

**Keys / checks**

- PRIMARY KEY: `studentplacements_pkey` — `PRIMARY KEY (id)`

**Additional indexes**

- `idx_studentplacements_company`
- `idx_studentplacements_jobuuid`
- `idx_studentplacements_messageid`
- `idx_studentplacements_student`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | text | no | `(gen_random_uuid())::text` |
| 2 | `gmailmessageid` | text | yes | — |
| 3 | `gmailmessageuuid` | text | yes | — |
| 4 | `sourcegroup` | text | yes | — |
| 5 | `sourcegroupemail` | text | yes | — |
| 6 | `studentname` | text | yes | — |
| 7 | `studentemail` | text | yes | — |
| 8 | `companyname` | text | yes | — |
| 9 | `jobprofile` | text | yes | — |
| 10 | `package` | text | yes | — |
| 11 | `location` | text | yes | — |
| 12 | `batch` | text | yes | — |
| 13 | `placementtype` | text | yes | — |
| 14 | `status` | text | yes | `'EXTRACTED'::text` |
| 15 | `notes` | text | yes | — |
| 16 | `createdat` | timestamp with time zone | yes | `now()` |
| 17 | `updatedat` | timestamp with time zone | yes | — |
| 18 | `jobuuid` | text | yes | — |

---

## `hist` schema — archived season 2025-26

The archive is physically isolated: every table carries `season_id` in its primary key, no foreign keys reference `public`, and the live functions cannot resolve unqualified `hist` names. Only the `fn_hist_*` / `fn_api_hist_*` functions read it, and the historical import writes it.

### `hist.companies`

**Rows:** 165 &nbsp;|&nbsp; **Total size:** 208 kB

Per-season company aggregate for the 2025-26 archive: students_count, avg_package, fallback_package, on-campus confidence and campus JSON.

**Keys / checks**

- PRIMARY KEY: `companies_pkey` — `PRIMARY KEY (season_id, company_key)`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `season_id` | text | no | — |
| 2 | `company_key` | text | no | — |
| 3 | `name` | text | no | — |
| 4 | `students_count` | integer | yes | — |
| 5 | `avg_package` | numeric | yes | — |
| 6 | `fallback_package` | numeric | yes | — |
| 7 | `on_campus_confidence` | double precision | yes | — |
| 8 | `campus_route` | text | yes | — |
| 9 | `campus_intern` | boolean | yes | — |
| 10 | `campus_json` | text | yes | — |

---

### `hist.import_log`

**Rows:** 2 &nbsp;|&nbsp; **Total size:** 32 kB

Audit log of the historical CSV import: source path, timing, status, per-source counts, inserted/duplicate/validation JSON and error text.

**Keys / checks**

- PRIMARY KEY: `import_log_pkey` — `PRIMARY KEY (id)`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `id` | bigint | no | `nextval('hist.import_log_id_seq'::regclass)` |
| 2 | `season_id` | text | no | — |
| 3 | `source_path` | text | yes | — |
| 4 | `started_at` | timestamp with time zone | no | — |
| 5 | `finished_at` | timestamp with time zone | yes | — |
| 6 | `status` | text | no | — |
| 7 | `source_counts` | json | yes | — |
| 8 | `inserted` | json | yes | — |
| 9 | `duplicates` | json | yes | — |
| 10 | `validation` | json | yes | — |
| 11 | `error` | text | yes | — |

---

### `hist.job_eligibility`

**Rows:** 83 &nbsp;|&nbsp; **Total size:** 32 kB

Archived eligibility marks (level, numeric criteria) per archived job.

**Keys / checks**

- PRIMARY KEY: `job_eligibility_pkey` — `PRIMARY KEY (season_id, job_id, level, criteria)`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `season_id` | text | no | — |
| 2 | `job_id` | text | no | — |
| 3 | `level` | text | no | — |
| 4 | `criteria` | numeric | no | — |

---

### `hist.job_eligibility_courses`

**Rows:** 475 &nbsp;|&nbsp; **Total size:** 160 kB

Archived eligible course names per archived job.

**Keys / checks**

- PRIMARY KEY: `job_eligibility_courses_pkey` — `PRIMARY KEY (season_id, job_id, course_name)`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `season_id` | text | no | — |
| 2 | `job_id` | text | no | — |
| 3 | `course_name` | text | no | — |

---

### `hist.jobs`

**Rows:** 93 &nbsp;|&nbsp; **Total size:** 72 kB

Archived job postings for 2025-26 (company, profile, category, deadline, location, package).

**Keys / checks**

- PRIMARY KEY: `jobs_pkey` — `PRIMARY KEY (season_id, job_id)`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `season_id` | text | no | — |
| 2 | `job_id` | text | no | — |
| 3 | `company` | text | no | — |
| 4 | `job_profile` | text | no | — |
| 5 | `placement_category` | text | yes | — |
| 6 | `placement_category_code` | text | yes | — |
| 7 | `created_at` | timestamp with time zone | yes | — |
| 8 | `deadline` | timestamp with time zone | yes | — |
| 9 | `location` | text | yes | — |
| 10 | `package_rupees` | numeric | yes | — |
| 11 | `annum_months` | text | yes | — |

---

### `hist.offers`

**Rows:** 169 &nbsp;|&nbsp; **Total size:** 88 kB

Archived offer rows for 2025-26 (company, role, CTC total/raw/basis, stipend, employment type).

**Keys / checks**

- PRIMARY KEY: `offers_pkey` — `PRIMARY KEY (season_id, offer_id)`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `season_id` | text | no | — |
| 2 | `offer_id` | text | no | — |
| 3 | `company` | text | no | — |
| 4 | `roles` | text | yes | — |
| 5 | `packages_lpa` | text | yes | — |
| 6 | `job_location` | text | yes | — |
| 7 | `number_of_offers` | integer | yes | — |
| 8 | `students_selected_count` | integer | yes | — |
| 9 | `likely_on_campus` | boolean | yes | — |
| 10 | `on_campus_confidence` | double precision | yes | — |
| 11 | `on_campus_ppo` | boolean | yes | — |
| 12 | `matched_job_id` | text | yes | — |
| 13 | `joining_date` | text | yes | — |

---

### `hist.placed_students`

**Rows:** 1340 &nbsp;|&nbsp; **Total size:** 280 kB

Archived placement roster for 2025-26: one row per placed student with roll, company, package and job id.

**Keys / checks**

- PRIMARY KEY: `placed_students_pkey` — `PRIMARY KEY (season_id, row_id)`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `season_id` | text | no | — |
| 2 | `row_id` | bigint | no | `nextval('hist.placed_students_row_id_seq'::regclass)` |
| 3 | `company` | text | no | — |
| 4 | `student_name` | text | yes | — |
| 5 | `enrollment_number` | text | yes | — |
| 6 | `role` | text | yes | — |
| 7 | `package_lpa` | numeric | yes | — |
| 8 | `package_rupees` | numeric | yes | — |
| 9 | `likely_on_campus` | boolean | yes | — |
| 10 | `on_campus_confidence` | double precision | yes | — |

---

### `hist.seasons`

**Rows:** 1 &nbsp;|&nbsp; **Total size:** 32 kB

Season registry for the archive (one row: 202526 with label and batch year).

**Keys / checks**

- PRIMARY KEY: `seasons_pkey` — `PRIMARY KEY (season_id)`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `season_id` | text | no | — |
| 2 | `label` | text | no | — |
| 3 | `batch_year` | integer | no | — |
| 4 | `source` | text | yes | — |
| 5 | `note` | text | yes | — |
| 6 | `created_at` | timestamp with time zone | no | `now()` |

---

### `hist.stats_branches`

**Rows:** 5 &nbsp;|&nbsp; **Total size:** 32 kB

Precomputed per-branch headline statistics used by the historical overview.

**Keys / checks**

- PRIMARY KEY: `stats_branches_pkey` — `PRIMARY KEY (season_id, branch)`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `season_id` | text | no | — |
| 2 | `branch` | text | no | — |
| 3 | `offers` | integer | yes | — |
| 4 | `placed` | integer | yes | — |
| 5 | `avg_package` | numeric | yes | — |
| 6 | `highest` | numeric | yes | — |
| 7 | `median` | numeric | yes | — |
| 8 | `strength` | integer | yes | — |
| 9 | `pct` | numeric | yes | — |

---

### `hist.stats_summary`

**Rows:** 1 &nbsp;|&nbsp; **Total size:** 32 kB

Precomputed season headline statistics (one row per season).

**Keys / checks**

- PRIMARY KEY: `stats_summary_pkey` — `PRIMARY KEY (season_id)`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `season_id` | text | no | — |
| 2 | `placed` | integer | yes | — |
| 3 | `batch_total` | integer | yes | — |
| 4 | `pct` | numeric | yes | — |
| 5 | `avg_package` | numeric | yes | — |
| 6 | `median_package` | numeric | yes | — |
| 7 | `highest_package` | numeric | yes | — |
| 8 | `total_offers` | integer | yes | — |
| 9 | `unique_students` | integer | yes | — |
| 10 | `companies_total` | integer | yes | — |
| 11 | `companies_with_data` | integer | yes | — |
| 12 | `campus_likely_offers` | integer | yes | — |
| 13 | `campus_pct` | numeric | yes | — |
| 14 | `raw_json` | text | yes | — |

---

### `hist.stats_timeline`

**Rows:** 151 &nbsp;|&nbsp; **Total size:** 64 kB

Precomputed timeline series (monthly placement counts) for the historical overview.

**Keys / checks**

- PRIMARY KEY: `stats_timeline_pkey` — `PRIMARY KEY (season_id, seq)`

| # | Column | Type | Nullable | Default |
|---|--------|------|----------|---------|
| 1 | `season_id` | text | no | — |
| 2 | `seq` | integer | no | — |
| 3 | `date_label` | text | yes | — |
| 4 | `tstamp` | timestamp with time zone | yes | — |
| 5 | `unique_students` | integer | yes | — |
| 6 | `total_offers` | integer | yes | — |
| 7 | `avg_package` | numeric | yes | — |
| 8 | `median_package` | numeric | yes | — |

---

## `app_test` schema

Scratch schema used by the pytest suite (it mirrors a subset of `public`). It is **not** read or written by production code. Column counts match their `public` counterparts exactly (verified 2026-11-12); the pytest fixtures recreate the tables per run.

| Table | Columns | Note |
|-------|---------|------|
| `app_test.companies` | 5 | mirrors `public.companies` |
| `app_test.email_attachments` | 9 | mirrors `public.email_attachments` |
| `app_test.emails` | 33 | mirrors `public.emails` |
| `app_test.funnel_counts` | 10 | mirrors `public.funnel_counts` |
| `app_test.offer_students` | 11 | mirrors `public.offer_students` |
| `app_test.offers` | 16 | mirrors `public.offers` |
| `app_test.opportunities` | 18 | mirrors `public.opportunities` |
| `app_test.shortlist_events` | 14 | mirrors `public.shortlist_events` |
| `app_test.shortlist_students` | 9 | mirrors `public.shortlist_students` |
| `app_test.student_placement_events` | 13 | mirrors `public.student_placement_events` |

### Backup / snapshot tables in `public`

| Table | Rows | Purpose |
|-------|------|---------|
| `job_placed_students_phase0_backup` | 906 | pre-Phase-0 copy, never read by code |
| `job_placed_students_rockwell_20261020_bak` | 2 | pre-fix copy for one company, never read |
| `offer_students_rockwell_20261020_bak` | 2 | pre-fix copy, never read |
| `offers_rockwell_20261020_bak` | 1 | pre-fix copy, never read |
| `student_placement_events_rockwell_20261020_bak` | 2 | pre-fix copy, never read |


