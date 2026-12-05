# Security & Data Quality

Findings from the live stack and the deployed source. Each item is marked **Verified** (observed) or **Inferred** (reasoned from structure). Severity is impact-based, not CVSS.

---

## 1. Security posture — what is solid

| Control | Status | Evidence |
|---------|--------|----------|
| Database not exposed to the internet | Verified | no published `5432`; only Caddy publishes 80/443 |
| Only the proxy publishes ports | Verified | `docker-compose.yml` |
| DB reachable only on the compose network | Verified | network `jiit-placement_default` |
| TLS termination at the edge | Verified | Caddy + `caddy_data` volume |
| All functions `SECURITY INVOKER` | Verified | no `prosecdef` anywhere |
| JWT signature/issuer/audience/lifetime validated | Verified | `TokenValidationParameters` |
| JWT secret minimum length enforced (fails closed) | Verified | `< 32 bytes` ⇒ `InvalidOperationException` |
| Login uses constant-time comparison | Verified | `FixedTimeEquals` |
| Secrets are not in git | Verified | `.env` ignored; `backend/credentials.json` ignored; tracked `appsettings.Production.json` has empty secret values |
| Swagger not exposed in production | Verified | `UseSwagger` guarded by `IsDevelopment()` |
| Write endpoints require admin JWT | Verified | `[Authorize]` on every admin controller |
| Sync endpoints are single-flight | Verified | `AdminSyncCoordinator` |
| Chatbot cannot reach admin tables | Verified | `ChatbotDataAccess` allow-list |
| Chatbot has a rate limit | Verified in source — **chatbot not deployed** | 30/min/IP, configurable |

---

## 2. Security findings

### S1 — Shared admin identity with full destructive power · **High**
**Verified.** One `Admin:Username` / `Admin:Password` pair; every token carries `role=Admin`. There is no user table, no per-user attribution beyond a string, and no scope separation. A single token can delete all jobs, all mail cache and all placement mappings (`DELETE /api/admin/*`). Compromise of one browser session is equivalent to full control.

### S2 — Logout is not durable · **High**
**Verified.** Revocation is an in-memory `ConcurrentDictionary<jti, exp>`. A backend restart clears it, so a logged-out token authenticates again until its 8-hour expiry. There is no token versioning, no server-side session table, no "revoke all".

### S3 — No login throttling or lockout · **Medium**
**Verified.** `POST /api/admin/login` has no attempt counter, delay or lockout. Failed attempts are logged but not limited. A shared, long-lived credential is therefore brute-forceable at the network's request rate. (Caddy provides no rate limiting either.)

### S4 — Database errors returned to clients · **Medium**
**Verified.** Multiple controllers return `"Error: " + ex.Message`, and several return raw `DataTable`-derived messages. PostgreSQL errors can disclose table/column/function names and constraint names. This is information disclosure, not direct compromise.

### S5 — The application connects as `postgres` superuser · **High**
**Verified.** The only login role in the cluster is `postgres` (`rolsuper = true`, `rolbypassrls = true`), and `pg_stat_activity` showed all 7 application connections (plus psql sessions) authenticated as `postgres`. There is no least-privilege application role. Consequences: RLS (if ever added) would be bypassed; any SQL injection or compromised backend credential is full database control; destructive functions run with unrestricted rights. Current functions are parameterised (`DataEntity` passes parameters) and no dynamic SQL was found in application functions — so this is a latent, structural risk rather than an observed injection. A dedicated `app_rw` role with only the needed EXECUTE/CRUD grants would remove it.

### S6 — OAuth callback has no visible `state` round-trip · **Medium (unverified)**
**Inferred.** `GmailController` builds the consent URL and the callback accepts `code`; the controller does not compare a `state` value, and `ExchangeCodeAsync(code, redirectUri)` takes no state. Whether `GetAuthorizationUrl` embeds a state that is validated elsewhere could not be confirmed. Consequence if absent: an attacker who can obtain an authorization code for this client could overwrite the stored refresh token, disrupting ingestion. Flagged in `DOCUMENTATION_GAPS.md`.

### S7 — Chatbot rate limit keys on the proxy-observed IP · **Low/Medium (unverified, not deployed)**
**Inferred.** Not live at inspection (chatbot is working-tree only). The bucket uses `Connection.RemoteIpAddress`. If `ForwardedHeaders` is not configured, every client appears as the Caddy container IP (one global bucket, easy to exhaust) or, depending on Caddy's defaults, the real IP. Either way the limit is process-local and resets on restart.

### S8 — Expensive public endpoint with no statement timeout · **Medium**
**Verified.** `GET /api/placements/branch-stats` is anonymous and runs a large analytics CTE; `statement_timeout = 0`; `work_mem = 4 MB`. A few concurrent calls can saturate CPU/IO. `pageSize` is also uncapped on placement endpoints.

### S9 — Student PII is publicly readable · **By design, but a privacy exposure**
**Verified.** `GET /api/placements/students` returns names, roll numbers, emails, branches and offer details; `GET /api/notices/email` returns sender/recipient addresses, subjects and body text; `GET /api/notices/email/{id}` returns shortlisted student names and rolls. This is the product's intended public surface, but it means the deployment publishes student contact data to anyone who can reach the site. No consent/retention mechanism exists in the schema.

### S10 — Mail content at rest is unencrypted · **Medium**
**Verified.** `emails` (13 MB), `gmailmessages` (18 MB) and attachments contain full message bodies and sender/recipient data. At-rest protection is whatever the volume/disk provides; there is no column encryption, no tokenisation and no retention policy.

### S11 — Attachment paths and file volume · **Low**
**Verified.** `gmailattachments.filepath` / `jobdocuments.documentpath` are server-local paths. The API resolves documents through the job detail rather than accepting a path, so path traversal is not exposed — but the paths themselves are in the DB and backups.

### S12 — No backup encryption/verification in scope · **Unknown**
The 02:15 UTC backup cron exists, but its destination, retention and restore test were not verified. See gaps.

---

## 3. Data-quality findings

### 3.1 Structural

| # | Finding | Evidence | Impact |
|---|---------|----------|--------|
| D1 | **18 FKs total; most joins are logical** | `pg_constraint` | orphans are possible in `jobeligibilities`, `jobdocuments`, `shortlist_students.roll_no`, `student_branch_campus`, `gmail* → gmailmessages` |
| D2 | **`hist` has zero FKs** | `pg_constraint` | archive integrity depends entirely on the importer |
| D3 | **No CHECK on `jobs.status`** | constraints list | arbitrary status strings are accepted |
| D4 | **`companies.name` is unique, but the canonical key is `fn_norm_company_v1(name)`** | column + function | two display names that normalise alike can create two company rows; rollups may split or merge unexpectedly |
| D5 | **No unique key on `offers` / `offer_students` / `shortlist_events`** | constraints | re-extraction can duplicate rows unless the pipeline deletes first (pipeline behaviour not fully verified) |
| D6 | **No unique guarantee of one canonical email per cluster** | columns only (`is_canonical`, `cluster_key`) | two canonicals per thread/cluster are possible; the notice browser would show both |
| D7 | **`jobeligibilities.criteria` is numeric but written from text** | `post_jobeligibility` casts `_criteria` | a non-numeric criterion makes the sync for that job fail (silently skipped) |
| D8 | **No `updated_at` on several tables** | columns | change detection relies on business logic, not timestamps |

### 3.2 Content

| # | Finding | Evidence | Impact |
|---|---------|----------|--------|
| D9 | `jobskills` is **empty (0 rows)** | count | any "skills required" answer has no data |
| D10 | `studentplacements` (legacy) is **empty (0 rows)** | count | legacy endpoints return empty aggregates; must not be used |
| D11 | Five backup tables (one phase-0, four `*_rockwell_*`) are inert | counts | confusion risk for "which table is live"; they have no PK/FK |
| D12 | Two abandoned migration stamps (`alembic_version`, `__EFMigrationsHistory`) | count 1 each | schema provenance is unclear from the DB alone |
| D13 | `jobeligibilitycourses` = 1,192 rows / **353 MB**; `jobhiringflows` = 726 / **212 MB**; `jobgenders` = 432 / **120 MB** | `pg_total_relation_size` | very wide text/JSON payloads; backup and vacuum cost |
| D14 | `admin_worker_logs` = 442,367 rows / 164 MB and grows continuously | count | no scheduled prune; `fn_api_worker_log_prune_v1` has no caller |
| D15 | Placement counts are **non-monotonic** | v2 deletes stale mappings | "we had 550 yesterday, 547 today" is expected, not data loss |
| D16 | Package data is mixed: numeric `ctctotal` vs text `ctcraw` vs `packageinfo` | columns + read logic | averages and comparisons must pick a basis; read functions suppress `packageinfo` when a CTC exists |
| D17 | `jobs` rows are never deleted when upstream removes a posting | sync design | a withdrawn drive can remain `Active` until its deadline passes |
| D18 | Campus/branch are partly inferred from roll number | `fn_campus_*`, `fn_branch_*` | unresolved rolls yield NULL branch/campus in stats |
| D19 | Historical archive is a single season (`202526`) with 1,340 roster rows | `hist` counts | any "trend across years" question has only one archive point |
| D20 | `hist.placed_students` 1,340 vs earlier `reltuples` estimates in the thousands | exact count vs estimate | use exact counts; planner estimates are unreliable on this table |

### 3.3 Ingestion reliability (observed incidents)

| # | Finding | Evidence | Impact |
|---|---------|----------|--------|
| D21 | Reconcile sweep uses a **global 500-message cap**, first group wins | watcher configuration/logs; Nov-2026 incident | later source groups starve; placements silently missing |
| D22 | Messages can be marked `\Seen` before the 60 s UNSEEN poll | incident analysis | mail is invisible to the poll and depends on reconcile |
| D23 | Combination of D21+D22 produced missed Amazon/GreyB placements | live incident, corrected with `scripts/missing_mail.py` | the safety net failed exactly when needed |
| D24 | Permanent fix (per-group budget) exists but is **not deployed** | working tree | the defect remains live until deployed |

---

## 4. Operational resilience

| Area | Observation | Risk |
|------|-------------|------|
| Disk | root FS ≈ 19 GB, ~8 GB free after cleanup; earlier 100% fill caused `57P03` | **High** — Postgres refuses connections when the disk fills |
| Image retention | prune step added to `deploy-remote.sh` (images > 7 days) | mitigated |
| Backups | 02:15 UTC cron exists; restore path unverified | **High if untested** |
| Log growth | `admin_worker_logs` unbounded | medium |
| Connections | `max_connections=100`, no pooler | medium under burst |
| Workers | 3 desired=running, healthy at inspection | — |
| Monitoring | no external uptime/alerting found in the compose stack | medium |
| Statement timeout | disabled | medium |
| Autovacuum | defaults; large deletes can bloat | low/medium |

---

## 5. Remediation priorities

1. **Make logout durable** (DB-backed revocation or short token lifetime + refresh).
2. **Deploy the per-group reconcile fix** and add a missed-mail alert.
3. **Add login throttling** and, ideally, per-admin accounts.
4. **Stop returning `ex.Message`** to clients; log and return a correlation id.
5. **Cap `pageSize`** and set a `statement_timeout` for the API role.
6. **Verify a restore** from the 02:15 backup; record RPO/RTO.
7. **Schedule `fn_api_worker_log_prune_v1`** (e.g. keep 200k rows).
8. **Add the missing unique constraints** or make the pipeline's replacement semantics explicit.
9. **Encrypt or shorten retention** of raw mail bodies if policy requires.
10. **Confirm the OAuth `state` check** and the forwarded-headers configuration.

---

## 6. What was *not* found (positive results)

* No SQL injection sink in the deployed controllers (all values go through parameters).
* No stored procedure that builds SQL from user input.
* No secrets committed to git.
* No `SECURITY DEFINER` function and no `search_path` hijack surface.
* No public DB port.
* No admin endpoint reachable without a token (except login).
* No chatbot path to admin/worker/credential tables.
* No PII in this documentation set.
