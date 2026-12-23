# PostgreSQL Function Catalog

**All 72 application functions** in `public` (71 distinct names — `fn_api_script_run_begin_v1` has a 3-argument and a 4-argument overload). Excludes the 31 `pg_trgm` extension functions.

Verified 2026-11-12 from `pg_proc` + full `pg_get_functiondef` bodies.

## Conventions

* **Returns** — every function returns `text` unless stated. For the JSON-returning ones the text is a JSON document; the API parses it and wraps it in `{status, Message, Data}`.
* **Reads / Writes** — tables actually named in the body. `W:` marks a write.
* **Security** — all are `SECURITY INVOKER` (no `SECURITY DEFINER`, no `SET search_path`). All are `VOLATILE` except the pure roll/normalisation helpers (`IMMUTABLE`).
* **Callers** — verified by searching the backend and pipeline source for the function name. "No caller" means no reference was found in the deployed code; it may still be reachable manually.
* JSON key names are reproduced as the function builds them (camelCase).

---

# A. Live read APIs

### `fn_api_admin_overview_v1()` → text
**Reads:** `jobs`, `notices`, `gmailmessages`, `gmailattachments`, `emails`, `offers`, `offer_students`, `job_placed_students`, `shortlist_events`, `shortlist_students`, `opportunities`, `companies`, `admin_script_runs`.
**Returns:** `{ counts: { jobs, jobsActive, notices, gmailMessages, gmailAttachments, emails, emailsCanonical, offers, offerStudents, mappings, shortlistEvents, shortlistStudents, opportunities }, mailbox: { total, processed, reviewRequired }, ... }`.
**Logic:** one snapshot of every headline counter. `jobsActive` counts `status = 'Active'`; `emailsCanonical` counts `is_canonical = true`; `mailbox.processed` / `reviewRequired` are `COUNT(*) FILTER` over `gmailmessages.processingstatus`. Used as the admin dashboard and as the before/after probe for sync and delete operations.
**Callers:** `GET /api/admin/overview`; `AdminScriptRunner` (before/after counters); `AdminDeleteScripts`.

### `fn_api_count_jobs_v001()` → text
**Reads:** `jobs`.
**Returns:** JSON object containing the job count (the admin sync precondition).
**Logic:** trivial `COUNT(*)`; no parameters, no filters.
**Callers:** `AdminSyncCoordinator` (decides whether the first Superset sync is needed).

### `fn_api_select_dashboard_v1()` → text
**Reads:** `jobs`, `notices`, `gmailmessages`, `emailextractions`, `studentplacements`-era counters (see body).
**Returns:** `{ totalJobs, totalNotices, totalGmailMessages, gmailProcessed, gmailReviewRequired, totalExtractions, placementOffers, jobPostings }`.
**Logic:** card counters only; no pagination, no joins. `placementOffers` and `jobPostings` are the two placement buckets exposed on the dashboard.
**Callers:** `GET /api/dashboard` (admin JWT).

### `fn_api_select_jobs_v1(_page integer, _pagesize integer, _company text, _search text)` → text
**Reads:** `jobs`.
**Returns:** `{ Items: [...], TotalCount, Page, PageSize, TotalPages }`; each item carries the job columns including `id`, `supersetjobidentifier`, `company`, `jobprofile`, `placementcategory`, `placementcategorycode`, `content`, `createdat`, `deadline`, `location`, `package`, `packageinfo`, `jobdescription`, `placementtype`, `status`, `posteddatetime`.
**Logic:** page/pageSize normalisation, optional company filter and free-text search, total count computed with the same predicate, ordered for a stable feed.
**Callers:** `GET /api/jobs`; `ChatbotDataAccess` (job snapshot).

### `fn_api_select_jobdetail_v1(_jobid text)` → text
**Reads:** `jobs`, `jobeligibilitycourses`, `jobgenders`, `jobhiringflows` (eligibility is folded into the detail).
**Returns:** a single JSON object (or a not-found envelope) with the job plus `courses`, `genders`, `hiringflow`/`stages`, eligibility marks and document metadata.
**Logic:** resolves the job by `id`, then aggregates the child catalogue with `json_agg`/`DISTINCT`; returns an empty/negative result rather than throwing for an unknown id.
**Callers:** `GET /api/jobs/{id}`, `GET /api/jobs/{jobId}/documents/{documentId}` (existence check); chatbot job-facts intent.

### `fn_api_select_company_placements_v1(_page integer, _pagesize integer, _search text)` → text
**Reads:** `companies`, `jobs`, `job_placed_students`, `offer_students`, `offers`.
**Returns:** paginated `Items` with `id`, `company`, `jobcount`, `activejobs`, `placedstudents`, `firstplacedat`, `lastplacedat`, `jobs[]`, `roles[]`, `branches[]`, `campuses[]`, plus `TotalCount`, `Page`, `PageSize`, `TotalPages`.
**Logic:** builds a per-company rollup. Company identity is normalised (`fn_norm_company_v1`), so display-name variants collapse. The placed count comes from `job_placed_students`; roles/branches/campuses are `DISTINCT` aggregates; the first/last placement dates come from the mapping timestamps. Empty companies are still listed when they have jobs.
**Callers:** `GET /api/placements/company-wise` (live season); chatbot company rollups.

### `fn_api_select_student_search_v1(_page integer, _pagesize integer, _search text)` → text
**Reads:** `job_placed_students`, `jobs`, `offer_students`, `offers`, `emails`.
**Returns:** `Items[]` with `rollno`, `studentname`, `email`, `branch`, `program`, `college`, `offercount`, `bestpackage`, `offers[]` (each offer: `company`, `role`, `ctctotal`, `ctcraw`, `ctcbasis`, `stipend`, `employmenttype`, `placedat`, `jobid`, `jobprofile`, `offerat`, `offeremailid`, `advertised`, `packageinfo`, `source`).
**Logic:** a `UNION ALL` of the *placed* view (mapping joined to job/offer) and the *offer-only* view (student with an offer but no mapping). One row per student+offer; `offercount` and `bestpackage` are window aggregates over the student. Search matches name / roll / email / company. `packageinfo` is suppressed when the offer carries a CTC, to avoid double-reporting. `source` distinguishes `placed` from `offer`.
**Callers:** `GET /api/placements/students`; chatbot student-directory intent.

### `fn_api_select_branch_stats_v1()` → text
**Reads:** `job_placed_students`, `offer_students`, `offers`, `emails`, `student_branch_campus`.
**Returns:** `{ batch, graduatingbatch, generatedat, currency, branches[], totals{...}, distribution[], finedistribution[], timeline[], finedistribution totals }`.
**Logic:** the analytics engine. It builds `student_rows` (one row per student, with branch resolved from `student_branch_campus` and falling back to `fn_branch_from_roll_v1`), attaches a **single** CTC per student (best offer), and then computes per-branch and total `studentswithpackage`, `averagepackage`, `medianpackage` (`percentile_cont(0.5)`), `highestpackage`, placement percentage against a cohort denominator, four/finer package bands (spine-cross-joined so empty bands return 0), and a cumulative daily/monthly timeline. Comments in the body state the key invariant: averages/medians run over one value per head, never over offer rows.
**Callers:** `GET /api/placements/branch-stats`; chatbot stats intent; `Analytics` page.

### `fn_api_select_placed_students_v1(_jobid text)` → text
**Reads:** `jobs`, `job_placed_students`, `offer_students`, `offers`, `companies`.
**Returns:** `{ status, message, job{...}, placedCount, students[] }`; each student: roll, name, company, package, placed date, job profile, offer email id, role, CTC fields, branch/program.
**Logic:** resolves the job then returns its roster from the mapping table; falls back to the offer row for fields the mapping does not carry; an unknown job returns `status` + empty list rather than an error.
**Callers:** `GET /api/placements/jobs/{jobId}/placed-students`; `GET /api/admin/jobs/{jobId}/placed-students`; chatbot per-job selection counts.

### `fn_api_select_notices_v1(_page integer, _pagesize integer, _search text)` → text
**Reads:** `notices`.
**Returns:** `{ Items[], TotalCount, Page, PageSize, TotalPages }`.
**Logic:** paginated notice feed, optional free-text search over title/content, newest first.
**Callers:** `GET /api/notices`; chatbot notices intent.

### `fn_api_select_email_notices_v1(_page integer, _pagesize integer, _search text, _type text)` → text
**Reads:** `emails`, `funnel_counts`, `shortlist_students`.
**Returns:** `{ Items[], TotalCount, Page, PageSize, TotalPages, Facets[] }`.
**Logic:** the email-notice browser. Restricts to **canonical** emails (the deduplicated representative), applies the optional classification `type` filter, searches subject/sender/company, and computes a `Facets` array of classification → count (search applied, type filter deliberately not applied, so the facet list does not collapse to one entry).
**Callers:** `GET /api/notices/email`; chatbot notices intent.

### `fn_api_select_email_notice_detail_v1(_emailid text)` → text
**Reads:** `emails`, `email_attachments`, `funnel_counts`, `shortlist_students`.
**Returns:** `{ found, id, gmailmessageid, subject, snippet, sender, senderemail, recipient, cc, receivedat, classification, ... , students[], rounds[], attachments[] }`.
**Logic:** one canonical email with its attachment metadata, funnel rounds and shortlisted students. Returns `found=false` for an unknown id.
**Callers:** `GET /api/notices/email/{id}`; chatbot notice detail.

### `fn_api_select_gmailmessages_v1(_page integer, _pagesize integer, _sourcegroup text, _processingstatus text, _search text)` → text
**Reads:** `gmailmessages`.
**Returns:** `{ Items[], TotalCount, Page, PageSize, TotalPages }` (subject/sender/date/source group/status).
**Logic:** the raw-mailbox browser with three independent filters. Used by the admin mailbox screen and by the watcher status probe.
**Callers:** no controller route in the deployed build (the admin UI reads notices instead); used by operational tooling.

### `fn_api_select_gmailmessage_v1(_messageid text)` → text
**Reads:** `gmailmessages`, `gmailattachments`, `emailextractions`.
**Returns:** `{ status, data{...}, attachments[], extraction{...} }`.
**Logic:** one message with its attachments and legacy extraction; `status` reports found/not-found.
**Callers:** `GmailSyncService` (idempotency check before insert); operational scripts.

### `fn_api_select_emailextraction_v1(_messageid text)` → text
**Reads:** `emailextractions`.
**Returns:** the stored extraction JSON for one message (or an empty result).
**Logic:** simple lookup by `sysgmailmessageuuid`.
**Callers:** no controller route in the deployed build.

### `fn_api_select_reviewqueue_v1(_page integer, _pagesize integer)` → text
**Reads:** `emailextractions`.
**Returns:** `{ Items[], TotalCount, ... }` of extractions awaiting human review.
**Logic:** filters on the extraction's processing/validation state; paginated.
**Callers:** no controller route in the deployed build.

### `fn_api_select_script_runs_v1(_page integer, _pagesize integer, _script text)` → text
**Reads:** `admin_script_runs`.
**Returns:** `{ Items[], TotalCount, Page, PageSize, TotalPages }`.
**Logic:** run history, newest first, optional exact `script` filter. Each item carries status, counters, output and duration.
**Callers:** `GET /api/admin/activity`; `GET /api/admin/workers/{worker}/runs`; `AdminScriptStore`; `AdminSyncCoordinator` (status recovery after a restart).

### `fn_api_select_studentplacements_v001(...)` / `fn_api_select_placementstats_v001()` / `fn_api_select_placementsummary_v001()`
**Reads:** `studentplacements` (legacy camelCase table; **currently 0 rows**).
**Returns:** legacy list/statistics/summary shapes (`items`, `totalCompanies`, `bySourceGroup`, `topCompanies`, …).
**Logic:** pre-rewrite reporting over the old Gmail parser output. No production writer exists any more, so these return empty aggregates.
**Callers:** no controller route in the deployed build (kept for historical compatibility).

---

# B. Historical season APIs (`hist` schema only)

All take `_season text` and are called with `'202526'`. Each validates the season and returns `{ status: 'ERROR' }` for an unknown one.

### `fn_api_hist_company_v1(_season, _page, _pagesize, _search)` → text
**Reads:** `hist.companies`, `hist.offers`, `hist.placed_students`.
**Returns:** `{ Items[], TotalCount, Page, PageSize }`; per company: `company`, `jobcount`, `placedstudents`, `firstplacedat`, `lastplacedat`, `roles[]`, `branches[]`, `campuses[]`, `package`.
**Logic:** archived company rollup, same shape as the live company-wise endpoint so the frontend can switch seasons without changing its parser.
**Callers:** `GET /api/placements/company-wise?season=202526`.

### `fn_api_hist_students_v1(_season, _page, _pagesize, _search)` → text
**Reads:** `hist.placed_students` (+ derived CTEs).
**Returns:** `{ Items[], TotalCount, Page, PageSize }`; per student: `rollno`, `studentname`, `email`, `branch`, `program`, `college`, `offercount`, `bestpackage`, `offers[]`.
**Logic:** archived student directory; builds offers per student from the roster rows, deduped and aggregated.
**Callers:** `GET /api/placements/students?season=202526`.

### `fn_api_hist_branchstats_v1(_season)` → text
**Reads:** `hist.stats_branches`, `hist.stats_summary`, `hist.stats_timeline`.
**Returns:** the **same** branch-stats contract as the live function (`batch`, `branches[]`, `totals`, `distribution`, `finedistribution`, `timeline`).
**Logic:** reads the precomputed archive statistics rather than recomputing; re-shapes `stats_summary` + `stats_branches` + `stats_timeline` into the live JSON contract.
**Callers:** `GET /api/placements/branch-stats?season=202526`.

### `fn_api_hist_roster_v1(_company, _season)` → text
**Reads:** `hist.placed_students`.
**Returns:** `{ status, job, placedCount, students[] }` with roll, name, branch, program, email, package, `placedat`, `offeremailid`.
**Logic:** company roster for the archive; company matched on the normalised key.
**Callers:** `GET /api/placements/companies/{company}/placed-students?season=202526`.

### `fn_api_hist_jobs_v1(_season, _page, _pagesize, _company, _search)` → text
**Reads:** `hist.jobs`, `hist.job_eligibility`.
**Returns:** `{ Items[], TotalCount, ... }` with the live job-feed field names.
**Logic:** archived job feed, same pagination/search contract as live.
**Callers:** `GET /api/jobs?season=202526`.

### `fn_api_hist_jobdetail_v1(_jobid, _season)` → text
**Reads:** `hist.jobs`, `hist.job_eligibility`, `hist.job_eligibility_courses`.
**Returns:** `{ status, data{...} }` with the job + eligibility marks + courses; `documents` is always empty (archive has no files).
**Logic:** lookup by archived `job_id`; deliberately returns no download links.
**Callers:** `GET /api/jobs/{id}?season=202526`.

### `fn_hist_overview_v1(_season)` → text
**Reads:** `hist.stats_summary`, `hist.placed_students`.
**Returns:** `{ status, season, label, batchYear, source, headline{ placed, avgPackage, highestPackage, totalOffers, uniqueStudentsWithOffers, companiesTotal, companiesWithData, campusLikelyOffers, campusPct }, details, jobs }`.
**Logic:** the authoritative archive headline; merges the precomputed summary with live counts from the roster so the two cannot drift silently.
**Callers:** `GET /api/placements/hist/overview`.

### `fn_hist_hired_no_posting_v1(_season)` → text
**Reads:** `hist.companies`, `hist.placed_students`.
**Returns:** companies that hired students but have no recorded posting, with `studentsplaced`, `avgpackage`, `roles`, `rolecount`.
**Logic:** anti-join between the roster and the company posting list.
**Callers:** `GET /api/placements/hist/hired-no-posting`.

### `fn_hist_company_names_v1(_season)` → text
**Reads:** `hist.companies`.
**Returns:** a list of company names for the archive filter UI.
**Callers:** `GET /api/placements/hist/company-names`.

### `fn_hist_branch_stats_v1(_season)` → text
**Reads:** `hist.stats_branches`.
**Returns:** `{ status, season, branches[] }` (per-branch offers/median).
**Logic:** thin reader of the precomputed branch table; used as an internal building block by the archive overview.
**Callers:** no direct controller route.

### `fn_hist_company_placements_v1(_season, _page, _pagesize, _search)` → text
**Reads:** `hist.companies`, `hist.offers`, `hist.placed_students`.
**Returns:** `{ Items[], Page, TotalPages }`.
**Logic:** alternate company rollup used by the archive helpers.
**Callers:** no direct controller route.

### `fn_hist_placed_students_v1(_season, _company)` → text
**Reads:** `hist.placed_students`.
**Returns:** `{ status, placedCount, offerRows, students[] }`.
**Logic:** roster reader used by the archive company endpoints.
**Callers:** no direct controller route.

---

# C. Ingestion write functions

All are `VOLATILE`, `SECURITY INVOKER`, return a small JSON status object, and are idempotent by design (upsert or existence check). They are the **only** way rows enter the pipeline tables.

### `fn_api_insert_gmailmessage_v001(17 args)` → text
**Args:** `_gmailmessageid, _gmailthreadid, _sourcegroup, _sourcegroupemail, _sender, _recipient, _cc, _bcc, _replyto, _subject, _receivedat, _bodytext, _bodyhtml, _snippet, _hasattachments, _labelids, _rawpayload`.
**Writes:** `gmailmessages` (insert or update on `gmailmessageid`).
**Returns:** `{ status, message, id }`.
**Logic:** validates that the Gmail id is present, then upserts the cached message; timestamps are set server-side; `processingstatus` starts at `RECEIVED`. Re-running over the same message updates the body/labels rather than duplicating.
**Callers:** `GmailSyncService.SaveMessageAsync`.

### `fn_api_insert_gmailattachment_v001(7 args)` → text
**Args:** `_sysgmailmessageuuid, _gmailattachmentid, _filename, _mimetype, _filesize, _filepath, _extractedtext`.
**Writes:** `gmailattachments` (upsert on `gmailattachmentid`).
**Returns:** `{ status, message, id }`.
**Logic:** an `ON CONFLICT (gmailattachmentid) DO UPDATE` that **preserves an existing `extractedtext`** when the incoming value is null/empty — so a re-sync cannot wipe OCR/text already produced.
**Callers:** `GmailSyncService`.

### `fn_api_update_gmailmessage_status_v001(_messageuuid, _status)` → text
**Writes:** `gmailmessages.processingstatus`.
**Returns:** `{ status, message }`.
**Logic:** status transition only (e.g. `PROCESSED`, `REVIEW_REQUIRED`); no other column touched.
**Callers:** `GmailSyncService`.

### `fn_api_save_emailextraction_v001(36 args)` → text
**Args:** message uuid, category, relevance + rejection reason, title/content/source, company/role/package details, job type/location/joining/deadline/interview/round/venue, event fields (name/topic/speaker/dates/registration/prize/team/organiser), eligibility, hiring flow, students JSON, total students, links, additional info, processing status, validation message.
**Writes:** `emailextractions` (upsert on `sysgmailmessageuuid`).
**Returns:** `{ status, message, id }`.
**Logic:** one row per message carrying the **whole** LLM extraction as typed columns; `_students` is stored as JSON text. Re-extraction replaces the row.
**Callers:** `GmailSyncService`.

### `fn_api_insert_studentplacement_v001(14 args)` → text
**Writes:** `studentplacements` (legacy camelCase table).
**Logic:** plain insert of one parsed placement (message id, student, company, package, job uuid, notes). **No production caller remains**; the table is empty.
**Callers:** none found.

### `fn_api_post_job_v001(14 args)` → text
**Args:** `_sysjobuuid, _supersetjobidentifier, _company, _jobprofile, _placementcategory, _placementcategorycode, _content, _createdat, _deadline, _location, _package numeric, _packageinfo, _jobdescription, _placementtype`.
**Writes:** `jobs` (upsert on `supersetjobidentifier`).
**Returns:** `{ id }`.
**Logic:** the Superset catalogue upsert. `id` is the Superset UUID; the natural key is `supersetjobidentifier`. Re-syncing a posting updates its text/deadline/package in place instead of duplicating it. Dates are parsed from text with fallbacks.
**Callers:** `SuperSetSyncService` (jobs sync).

### `fn_api_post_notice_v001(7 args)` → text
**Args:** `_sysidentifier, _title, _content, _author, _createdat, _updatedat, _postedby`.
**Writes:** `notices` (upsert on `supersetidentifier`).
**Returns:** `{ id, status }`.
**Logic:** notice upsert; `status` is forced to `Active` on write.
**Callers:** `SuperSetSyncService` (notices sync).

### `fn_api_post_jobdocument_v001(6 args)` → text
**Writes:** `jobdocuments` (upsert on `documentidentifier`).
**Logic:** stores name/path/content type/size for a remote document; the binary is downloaded separately to the documents volume.
**Callers:** `SuperSetSyncService`.

### `fn_api_post_jobeligibility_v001(_sysjobuuid, _level, _criteria text)` → text
**Writes:** `jobeligibilities`.
**Logic:** stores one eligibility mark per (job, level); `_criteria` arrives as text and is cast to numeric. Updates an existing row for the same job/level rather than duplicating.
**Callers:** `SuperSetSyncService`.

### `fn_api_post_jobeligibilitycourse_v001(_sysjobuuid, _coursename)` → text
**Writes:** `jobeligibilitycourses`. Per (job, course) upsert.
**Callers:** `SuperSetSyncService`.

### `fn_api_post_jobgender_v001(_sysjobuuid, _gender)` → text
**Writes:** `jobgenders`. Per (job, gender) upsert.
**Callers:** `SuperSetSyncService`.

### `fn_api_post_jobhiringflow_v001(_sysjobuuid, _sequence, _stagename)` → text
**Writes:** `jobhiringflows`. Per (job, sequence) upsert; preserves stage order.
**Callers:** `SuperSetSyncService`.

### `fn_api_post_jobskill_v001(_sysjobuuid, _skillname)` → text
**Writes:** `jobskills`. Per (job, skill) upsert. Table is empty because Superset currently supplies no skills.
**Callers:** `SuperSetSyncService`.

---

# D. Derivation and synchronisation

### `fn_api_sync_offer_students_v1()` → text
**Reads:** `offer_students`, `offers`, `companies`, `job_placed_students`.
**Writes:** `job_placed_students`.
**Returns:** `{ status, message, jobsTotal, jobsMatched, jobsWithoutPlacements, studentsConsidered, studentsMapped, mappingsInserted, duplicatesSkipped, companiesMatched, companiesSkipped, totalMappings, lastRunAt }`.
**Logic:** the original projector: for each (company, student) it selects the **earliest** offer (`ORDER BY offers.created_at`) as the winner and inserts one mapping; `ON CONFLICT DO NOTHING` makes it **insert-only** — it never removes or re-attributes an existing row. Consequently a rebuild cannot correct a stale mapping.
**Callers:** `scripts/phase1_regression.py` (regression); superseded by v2 in production.

### `fn_api_sync_offer_students_v2()` → text
**Reads:** `offer_students`, `offers`, `jobs`, `companies`, `job_placed_students`.
**Writes:** `job_placed_students` (insert **and** delete).
**Returns:** `{ status, message, syncVersion, jobsTotal, jobsMatched, jobsWithoutPlacements, studentsConsidered, studentsMapped, mappingsInserted, mappingsRemoved, duplicatesSkipped, candidatesScored, companiesMatched, companiesSkipped, totalMappings, lastRunAt }`.
**Logic:** the authoritative projector. For every (company, student) it scores candidate job rows (role/profile similarity via `fn_role_job_score_v1`, company normalisation) and keeps **exactly one** mapping — the best-scoring job. It inserts missing mappings, updates changed ones, and **deletes mappings that no longer score**, which is why the table can shrink. Company matching is normalised, not string-equal. Runs every 10 minutes in the matching worker.
**Callers:** `MatchingWorkerHost` (interval `Workers:MatchingIntervalMinutes`, default 10); `AdminScriptRunner` (`offer_sync`); `GET /api/admin/jobs/sync-offer-students`.

### `fn_api_offer_sync_changes_v1(_since timestamptz)` → text
**Reads:** `job_placed_students` (diff against a snapshot taken at run start).
**Returns:** `{ mappingsInserted, studentsAdded, companiesTouched, changes[] }`.
**Logic:** reports what the sync changed during a run, so the admin UI can show a delta rather than re-reading the whole table.
**Callers:** `AdminScriptRunner` (post-run summary).

### `fn_refresh_student_branch_campus_v1()` → text
**Reads:** `job_placed_students`, `offer_students`, `shortlist_students`.
**Writes:** `student_branch_campus` (upsert on `roll_no`).
**Returns:** `{ status, message, rowsChanged, rowsTotal, lastRunAt }`.
**Logic:** rebuilds the roll→branch/campus/batch lookup from every roll observed in the pipeline plus the deterministic roll mapper; records `batch_year` and `updated_at`. Idempotent and safe to re-run.
**Callers:** `AdminScriptRunner` / maintenance tooling; no HTTP route of its own.

---

# E. Admin, delete and worker functions

### `fn_api_delete_all_gmail_v001()` → text
**Writes:** deletes all rows from `emailextractions`, `gmailattachments`, `gmailmessages`.
**Returns:** `{ status, message, messagesBefore, attachmentsBefore, extractionsBefore, messagesDeleted, attachmentsDeleted, extractionsDeleted, durationMs }`.
**Logic:** destructive mailbox reset. It deliberately does **not** touch `emails`, `offers` or `job_placed_students`, so placement data survives a mailbox wipe.
**Callers:** `DELETE /api/admin/gmail` (via `AdminDeleteScripts`).

### `fn_api_delete_all_jobs_v001()` → text
**Writes:** deletes `jobdocuments` (collecting `documentpath` first), `jobeligibilities`, `jobeligibilitycourses`, `jobgenders`, `jobhiringflows`, `jobskills`, then `jobs`.
**Returns:** `{ jobsDeleted, documentRowsDeleted, documentPaths[] }`.
**Logic:** returns the on-disk paths so the API can delete the files after the transaction; `job_placed_students` rows disappear via the cascading FK.
**Callers:** `DELETE /api/admin/jobs` (via `JobCleanupService`).

### `fn_api_delete_all_placed_students_v001()` → text
**Writes:** deletes all `job_placed_students`.
**Returns:** `{ status, message, mappingsBefore, mappingsDeleted, studentsCleared, companiesCleared, durationMs }`.
**Logic:** clears the dashboard mapping only; source offers/extractions remain. The next v2 sync repopulates it.
**Callers:** `DELETE /api/admin/jobs/placed-students`.

### `fn_api_script_run_begin_v1(_script, _username, _message)` and `(_script, _username, _message, _run_trigger)` → text
**Writes:** `admin_script_runs` (insert, status `running`).
**Returns:** `{ status, message, id }` (the run id used by later calls).
**Logic:** opens an audit row. The 4-argument overload additionally records the trigger (manual vs automatic); the 3-argument version is the legacy signature.
**Callers:** `AdminScriptRunLog.Begin`.

### `fn_api_script_run_finish_v1(_id, _status, _message, _counters, _output, _error, _durationms)` → text
**Writes:** `admin_script_runs` (status, counters JSON, output, error, duration, finished timestamp).
**Returns:** `{ status, message }`.
**Callers:** `AdminScriptRunLog.Finish`.

### `fn_api_script_run_log_v1(_script, _status, _username, _message, _counters, _output, _durationms)` → text
**Writes:** `admin_script_runs` as a **single completed row** (no separate begin/finish).
**Logic:** convenience for short scripts that only need a result record.
**Callers:** `AdminScriptRunLog.Log`.

### `fn_api_worker_heartbeat_v1(_worker, _metrics)` → text
**Writes:** `admin_workers.metrics`, `last_heartbeat_at`, `updated_at`.
**Returns:** `{ status, worker }`. Creates the row if the worker is new.
**Callers:** `WorkerStore.HeartbeatAsync` (every `Workers:HeartbeatSeconds`, 15 s).

### `fn_api_worker_success_v1(_worker, _metrics)` → text
**Writes:** `admin_workers`: `state='RUNNING'`, clears `last_error`, sets metrics + `last_success_at`.
**Callers:** `WorkerStore.SuccessAsync` after a successful cycle.

### `fn_api_worker_set_state_v1(_worker, _state, _error, _restart, _host_id)` → text
**Writes:** `admin_workers`: state (validated against the 7 allowed values), error text, host id, `state_since`; increments `restart_count` when `_restart` is true.
**Returns:** `{ status, worker, previous, state }`.
**Callers:** `WorkerStore.SetStateAsync` (supervisor).

### `fn_api_worker_set_desired_v1(_worker, _desired)` → text
**Writes:** `admin_workers.desired_state` (`running` | `stopped`, CHECK-enforced).
**Returns:** `{ status, changed, worker, desired }`.
**Callers:** `POST /api/admin/workers/{worker}/start|stop|automatic`.

### `fn_api_worker_log_v1(_worker, _run_id, _severity, _event, _message, _ts)` → text
**Writes:** `admin_worker_logs` (severity CHECK: DEBUG/INFO/WARN/ERROR).
**Callers:** `WorkerStore.LogAsync`.

### `fn_api_worker_logs_since_v1(_worker, _after_id, _limit)` → text
**Reads:** `admin_worker_logs`.
**Returns:** `{ Items[], Count, Cursor }` — keyset pagination by `id > _after_id`.
**Logic:** powers the SSE stream's catch-up; never offsets, so log growth cannot cause duplicates/skips.
**Callers:** `AdminWorkersController` (stream + `/{worker}/logs`).

### `fn_api_worker_log_prune_v1(_worker, _keep)` → text
**Writes:** deletes all but the newest `_keep` rows for one worker.
**Callers:** no scheduled caller in the deployed code (invoked manually/operationally).

### `fn_api_workers_v1(_worker text)` → text
**Reads:** `admin_workers`.
**Returns:** `{ Items[] }` (all workers, or one when `_worker` is supplied) with state, desired state, metrics, counters and timestamps.
**Callers:** `GET /api/admin/workers`.

---

# F. Pure helpers (IMMUTABLE unless noted)

### `fn_branch_from_roll_v1(_roll text)` → text
**Logic:** deterministic roll→branch mapper. Handles the MTech `24…` prefix, the 10-digit JUIT `99…` form, and a hardcoded table of 20 numeric roll ranges for B.Tech branches. Returns `NULL` for non-numeric or unmapped rolls. Immutable, so it can be indexed/used in queries freely.
**Callers:** `fn_api_select_branch_stats_v1`, `fn_refresh_student_branch_campus_v1`, regression scripts.

### `fn_batch_year_from_roll_v1(_roll text)` → integer
**Logic:** strips non-digits; rejects alphabetic rolls; MTech `24…` wins over the JUIT 9-digit rule; `99…` prefix is stripped only when a real roll remains; year = `2000 + first two digits`, accepted only in **2015–2035**; otherwise `NULL`.
**Callers:** `fn_refresh_student_branch_campus_v1`, stats.

### `fn_campus_from_roll_v1(_roll text)` → text
**Logic:** maps roll prefixes to JIIT campuses (Sector 62 vs Sector 128); 10-digit `99…` rolls resolve to Sector 128; non-numeric rolls return `NULL`.
**Callers:** `fn_campus_resolved_v1`, stats.

### `fn_campus_resolved_v1(_roll text, _cell text)` → text
**Logic:** when the pipeline recorded a campus/“cell” string (e.g. a university name in the mail), that evidence wins; otherwise falls back to `fn_campus_from_roll_v1`.
**Callers:** branch/campus statistics and regression scripts.

### `fn_norm_company_v1(_name text)` → text
**Logic:** canonical company key: lowercases, strips punctuation/legal suffixes (`pvt`, `ltd`, `inc`, `technologies`, …), collapses whitespace, then sorts the surviving tokens alphabetically so word order can never split a company (`Oracle Financial Software Services Ltd` == `Oracle Financial Services Software Limited (OFSS)`). This is the join key used across `jobs`, `offers`, `offer_students`, `hist.companies.company_key`.
**Callers:** `fn_api_select_company_placements_v1`, `fn_api_sync_offer_students_*`, `fn_hist_*`, chatbot, regression scripts.

### `fn_norm_role_v1(_role text)` → text
**Logic:** canonical role key (lowercase, punctuation/whitespace normalisation, seniority/level noise removal) used to compare extracted roles with posting profiles.
**Callers:** `fn_role_job_score_v1`, `fn_api_sync_offer_students_v2`, pipeline SQL.

### `fn_role_job_score_v1(_role text, _profile text)` → integer
**Logic:** token-overlap score between a normalised offer role and a job profile (unnests both into words, counts matches, weights position). Higher = better match; `0` = unrelated. Used to choose the single job a student's offer is attributed to.
**Callers:** `fn_api_sync_offer_students_v2`.

### `t_jsonparam(x json)` → text
**Language:** SQL (the only non-PL/pgSQL function).
**Logic:** returns the JSON argument as text — a shim that lets ADO.NET pass a JSON payload through a table function boundary without a cast ambiguity.
**Callers:** used by functions that accept JSON parameters (e.g. the legacy extraction/stats paths).

---

# G. Write-path invariants (verified in the bodies)

1. **Nothing writes `job_placed_students` except `fn_api_sync_offer_students_v1/v2` and the delete function.** No controller inserts into it.
2. **Nothing writes `jobs` except `fn_api_post_job_v001`** (and the delete function). The child catalogue is written only by the `post_job*` family.
3. **`emails` is written by the Python pipeline**, not the .NET API (the .NET Gmail path writes `gmailmessages` / `emailextractions` for the legacy flow).
4. All upserts are keyed on **natural business keys** (`gmailmessageid`, `supersetjobidentifier`, `documentidentifier`, `sysgmailmessageuuid`, `(job, level)`, …), so re-running any ingestion function is safe.
5. All delete functions are **manual-only** and reachable only behind the admin JWT.

---

# H. Reproducing the verbatim bodies

This catalog records each function's signature, return contract, tables touched, decision rules and callers. The **verbatim** `pg_get_functiondef` bodies (4,223 lines for all 72) were captured at inspection. To reproduce them:

```sql
SELECT n.nspname || '.' || p.proname || '(' || pg_get_function_identity_arguments(p.oid) || ')',
       pg_get_functiondef(p.oid)
FROM pg_proc p
JOIN pg_namespace n ON n.oid = p.pronamespace
WHERE n.nspname = 'public'
  AND p.proname LIKE 'fn_%' OR p.proname = 't_jsonparam'
ORDER BY 1;
```

Run it through `docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -X -A -t -f -'` (the database port is not published). No function is `SECURITY DEFINER`, so the definitions contain no embedded credentials.

For the four largest analytics functions, the catalog states the rule set (cohort, per-head aggregation, band spine, curve) rather than transcribing every predicate; the verbatim body is the authority if a tie-breaker or filter detail matters.

