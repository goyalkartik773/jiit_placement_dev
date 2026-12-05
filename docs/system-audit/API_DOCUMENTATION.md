# API Documentation

**Verified 2026-11-12** against the deployed backend source (`backend/Controllers/*`, `backend/Program.cs`) and the function bodies it calls.

Base URL (production): `https://jiitplacements.duckdns.org` — Caddy terminates TLS and proxies `/api/*` to the .NET container. There is **no API version prefix**; routes start at `/api`.

---

## 1. Conventions

### Response envelope

Almost every controller returns `Common.ReturnResponse`:

```json
{ "status": true, "Message": "…", "Data": { … } }
```

Note the **mixed casing** — `status` is lower-case, `Message` and `Data` are capitalised. This is the real wire format; clients depend on it.

Two deliberate exceptions:

* `POST /api/admin/login` returns `{ success, message, token, username, expiresAt }`.
* `GET /api/jobs/{jobId}/documents/{documentId}` streams a file, not JSON.

On failure: `status=false`, `Message` carries a human-readable reason (often `"Error: " + ex.Message`), HTTP status is 400 / 401 / 404 / 409 / 429 / 500 / 502 depending on the endpoint. **Exception text is returned to the caller** on several endpoints — see `SECURITY_AND_DATA_QUALITY.md`.

### Pagination

Where present: `page` (default 1), `pageSize` (default 20 unless stated), and the JSON payload carries `TotalCount`, `Page`, `PageSize`, `TotalPages`. `pageSize` is clamped in several controllers (e.g. notices caps at 100). Out-of-range pages return an empty `Items` array, not an error.

### Seasons

`season` is a query parameter on the read endpoints:

| Value | Behaviour |
|-------|-----------|
| omitted / empty / `202627` | live season (`public` tables) |
| `202526` | historical season (`hist` tables) |
| anything else | **400** before any DB access |

The exact message for an invalid season comes from `PlacementSeason.InvalidSeasonMessage(season)`.

### Auth summary

| Surface | Requirement |
|---------|-------------|
| `/api/jobs*`, `/api/placements/*`, `/api/notices*`, `/api/eligibility`, `/api/gmail/auth*` | anonymous |
| `/api/chat*` | anonymous — **chatbot is working-tree only, not deployed** |
| `/api/dashboard`, `/api/admin/*`, `/api/admin/workers/*`, `/api/admin/analytics/*`, `/api/admin/hist/*` | admin JWT (`Authorization: Bearer <token>`) |
| `POST /api/admin/login` | anonymous (credentials in body) |

JWT: HS256, issuer/audience `JIITPlacement`, 8-hour default lifetime, 1-minute clock skew, revocation by `jti` in an in-memory store (see `SESSION_ARCHITECTURE.md`). `RequireHttpsMetadata=false` (the app is reached over HTTP inside the compose network).

---

## 2. `AdminController` — `/api/admin`

Source: `backend/Controllers/AdminController.cs` (624 lines). Admin login/logout, sync orchestration, destructive deletes, activity and overview.

| # | Method & path | Auth | Body / query | DB function | `Data` on success |
|---|---------------|------|--------------|-------------|-------------------|
| 1 | `POST /api/admin/login` | anonymous | `{ "Username": "…", "Password": "…" }` | none (config compare, fixed-time) | raw `{ success, message, token, username, expiresAt }` |
| 2 | `POST /api/admin/logout` | JWT | — | none (revokes current `jti`) | `null` |
| 3 | `GET /api/admin/jobs/count` | JWT | — | `fn_api_count_jobs_v001` | `{ count }`-style job count |
| 4 | `POST /api/admin/jobs/sync` | JWT | optional `{ "SyncJobs": true, "SyncNotices": true }` | `fn_api_post_job_v001` + child `post_job*` / `fn_api_post_notice_v001` | run accepted / busy state |
| 5 | `GET /api/admin/jobs/sync/status` | JWT | — | `fn_api_select_script_runs_v1` (recovery) | run snapshot |
| 6 | `POST /api/admin/gmail/sync` | JWT | optional `GmailSyncRequest` | `fn_api_insert_gmailmessage_v001` etc. | run accepted / busy state |
| 7 | `GET /api/admin/gmail/sync/status` | JWT | — | — (in-memory run store) | run snapshot |
| 8 | `POST /api/admin/jobs/sync-offer-students` | JWT | — | `fn_api_sync_offer_students_v2` | run snapshot + counters |
| 9 | `GET /api/admin/jobs/sync-offer-students/status` | JWT | — | `fn_api_offer_sync_changes_v1` | run snapshot + counters |
| 10 | `DELETE /api/admin/gmail` | JWT | — | `fn_api_delete_all_gmail_v001` | deletion counters |
| 11 | `DELETE /api/admin/jobs/placed-students` | JWT | — | `fn_api_delete_all_placed_students_v001` | deletion counters |
| 12 | `GET /api/admin/activity` | JWT | `page=1`, `pageSize=12`, `script` (optional) | `fn_api_select_script_runs_v1` | `{ Items, TotalCount, Page, PageSize, TotalPages }` |
| 13 | `GET /api/admin/overview` | JWT | — | `fn_api_admin_overview_v1` | counters + mailbox block |
| 14 | `GET /api/admin/jobs/{jobId}/placed-students` | JWT | — | `fn_api_select_placed_students_v1` | `{ job, placedCount, students }` |
| 15 | `DELETE /api/admin/jobs` | JWT | — | `fn_api_delete_all_jobs_v001` | `{ jobsDeleted, documentRowsDeleted, documentPaths }` |

### Notes that matter

* **Login** compares against `Admin:Username` / `Admin:Password` with a constant-time comparison; if either is unset it logs an error and refuses. A failed login is written to `admin_script_runs` (`script='login'`, `status='failed'`). Successful login is also logged.
* **Logout** revokes the token's `jti` until its natural expiry; the token itself remains cryptographically valid, so revocation is only effective while the process/store lives (see session doc).
* **Busy semantics**: sync endpoints are single-flight. If another script is running they return `409 Conflict` with the busy script name (`AdminSyncCoordinator.TryBeginScript`). Re-posting does not queue.
* **Gmail sync body** (`GmailSyncRequest`): `Query` (optional Gmail search override), `MaxResults` (default **100**), `Groups` (optional subset of source-group names). Omitted body = defaults.
* **`DELETE /api/admin/gmail`** wipes mailbox cache + attachments + legacy extractions but **not** `emails`/`offers`; placements survive.
* **`DELETE /api/admin/jobs`** also deletes on-disk documents using the returned `documentPaths`.
* **`DELETE /api/admin/jobs/placed-students`** clears only the mapping; the next v2 sync rebuilds it.
* The status endpoints read the in-memory `AdminScriptStore`; after a process restart they fall back to `fn_api_select_script_runs_v1` so the UI still shows the last run.

---

## 3. `AdminWorkersController` — `/api/admin/workers`

Source: 423 lines. Read-and-control surface for the three supervised workers: `imap`, `matching`, `superset`.

| # | Method & path | Auth | Query / body | Backing state | Response |
|---|---------------|------|--------------|---------------|----------|
| 1 | `GET /api/admin/workers` | JWT | — | `fn_api_workers_v1(null)` + live host observation | `Items[]` with state/desired/metrics/last heartbeat |
| 2 | `GET /api/admin/workers/{worker}/status` | JWT | — | `fn_api_workers_v1(worker)` | one worker status |
| 3 | `GET /api/admin/workers/{worker}/runs` | JWT | `page=1`, `pageSize=20` | `fn_api_select_script_runs_v1` | paginated run history |
| 4 | `GET /api/admin/workers/{worker}/logs` | JWT | `afterId=0`, `limit=200` | `fn_api_worker_logs_since_v1` | `{ Items, Count, Cursor }` |
| 5 | `POST /api/admin/workers/{worker}/start` | JWT | — | `fn_api_worker_set_desired_v1(worker,'running')` | `{ changed, worker, desired }` |
| 6 | `POST /api/admin/workers/{worker}/stop` | JWT | — | `fn_api_worker_set_desired_v1(worker,'stopped')` | same |
| 7 | `POST /api/admin/workers/{worker}/run-now` | JWT | — | supervisor trigger | accepted / busy |
| 8 | `POST /api/admin/workers/{worker}/automatic` | JWT | `{ "Automatic": true }` | desired-state toggle | `{ changed, worker, desired }` |
| 9 | `GET /api/admin/workers/{worker}/logs/stream` | JWT | `lastEventId=0` | SSE over `fn_api_worker_logs_since_v1` | `text/event-stream` |

### Notes

* The supervisor owns the truth. These endpoints **request** a state; they cannot inject a command, path or script name. An unknown worker returns 404.
* The SSE stream is read-only, heartbeats every **15 s**, catches up in pages of 500 (max 10 pages) and closes without affecting the worker.
* `run-now` on the `imap` worker writes the reconcile ack file and waits up to `ReconcileAckSeconds` (120 s); the watcher then runs a reconcile cycle. Timeout ⇒ 504-style failure without killing the loop.
* `runs` on the `imap` worker reports reconcile runs; on `matching`/`superset` it reports their script runs.

---

## 4. `PlacementController` — `/api`

Source: 342 lines. Public read-only placement dashboards.

| # | Method & path | Query | Season support | DB function | `Data` |
|---|---------------|-------|----------------|-------------|--------|
| 1 | `GET /api/placements/company-wise` | `page=1`, `pageSize=20`, `search`, `season` | live + hist | `fn_api_select_company_placements_v1` / `fn_api_hist_company_v1` | `{ Items, TotalCount, Page, PageSize, TotalPages }` |
| 2 | `GET /api/placements/students` | `page`, `pageSize`, `search`, `season` | live + hist | `fn_api_select_student_search_v1` / `fn_api_hist_students_v1` | `{ Items, TotalCount, Page, PageSize, TotalPages }` |
| 3 | `GET /api/placements/branch-stats` | `season` | live + hist | `fn_api_select_branch_stats_v1` / `fn_api_hist_branchstats_v1` | branch stats object |
| 4 | `GET /api/placements/jobs/{jobId}/placed-students` | — | **live only** | `fn_api_select_placed_students_v1` | `{ job, placedCount, students }` |
| 5 | `GET /api/placements/companies/{company}/placed-students` | `season` | **historical only** | `fn_api_hist_roster_v1` | `{ job, placedCount, students }` |

### Notes

* #4 ignores `season` and always reads the live mapping; an unknown job returns 404 with a message.
* #5 **requires** `season=202526`; a live call is a 400 with explicit guidance to use the job-keyed endpoint. An unknown company is a 404.
* Company matching for #5 is normalised, so `"Amazon"` and `"Amazon India"` resolve alike where the normaliser collapses them.
* `search` matches student name / roll / email / company; empty search returns the full paginated list.
* `pageSize` is not hard-capped here (only the notices controller caps at 100) — large values are allowed and can be expensive.

---

## 5. `JobController` — `/api`

Source: 262 lines.

| # | Method & path | Query | Season | DB function | Response |
|---|---------------|-------|--------|-------------|----------|
| 1 | `GET /api/jobs` | `page=1`, `pageSize=20`, `company`, `search`, `season` | live + hist | `fn_api_select_jobs_v1` / `fn_api_hist_jobs_v1` | `{ Items, TotalCount, Page, PageSize, TotalPages }` |
| 2 | `GET /api/jobs/{id}` | `season` | live + hist | `fn_api_select_jobdetail_v1` / `fn_api_hist_jobdetail_v1` | job object (documents empty for hist) |
| 3 | `GET /api/jobs/{jobId}/documents/{documentId}` | — | **live only** | `fn_api_select_jobdetail_v1` (existence) + file storage | binary stream |

### Notes

* #2 returns 404 when the id is unknown; the historical detail deliberately has an empty `documents` array so no download link renders.
* #3 resolves the document through the job detail, then streams from the documents volume with the recorded content type and filename. It never exposes an arbitrary path. Historical ids have no documents, so this is a 404.
* The job feed's `status` is the Superset status (`Active` etc.); the site treats `Active` + future deadline as "open" (the chatbot applies the same rule).

---

## 6. `NoticeController` — `/api`

Source: 154 lines.

| # | Method & path | Query | DB function | `Data` |
|---|---------------|-------|-------------|--------|
| 1 | `GET /api/notices` | `page=1`, `pageSize=20` (capped 100), `search` | `fn_api_select_notices_v1` | `{ Items, TotalCount, Page, PageSize, TotalPages }` |
| 2 | `GET /api/notices/email` | `page`, `pageSize` (capped 100), `search`, `type` | `fn_api_select_email_notices_v1` | `{ Items, TotalCount, Page, PageSize, TotalPages, Facets }` |
| 3 | `GET /api/notices/email/{id}` | — | `fn_api_select_email_notice_detail_v1` | email detail with attachments/rounds/students |

### Notes

* #2 is the email-notice browser: canonical emails only, `type` filters the classification, `Facets` always reflects the search **before** the type filter so the UI can show all categories.
* #3 returns 404 when the function reports `found=false`.

---

## 7. `EligibilityController` — `/api`

Source: 188 lines. **Deterministic** eligibility; no DB writes, no LLM.

`GET /api/eligibility`

| Query | Type | Required |
|-------|------|----------|
| `cgpa` | decimal | **yes** |
| `course` | string (e.g. `CSE`, `B.Tech CSE`) | **yes** |
| `program` | string (e.g. `B.Tech`, `M.Tech`) | **yes** |
| `classx` | decimal (percentage) | **yes** |
| `classxii` | decimal (percentage) | **yes** |
| `gapyear` | bool | **yes** |
| `season` | `202627` \| `202526` | no |

**Response:** `Data` = `{ profile, jobs[] }`-style payload where each job is marked `Eligible` or `Ineligible` with the recorded criteria and the per-criterion reason. Two buckets only — no deadline/window logic.

**Rules implemented in `EligibilityEvaluator`** (independent of SQL):

* any recorded criterion whose cutoff exceeds the student's value ⇒ `Ineligible`; otherwise `Eligible`;
* `criteria > 10` is a percentage, `≤ 10` is on the 10-point CGPA scale, `0` means no bar; the two scales run in parallel (CGPA × 10 = %);
* level→input mapping (CLASS_X, CLASS_XII, UG/CGPA, etc.);
* course matching is normalised and accepts `CSE` / `B.Tech CSE` forms;
* `gapyear` is accepted but only applied where the job actually records such a rule (the source data has none — see gaps).

400 is returned per missing/invalid input with a specific message; `season` is validated first and an unknown season is a 400.

This controller is intentionally self-wiring: it constructs its own read-only `EligibilityDataAccess` from `IConfiguration` and needs no DI registration.

---

## 8. `HistoricalController` — `/api`

Source: 186 lines.

| # | Method & path | Auth | Query / body | DB function | Notes |
|---|---------------|------|--------------|-------------|-------|
| 1 | `POST /api/admin/hist/import` | JWT | `HistoricalImportRequest` | (writes `hist.*` via the import service) | re-import a snapshot folder |
| 2 | `GET /api/admin/hist/imports` | JWT | `season`, `limit=20` | reads `hist.import_log` | import history |
| 3 | `GET /api/placements/hist/overview` | anon | `season=202526` | `fn_hist_overview_v1` | headline + details |
| 4 | `GET /api/placements/hist/hired-no-posting` | anon | `season=202526` | `fn_hist_hired_no_posting_v1` | companies with hires but no posting |
| 5 | `GET /api/placements/hist/company-names` | anon | `season=202526` | `fn_hist_company_names_v1` | filter list |

`HistoricalImportRequest`: `{ SourcePath, SeasonId="202526", Label?, BatchYear?, Source? }`. `SourcePath` must be a server-local folder containing `csv/` and `raw/`. The response is `HistoricalImportResult` (counts, duplicates, per-table validation, warnings, duration) — **no student PII**.

Only `202526` exists in `hist.seasons`; importing another season id would create a new archive, which is supported by the code but has never been exercised in production.

---

## 9. `GmailController` — `/api`

Source: 121 lines. OAuth bootstrap only; both actions are `[AllowAnonymous]` because Google redirects the browser without a session.

| # | Method & path | Behaviour |
|---|---------------|-----------|
| 1 | `GET /api/gmail/auth` | builds the Google consent URL from the request's own scheme/host and redirects (302) |
| 2 | `GET /api/gmail/auth/callback?code&error` | exchanges the code for a refresh token, writes it to the Gmail token volume, then redirects to the admin UI with a status |

Errors are surfaced as a redirect with a short message; the token itself is never returned to the browser. No other Gmail routes exist in the deployed build (the old mailbox browser was removed).

---

## 10. `DashboardController` — `/api`

| # | Method & path | Auth | DB function | `Data` |
|---|---------------|------|-------------|--------|
| 1 | `GET /api/dashboard` | JWT | `fn_api_select_dashboard_v1` | 8 headline counters |

Aggregate stats are admin-only by design.

---

## 11. `AnalyticsController` — `/api/admin/analytics`

Source: 274 lines. **GA4 only** — no database access.

| # | Method & path | Query | Cache |
|---|---------------|-------|-------|
| 1 | `GET /api/admin/analytics/overview` | `from`, `to`, `device`, `country`, `source`, `page` | `Analytics:CacheSeconds` (default 60 s) |
| 2 | `GET /api/admin/analytics/timeseries` | same + `metric` | 60 s |
| 3 | `GET /api/admin/analytics/breakdown` | same + `dimension`, `limit=20` | 60 s |
| 4 | `GET /api/admin/analytics/realtime` | — | 15 s |

Three response shapes, chosen deliberately:

* **not configured** (no enabled flag / property id / service-account file) → `200` with `enabled:false` and no payload;
* **GA4 failure/timeout** → `502` with a short safe message (never the GA4 body);
* **success** → `200` with the shaped payload.

The service-account key stays server-side as a path; no credential is ever returned or logged. Failures are never cached.

---

## 12. `ChatController` — `/api/chat` — **working tree only (NOT deployed)**

> **Status:** `ChatController`, `Models/Chatbot/`, `Services/Chatbot/` and the `Program.cs` registrations are **untracked** at inspection, so this controller is **not in the deployed image**. The contract below is the implemented design; `/api/chat` returns 404 in production until it is committed and deployed.

Source: 177 lines. Anonymous by design (it only exposes public records).

| # | Method & path | Body / query | Notes |
|---|---------------|--------------|-------|
| 1 | `POST /api/chat` | `{ "Message": "...", "Profile": { ... }, "IncludeEvidence": false }` | one grounded answer |
| 2 | `GET /api/chat/capabilities` | — | machine-readable scope contract |

`ChatStudentProfile`: `Cgpa`, `UgPercent`, `ClassXPercent`, `ClassXiiPercent`, `Course`, `Gender` — **all optional**; a missing field makes dependent criteria "not evaluated" rather than defaulting.

`ChatAnswer` carries: the answer text, a `kind` (`Verified` / `Partial` / `Unavailable` / `Ambiguous` / `Unsupported`), sources, freshness, and clarifications. `IncludeEvidence` adds the evidence snapshot used to build it (public data only).

Failure modes:

* chatbot disabled (`Chatbot:Enabled=false`) → **404**;
* rate limit exceeded (`Chatbot:RateLimitPerMinute`, default **30/min/IP**; 0 disables) → **429** with `Retry-After` guidance in the message;
* missing message → 400; message longer than `Chatbot:MaxMessageLength` (default **2000**) → 400;
* internal failure → 500 with a generic message (details logged, not returned).

---

## 13. Cross-cutting

| Concern | Implementation |
|---------|----------------|
| JSON casing | System.Text.Json defaults; `Common.ReturnResponse` fields serialise as `status`/`Message`/`Data` |
| CORS | named policy `AllowReactApp`, applied globally |
| Swagger | registered in `Program.cs` via `AddSwaggerGen`/`UseSwagger` |
| Auth middleware order | `UseCors` → `UseAuthentication` → `UseAuthorization` → `MapControllers` |
| Error leakage | several controllers put `ex.Message` into `Message` |
| Max upload | no upload endpoints exist; documents are downloaded from Superset by the backend |
| Idempotency | writes are upserts keyed on business ids (see function catalog) |
| Concurrency | sync endpoints are single-flight via `AdminSyncCoordinator`; reads are not locked |
