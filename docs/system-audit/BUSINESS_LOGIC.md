# Business Logic

This is the behavioural specification of the live system: what each process does, in what order, with which rules, and what can go wrong. Everything here was read from the deployed source (`backend/`, `services/placement_pipeline/`) or the live database.

---

## 1. Season routing (the outer contract)

* Two seasons: **202627** (live, schema `public`) and **202526** (archive, schema `hist`).
* `PlacementSeason.IsLive` treats missing/blank/`202627` as live; `IsHistorical` matches `202526` exactly after trimming; `IsValid` is the union.
* Controllers validate **before** touching the database. Invalid ⇒ 400.
* Live functions use unqualified names ⇒ resolve to `public` only.
* Historical functions qualify `hist.*` ⇒ cannot see live rows.
* There is no union, no materialised cross-season view and no shared id space. A live `jobId` cannot resolve in the archive and vice versa.

Consequence: the same frontend page can switch season by query parameter and receives the *same JSON shape*; only the data source changes.

---

## 2. Ingestion, path A — the IMAP watcher (continuous)

**Process:** `/opt/venv/bin/python scripts/watch_mail.py`, working directory `/opt/pipeline`, spawned and supervised by the .NET `ImapWorkerHost`.

**Sources:** five Gmail source groups (mailboxes). Each group has a name, an address and a token; the watcher polls each independently.

**Cycle:**

1. Poll each source group for **UNSEEN** mail, newest first, up to the per-run cap.
2. For each message: fetch headers/body/attachments; persist the raw message and attachments; mark it processed.
3. Run the extraction pipeline (classification → relevance → structured extraction → validation) and persist the normalised rows.
4. Write a status file (`.imap_watcher_status.json`) with counts, last poll, errors and the reconcile handshake.
5. Sleep ~65 s, then repeat.

**Reconcile sweep:** every `IMAP_RECONCILE_INTERVAL_CYCLES` cycles (default **10**, ≈11 minutes) the watcher performs a wider sweep so that mail missed by the UNSEEN poll is still ingested. The sweep is the safety net for messages that were read in the mailbox before the watcher saw them.

**Deployed sweep budget (important):** `IMAP_RECONCILE_MAX_RESULTS` (default **500**) is applied as a **single global cap across all groups**. Because groups are swept in order, a busy group can consume the entire budget and later groups receive nothing. This was the root cause of the November 2026 missed-placement incident (Amazon/GreyB mail present but not ingested; corrected live with `scripts/missing_mail.py`). A permanent fix that makes the cap **per-group** (splitting the total evenly) exists in the working tree but is **not deployed** as of this inspection.

**Second known failure mode:** messages are marked `\Seen` before the 60-second UNSEEN poll can observe them, so mail read by a human (or another client) in that window is invisible to the poll and depends entirely on the reconcile sweep. The two defects compound.

**Idempotency:** every write is keyed on a Gmail id / message UUID, so re-processing is safe; the risk is *omission*, not duplication.

**Stop / reconcile handshake:** the supervisor writes `.imap_watcher.stop` or `.imap_watcher.reconcile`; the Python process polls those files. Reconcile requires an ack within 120 s and completion within 600 s, otherwise the supervisor reports a failure (it does not kill the process).

---

## 3. Ingestion, path B — the .NET Gmail sync (admin-triggered)

`POST /api/admin/gmail/sync` starts a single-flight run (`AdminScriptRunner`, script name `gmail_sync`). This path uses the **Google Gmail API** with the OAuth refresh token minted by `/api/gmail/auth` + `/api/gmail/auth/callback`.

Per message it:

1. skips the message if `fn_api_select_gmailmessage_v1` already has it;
2. upserts `gmailmessages` (`fn_api_insert_gmailmessage_v001`);
3. downloads attachments, stores files, upserts `gmailattachments` (`fn_api_insert_gmailattachment_v001`);
4. runs `EmailPreprocessor` → `EmailExtractionService` (LLM; Gemini-compatible endpoint, model from `Gemini:Model`; API key from configuration) → `EmailValidationService`;
5. persists the extraction with `fn_api_save_emailextraction_v001` and sets the message status (`fn_api_update_gmailmessage_status_v001`).

It writes **raw + legacy extraction** only. It does **not** write `emails`, `offers`, `offer_students` or `job_placed_students` — that is the Python pipeline's job.

`GmailSyncRequest`: `Query` (override the Gmail search), `MaxResults` (default 100), `Groups` (subset). Counters and log lines stream into the admin run view.

---

## 4. The normalised event model (Python pipeline output)

The pipeline writes the durable model that every read API uses:

| Table | Meaning | Dedup / identity |
|-------|---------|------------------|
| `companies` | canonical company + aliases | unique `name` (normalised) |
| `emails` | one row per Gmail message, with classification and confidence | unique `gmail_message_id` |
| `email_attachments` | attachment text/metadata | per email |
| `offers` | one row per offer batch in a mail | per email + company/role |
| `offer_students` | one row per student named in an offer | per offer + roll |
| `opportunities` | opportunity/event postings | per email |
| `shortlist_events` | shortlist/rejection event | per email + company + stage |
| `shortlist_students` | one row per shortlisted student | per event + roll |
| `funnel_counts` | round-by-round counts | per email + round |
| `student_placement_events` | normalised per-student status | unique (`email_id`,`roll_no`,`event_type`) |

### Email canonicalisation

A mail can be a duplicate or a revision of an earlier one. The pipeline records `is_canonical`, `dedup_of` and `revision_of` (self-FKs, `ON DELETE SET NULL`). **Only canonical emails are surfaced** in the email-notice browser and are used for attribution; duplicates remain in the table for audit.

### Classification

Each email carries a `classification` (job / offer / shortlist / event / notice / irrelevant …) and a `confidence`. The notice browser facets by classification. `is_canonical + classification` is what makes the public "notices" list readable rather than a raw mailbox dump.

### Company and role identity

* `fn_norm_company_v1(name)` — lower-case, strip punctuation and legal suffixes, collapse spaces, sort tokens (word order does not matter).
* `fn_norm_role_v1(role)` — lower-case, strip punctuation, remove seniority noise.

All cross-table company comparisons go through the normaliser. This is why a company can be "the same" across `jobs`, `offers` and the archive even when the display strings differ. It is also why deletes/joins that use plain `company` text can disagree with the read paths.

---

## 5. The placement projection (the table the UI actually reads)

`job_placed_students` is a **derived projection**, not source data. It is rebuilt by `fn_api_sync_offer_students_v2`, which runs:

* on a **10-minute** cadence in the `matching` worker;
* on demand via `POST /api/admin/jobs/sync-offer-students`.

Algorithm (as implemented in v2):

1. Build candidate pairs from `offer_students` joined to `offers` and to `jobs` on **normalised company**.
2. Score each candidate with `fn_role_job_score_v1(offer.role, job.jobprofile)`.
3. Keep **exactly one** job per `(company_key, roll_no)` — the best score (ties resolved deterministically).
4. Insert missing mappings; update changed ones.
5. **Delete** mappings that no longer have a qualifying candidate.

Counters returned: `jobsTotal`, `jobsMatched`, `jobsWithoutPlacements`, `studentsConsidered`, `studentsMapped`, `mappingsInserted`, `mappingsRemoved`, `duplicatesSkipped`, `candidatesScored`, `companiesMatched`, `companiesSkipped`, `totalMappings`.

Consequences a chatbot must respect:

* A student appears **at most once per job** (unique constraint) but may appear under several jobs/companies.
* The table can shrink after a re-run; "number of placements" is a snapshot, not a monotonic total.
* A mapping is attributed to an `offer_email_id`, so deleting that email cascades the mapping away.
* The legacy v1 function is insert-only and can never correct a stale mapping; only v2 removes.

---

## 6. Placement statistics (`fn_api_select_branch_stats_v1`)

The analytics endpoint is not a simple `COUNT`. Its rules:

* **Cohort** — students are counted once. The function builds `student_rows` with one row per head, resolves the branch from `student_branch_campus` and falls back to `fn_branch_from_roll_v1`.
* **One package per head** — average, median and highest run over a single best CTC per student, never over offer rows. (A student with four offers must not be counted four times.)
* **Median** — `percentile_cont(0.5)` over that per-head value.
* **Placement percentage** — placed students over the cohort denominator, not over the number of offers.
* **Distribution** — coarse and fine package bands; the band spine is cross-joined so a branch with zero placements still returns all bands at `0`.
* **Timeline** — cumulative daily/monthly series derived from offer/placement dates.
* **Batch / reporting period** — the response states the graduating batch and the generated-at timestamp; the chatbot surfaces these with the numbers.

Historical branch stats are **precomputed** (`hist.stats_branches` / `stats_summary` / `stats_timeline`) and re-shaped into the same contract.

---

## 7. Eligibility (deterministic, no LLM)

Used by `GET /api/eligibility` and by the chatbot's eligibility intent. The rules are re-implemented in `EligibilityEvaluator` and are **not** stored in a function.

1. A profile is complete or rejected — all six inputs are mandatory (chatbot profiles are allowed to be partial, and then some criteria are "not evaluated").
2. For each job, collect recorded eligibility marks (`level`, `criteria`) and eligible courses/genders.
3. **Unit rule:** a numeric criterion `> 10` is a percentage; `≤ 10` is CGPA on the 10-point scale; `0` means no bar. CGPA × 10 = % so the two scales run in parallel. This is confirmed by the data (a record of `"7"` for CLASS_XII means 70%).
4. Map each level to the matching input: `CLASS_X`, `CLASS_XII`, `UG`/`CGPA`, etc.
5. Course match is normalised (`CSE` matches `B.Tech CSE`).
6. Gender rule applies only where recorded.
7. **Verdict:** any recorded criterion exceeded ⇒ `Ineligible`; otherwise `Eligible`. Two buckets only. No deadline, no backlog, no graduation-year logic (the data contains none).

The chatbot additionally reports partial verdicts when a criterion cannot be evaluated from the supplied profile, instead of guessing.

---

## 8. Superset catalogue sync (jobs + notices)

`SuperSetSyncService`, run by the `superset` worker every **15 minutes** (`Workers:SupersetIntervalMinutes`) and on demand from `POST /api/admin/jobs/sync`.

1. Authenticate to the Superset API with configured credentials (session/token held in memory).
2. Fetch notices → upsert with `fn_api_post_notice_v001` (status forced `Active`).
3. Fetch the job list → for each job:
   * upsert the posting (`fn_api_post_job_v001`);
   * eligibility marks (`fn_api_post_jobeligibility_v001`);
   * eligible courses (`fn_api_post_jobeligibilitycourse_v001`);
   * gender rules (`fn_api_post_jobgender_v001`);
   * hiring-flow stages (`fn_api_post_jobhiringflow_v001`);
   * skills (`fn_api_post_jobskill_v001`, currently never populated);
   * documents: download each file to the documents volume and record metadata (`fn_api_post_jobdocument_v001`).
4. Report counters and log lines.

Jobs are never deleted by the sync; a posting that disappears upstream remains in `jobs` with its last status. Only `DELETE /api/admin/jobs` removes the catalogue.

Documents are stored by path; the API streams them on demand. The database never holds the binary.

---

## 9. Deletions and their blast radius

| Operation | Deletes | Does **not** delete | Cascades |
|-----------|---------|---------------------|----------|
| `DELETE /api/admin/gmail` | `gmailmessages`, `gmailattachments`, `emailextractions` | `emails`, `offers`, mappings | none (no FKs from these tables) |
| `DELETE /api/admin/jobs` | `jobs` + all `job*` child rows, and the on-disk documents | placements source (`offer_students`), notices | `job_placed_students` via FK CASCADE |
| `DELETE /api/admin/jobs/placed-students` | all `job_placed_students` | everything else | none; repopulated by the next v2 sync |

Deleting an **email** (not exposed via HTTP, but possible from the pipeline) cascades into `offers`, `opportunities`, `shortlist_events`, `student_placement_events`, `funnel_counts`, `email_attachments` and `job_placed_students.offer_email_id` — i.e. it can silently remove public placements. This is the most dangerous unexposed write path in the schema.

---

## 10. Historical import (write path into `hist`)

`POST /api/admin/hist/import` (admin JWT) with `{ SourcePath, SeasonId, Label?, BatchYear?, Source? }`.

* `SourcePath` must be a **server-local** folder containing `csv/` and `raw/`.
* The importer reads the snapshot, normalises companies/roles, writes the 11 `hist` tables, recomputes `stats_summary` / `stats_branches` / `stats_timeline`, and records an `import_log` row (source counts, inserted, duplicates, validation, warnings, duration).
* It validates inserted vs source counts per table and reports a boolean per table.
* It never touches `public` and never deletes an existing season unless the importer is asked to replace it (the code re-imports into the same season id).
* Student PII is *in* the archive tables (names, rolls, emails) but the **response** contains counts only.

`GET /api/admin/hist/imports` lists the log.

---

## 11. Worker supervision (the control plane)

Three workers, one row each in `admin_workers`:

| Worker | Job | Cadence | Implementation |
|--------|-----|---------|----------------|
| `imap` | IMAP watcher | continuous, ~65 s poll, reconcile ~11 min | Python subprocess |
| `matching` | `fn_api_sync_offer_students_v2` | 10 min | .NET hosted loop |
| `superset` | jobs + notices + documents | 15 min | .NET hosted loop |

Each has `desired_state` (`running`/`stopped`) and an observed `state` (`STOPPED`, `STARTING`, `RECONCILING`, `RUNNING`, `STOPPING`, `FAILED`, `DEGRADED`).

* `WorkerSupervisor` reconciles desired vs actual, restarts a failed worker with backoff, and records `restart_count` / `last_error`.
* Heartbeat every 15 s (`fn_api_worker_heartbeat_v1`); a worker whose status is older than `StatusStaleSeconds` (180 s) is considered stale.
* Success clears the error and sets `RUNNING` (`fn_api_worker_success_v1`).
* All log lines go to `admin_worker_logs` and are streamed to the admin UI via SSE.
* The UI can only request start/stop/run-now/automatic; it cannot inject a command.

A `run-now` on `imap` triggers a reconcile (file handshake), not a second process.

---

## 12. Chatbot behaviour (summary — **working tree only, not deployed**)

> `ChatbotService`, `ChatbotDataAccess`, `ChatbotQueryParser` and `ChatController` are untracked at inspection. The behaviour below is implemented and test-covered locally but is not part of the production build. See `DOCUMENTATION_GAPS.md`.

`POST /api/chat` is **deterministic first**:

1. Parse the question into an intent (`ChatbotQueryParser`), extracting company, role, package threshold, year, branch, roll, etc.
2. Fetch only the public rows needed, through the same `fn_api_*` reads the website uses (`ChatbotDataAccess`).
3. Compute the answer in C# (counts, eligibility buckets, comparisons, stats).
4. Optionally call the LLM **only** to narrow free-form language into filters or to rephrase; every filter value is validated against the data; a fact-preserving guard rejects narration that changes a number/company/source, and the computed text is kept.
5. Attach sources, freshness and the answer `kind` (`Verified` / `Partial` / `Unavailable` / `Ambiguous` / `Unsupported`).

Failure of the LLM degrades to the computed answer or a clarifying question — never to invention. The full scope contract is `GET /api/chat/capabilities`.

---

## 13. Invariants and edge cases

1. **One winner per (company, student)** in the mapping; enforced by the unique key and by v2.
2. **Upserts keyed on business ids** — re-running any sync is safe.
3. **No job deletion on upstream disappearance** — status is the only signal.
4. **`jobskills` is empty** — any answer about "skills" must say the data is absent, not infer.
5. **`studentplacements` is empty** — legacy endpoints return empty aggregates; they are not a source of truth.
6. **Placement counts are per mapping**, and mappings can be removed; a chatbot quoting a count must state the as-of time.
7. **Package values** may arrive as `ctctotal` (numeric) or `ctcraw` (text). Read functions prefer `ctctotal` and suppress `packageinfo` when a CTC exists, to avoid double-reporting.
8. **Search is `ILIKE`-based**, so it is case-insensitive but not fuzzy (no trigram use in the API despite the extension being installed).
9. **`pageSize` is not uniformly capped** — only notices enforces 100; analytics endpoints are expensive at large sizes.
10. **Deleting an email cascades into public placements** (see §9) — the highest-impact hidden side effect in the system.
