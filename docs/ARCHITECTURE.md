# JIIT Placement Alerts — End-to-End Architecture

Generated 2026-10-03 from a repo-wide trace of all three projects under
`D:\jiit_placement_alerts`. Companion to `CROSSCHECK.md` (that file inventories
*dead code*; this one explains *how the system runs*).

---

## 0. The one-paragraph version

Three components of this repository share **one PostgreSQL database** (`jiit_placement`)
and there is **zero HTTP traffic between the backends**. A Python long-running
IMAP watcher pulls placement mail off Gmail, classifies it into a 14-value
taxonomy (with a Gemini→Groq→DeepSeek LLM failover for the hard cases) and
writes ten tables. An ASP.NET Core app exposes those tables — plus its own
SuperSet jobs pull — as a JSON API on `:5104`. A React app on `:5173` has
exactly **one** base URL (`:5104`) and never talks to Python at all. Two
ingestion steps are deliberately manual (admin button clicks); everything
inside the mail cycle is automatic — but the cycle itself needs a human to
start the process, and **it is currently not running**.

---

## 1. Big picture

```
 ┌───────────────────────────────────────────────────────────────────────────┐
 │ REPO 1  placement_pipeline (Python)     REPO 2  backend (.NET 10)         │
 │                                                                           │
 │  ┌──────────────────────────────┐    ┌──────────────────────────────────┐ │
 │  │ IMAP watcher (long-running)  │    │ Read API   :5104   ← React only │ │
 │  │  python scripts/watch_mail.py│    │ Admin console (JWT, workers)    │ │
 │  │  60 s poll, single lock      │    │ Puller A: SuperSet (manual)     │ │
 │  │  spawned BY the backend      │    │ Puller B: Gmail OAuth (manual)  │ │
 │  ├──────────────────────────────┤    │ Puller B: Gmail OAuth (manual)  │ │
 │  │ FastAPI :8000  (OPS ONLY)    │    │                                  │ │
 │  │  nobody calls it             │    │                                  │ │
 │  └──────────────┬───────────────┘    └───────────────┬──────────────────┘ │
 │                 │  writes (SQLAlchemy/Alembic)       │ reads (fn_api_*)   │
 │                 │                                    │ + writes (Npgsql)  │
 │                 └───────────────┬────────────────────┘                    │
 │                                ▼                                          │
 │        ┌───────────────────────────────────────────────────────┐          │
 │        │   PostgreSQL :5432  —  db  jiit_placement              │          │
 │        │   THE only integration point. No .NET↔Python HTTP.    │          │
 │        └───────────────────────────┬───────────────────────────┘          │
 │                                    │  same origin in production           │
 │                                    │  (Caddy / → frontend, /api → :5104)  │
 └────────────────────────────────────┼──────────────────────────────────────┘
                                      ▼
 ┌───────────────────────────────────────────────────────────────────────────┐
 │ REPO 3  frontend (React, built to static files served by nginx :80)       │
 │   ONE base URL:  VITE_API_BASE_URL  ("" in production → same origin,      │
 │                 http://localhost:5104 in frontend/.env.development)       │
 │   No axios, no proxy, no WebSocket, no polling                           │
 └───────────────────────────────────────────────────────────────────────────┘
```

**Key inversion:** the Python FastAPI service — the one that *creates* the data
— is not read by anyone in production. The React app reads .NET, and .NET reads
Python's tables through Postgres functions. The `:8000` API exists purely so a
human can trigger and inspect sync/processing.

---

## 2. The three components, one line each

| Component (path) | Stack | Port | Role |
|---|---|---|---|
| `services/placement_pipeline` | Python 3, FastAPI, SQLAlchemy, Alembic, `imaplib` | 8000 (down) + watcher process | **Ingest + understand mail.** Writes `emails` and 9 derived tables. |
| `backend` | ASP.NET Core (.NET 10), Npgsql (no EF at runtime) | 5104 (+5000 for OAuth callback) | **Serve + admin.** Exposes `fn_api_*` SQL functions as JSON; pulls SuperSet and its own Gmail mirror; JWT admin console. |
| `frontend` | React 19, react-router, Vite, plain SCSS | 5173 | **Present.** 9 routes, 6 service modules, all pointed at `:5104`. |

Git: since 2026-10-05 this is **one repository** holding all three paths.
Before that each directory was its own repo; those histories are still on
`origin/frontend`, `origin/main` and `origin/backend`, and their tips are the
parents of the import commits, so `git log --graph` still shows them. This
file and `CROSSCHECK.md` live in `docs/`.

The diagrams below still label the three boxes `REPO 1`, `REPO 2` and
`REPO 3` — read those as `services/placement_pipeline`, `backend` and
`frontend` (the section headings use the same legacy labels for the same
reason).

**Deploying this?** `docs/DEPLOYMENT.md` is the EC2/Docker runbook; this file
only explains how the pieces fit together.

---

## 3. REPO 1 — `services/placement_pipeline`

### 3.1 How it reads mail: IMAP + app password, **no OAuth**

`.env.example:12-19` says it literally: *"NO OAuth, NO credentials.json, NO
token.json — the app password below is the only credential."*

```
IMAP_HOST=imap.gmail.com  IMAP_PORT=993  IMAP_MAILBOX=INBOX
IMAP_EMAIL=…              IMAP_APP_PASSWORD=…        (16-char Google app password)
```

- `app/gmail/imap_client.py:184-217` — `IMAP4_SSL` → `login` → `SELECT` →
  detects `X-GM-EXT-1`.
- `:360-365` fetches with **`BODY.PEEK[]`** (does not set `\Seen`).
- `:11-21` — Gmail identity is mapped to the old REST ids
  (`hex(X-GM-MSGID)` → `gmail_message_id`), so the migration IMAP↔REST caused
  **zero duplicates**.
- `:254-260` paces command groups by `GMAIL_MIN_INTERVAL_MS` (1100 ms).
- `:141-146` `ImapAuthError` fails fast, never retried; password is redacted
  from every log (`:178-182`).
- **`app/gmail/auth.py` and `client.py` no longer exist** — deleted in the
  transport migration (`docs/mail_transport_migration.md:17`). `CROSSCHECK.md`
  still points at them; that doc is stale.

### 3.2 What triggers a fetch: a long-running watcher, not cron

**Entry point:** `scripts/watch_mail.py`

```
python scripts/watch_mail.py [--once] [--status] [--stop] [--interval N] [--idle]
exit 0 clean · 1 cycle failed · 3 another instance already running · 4 auth failed
```

- `app/gmail/imap_watcher.py:67-69` owns three runtime files, all git-ignored:
  `.imap_watcher.lock`, `.imap_watcher_status.json`, `.imap_watcher.stop`.
- Single-instance **kernel lock** (`msvcrt.locking` on Windows) on byte 0 of
  the lock file — auto-released if the process dies, so there is no stale-PID
  problem (`:96-168`).
- `run_forever()` loops `run_once()` → sleep `IMAP_POLL_SECONDS`
  (default **60 s**, minimum 5). Optional IMAP IDLE short-circuits the wait and
  never replaces polling: an IDLE error logs `idle.disconnected` +
  `idle.fallback_to_poll` and the loop keeps polling.
- **The API supervises the watcher in two mutually exclusive in-process
  layers.** `ImapWorkerHost.ScheduleRestart` reacts to the child-exit event
  itself with backoff 5 s → 300 s (reset after a ≥ 5 min healthy run) →
  `watcher_exited` → `watcher_restarting` → `watcher_recovered`;
  `WorkerSupervisor.HeartbeatTickAsync` polls every `Workers:HeartbeatSeconds`
  (15 s in production) and relaunches a dead *automatic* worker, rate-limited
  to 5 starts per 10 minutes → `recover`. Both funnel through one ownership
  flag, so only whichever arrives first spawns the child; the loser stands down
  silently. The container (`restart: unless-stopped`) is the third layer, for
  the case where the whole API dies.
- **No scheduler ships with the repo.** `scripts/watch_mail.py` starts the
  daemon; the backend starts it for you.

**One cycle = six steps**:

```
① discover   UID SEARCH UNSEEN X-GM-RAW "list:<google-group>"  per source group
② store      run_sync()  → INSERT into emails (status PENDING)
             └─ skipped entirely if nothing was UNSEEN
③ mark       \Seen set ONLY for ids that now have a committed row  ← self-healing
④ poison     PENDING with retry_count >= IMAP_MAX_RETRIES(5)  →  FAILED
⑤ process    run_processing()  → PENDING → PROCESSED | FAILED | bounded requeue
⑥ summarize  log + .imap_watcher_status.json
```

Because `\Seen` is only set **after** a row commits, a crash mid-cycle leaves
the message UNSEEN and the next cycle picks it up again.

**Periodic reconcile.** Steps ①–③ are UNSEEN-only, so a message another client
already marked read is invisible to them. Every
`IMAP_RECONCILE_INTERVAL_CYCLES` (default **10**) successful cycles the watcher
re-runs the *same* bounded start-up sweep — newest
`IMAP_RECONCILE_MAX_RESULTS` (default **500**) messages per source group —
inside the running process. It is deduped on `gmail_message_id` (pre-check +
unique index), so it can never double-insert, and `0` disables it.
`request_reconcile()` (admin "Run Now") resets the same counter, so a manual
sweep and the periodic one never fire back to back.

### 3.3 What processing does to one email

`app/services/processing_service.py`, module docstring `:1-32`:

```
PENDING → PROCESSING → MIME/text handoff → classify+extract
        → 14-value taxonomy → Pydantic-validated rows
        → delete THIS email's old rows → insert → PROCESSED | FAILED
```

| # | Stage | Where |
|---|---|---|
| 1 | Re-link dedup cluster (canonical / `dedup_of` / `revision_of`) | `_link_cluster` `:110-137` |
| 2 | DB row → parser model (PG timestamptz → IST) | `parsers/email_adapter.py:24-38` |
| 3 | Deterministic extract: `prepare_parts` → classify → tables → category parsers | `src/placement_pipeline/ingest.py:285-352` |
| 4 | *Optional* legacy Gemini funnel fallback (default **off**) | `:285-302` |
| 5 | Map coarse category → **14-value taxonomy** | `classify_taxonomy` `:304` |
| 6 | Dedup copy short-circuit — writes classification only, **zero rows** | `:318-331` |
| 7 | Hybrid LLM gate (final-selection candidates only) | `:337-355` |
| 8 | **Delete-then-rebuild** this email's rows → idempotent reprocess | `_delete_derived` `:98-107` |
| 9 | Company resolve + row builders (offers/shortlists/opportunities/events) | `:375-479` |
| 10 | Cross-mail repeated-student drop (same company+role) | `_drop_repeated_students` `:150-274` |
| 11 | Write classification + signals + method back onto `emails` | `:519-522` |
| 12 | Status transition, per-email error isolation | `process_one` `:533-606` |

**The 14 categories** (`app/classifiers/taxonomy.py:19-35`):

```
FINAL_SELECTION · SHORTLIST · SELECTION_PROCESS_NOTICE · REGISTRATION ·
JOB_OPPORTUNITY · INTERNSHIP_OPPORTUNITY · HACKATHON · EVENT · WORKSHOP ·
WEBINAR · OFF_CAMPUS_OPPORTUNITY · GENERAL_PLACEMENT_NOTICE ·
IRRELEVANT · UNKNOWN
```

Hybrid multi-signal, never a single keyword; anything unmatched is `UNKNOWN`,
never a forced fit.

**What the extractors pull:**

| Extractor | Produces |
|---|---|
| `offers.py` | final selection → `offers` + `offer_students` (CTC, location, deadline, employment type) |
| `shortlists.py` | shortlist → `shortlist_events` + `shortlist_students` + `funnel_counts` |
| `opportunities.py` | hackathon/event/webinar/job → `opportunities` (register URL, eligibility, team rules) |
| `events.py` | append-only `student_placement_events` (roll-no timeline) |
| `companies.py` | `companies` get-or-create; raw spellings kept as aliases |
| `evidence.py` | provenance: confidence ladder + source sentence (`CONF_TABLE_ROW 1.00 … CONF_LLM 0.70`) |
| `llm_offers.py` | validated LLM verdict → rows with `method='llm'` |

### 3.4 The LLM: hybrid router, on by default

**Primary path** — `app/llm/router.py`, gated by `PLACEMENT_HYBRID_LLM`
(**default `true`**, `config.py:171`):

```
provider order:  gemini → groq → deepseek
key pools:       7 Gemini + 5 Groq + 4 DeepSeek = 16 accounts
models:          PLACEMENT_LLM_MODEL_GEMINI (default gemini-2.5-flash)
                 · openai/gpt-oss-120b · deepseek-chat
```

- **Fail-fast at startup:** if hybrid is on and any key is missing,
  `load_llm_config()` raises listing *variable names only* and neither uvicorn
  nor the watcher will boot (`config.py:199-218`). Only escape:
  `PLACEMENT_HYBRID_LLM=false` (fully deterministic offline mode).
- Failover ladder: quota/429 → next account of same provider → next provider →
  `LLMUnavailable` → keep the rule result as `rule_based_fallback` **and requeue
  the email to `PENDING`** for a later retry — bounded, see §3.5.
- Quota rest: `max(Retry-After, 60 s)` **without** tripping the circuit breaker.
- Verdict schema: `FINAL_SELECTION | NOT_FINAL_SELECTION | UNCERTAIN`. A
  non-final verdict means **no offer row and no `OFFERED` event** — the LLM can
  veto, and it can never invent students or counts.

### 3.5 One retry policy: bounded, backed off, provider-aware

A provider outage is **not** a bad message, so it has its own policy, separate
from the poison valve (`IMAP_MAX_RETRIES`, which keeps exempting the requeue
state via the shared `LLM_REQUEUE_PREFIX` in `app/models/email.py`).

| Env key | Default | Meaning |
|---|---|---|
| `LLM_RETRY_MAX` | `50` | Attempts per email. On the last one the deterministic result is **published as `PROCESSED`** and `error_message` records `LLM enrichment skipped after N attempts … rule-based result published`. `≤ 0` = never retry. |
| `LLM_RETRY_BACKOFF_SECONDS` | `900` | Minimum gap between two attempts on the same email, measured on `existing.updated_at` (bumped by `process_one` on every attempt — **no new column, no new table**). `0` = every cycle. |
| `LLM_PENDING_ALERT_MINUTES` | `30` | Emit one aggregated `llm.pending_alert` for every email newly past this age as `PENDING` + LLM-unavailable — one event per run (`stuck`, `total_stuck`, `oldest_email_id`, `oldest_age_minutes`, `email_ids`), each email alerted **once per process**, never once per cycle. `0` disables. |
| `IMAP_RECONCILE_INTERVAL_CYCLES` | `10` | Bounded reconcile re-run on a live watcher (see §3.2). `0` = start-up sweep only. |

Enforcement is split so no rule can be bypassed:

| Rule | Owner | Effect |
|---|---|---|
| Budget | `process_one` | `retry_count >= LLM_RETRY_MAX` → `PENDING` → `PROCESSED`, deterministic rows untouched. |
| Backoff | `pending_ids(..., llm_retry_backoff_seconds=…)` | A requeued row inside its window is not selected. Fresh mail is never delayed. |
| Provider gate | `run_processing` | If the router already reports **no eligible account** (read-only `providers_health()`), requeued rows are skipped and one rate-limited `llm.providers_unavailable` event is logged. `known` stays `False` until the process has made its first extraction, so an unknown report never suppresses work — the first attempt is what discovers an outage. |

`pending_ids` deliberately does **not** enforce the budget: an over-budget row
must still be selected once, or the transition that publishes it could never
run and it would be stranded in `PENDING` forever.

Structured events: `process.started` (once per cycle, with `llm_requeue`,
`llm_in_backoff`, `llm_providers_skipped`), `llm.retry_scheduled`,
`llm.retry_exhausted`, `llm.providers_unavailable`, `llm.pending_alert`,
`watcher.discovery` (only when `found > 0`), `watcher.reconcile_due`, and
`watcher.recovered` — the last one meaning *stale `PROCESSING` rows reset to
`PENDING` after a run died mid-email*, unrelated to the C# supervisor's
`watcher_recovered` (that one means the watcher **process** was restarted).
No keys, passwords or mail bodies are ever logged.

```
not a candidate            → rules only,  method="rule_based"
candidate + hybrid off     → rules only,  method="rule_based"
candidate + LLM answered   → LLM wins,    method="llm"
candidate + all providers  → rules kept,  method="rule_based_fallback"
  down                       email → PENDING (retry later)
```

**Secondary path** — `classifiers/llm_fallback.py`, a Gemini-only micro-fallback
for `SHORTLIST` prose that produced zero students/counts. Gated by
`PLACEMENT_LLM_ENABLED` (**default off**, a separate older variable not in
`.env.example`).

### 3.5 Idempotency & dedup — three layers

1. **Message level:** unique index on `gmail_message_id`; a pre-insert
   existence check plus an `IntegrityError` catch. Failure to verify is
   *treated as duplicate* — never a double insert (`sync_service.py:190-226`).
2. **Cluster level:** `dedup.cluster_key(subject, sender)` — normalised subject
   minus `Fwd:/Re:/A w:/Revised:/Correction:` prefixes (`Reminder:` deliberately
   kept) joined to the casefolded sender (`dedup.py:42-52`). Latest receipt wins
   canonical; the rest get `dedup_of`; a `Revised:`/`Correction:` member records
   `revision_of`. **A dedup copy writes no derived rows at all.**
3. **Reprocess level:** `_delete_derived` wipes only that email's rows before
   rebuilding → running twice converges to identical counts (README `:356-361`
   proves 596→596).

### 3.6 The ten tables

| Group | Tables |
|---|---|
| Raw store | **`emails`**, **`email_attachments`** |
| Canonical | `companies` |
| Extracted | `offers`, `offer_students`, `shortlist_events`, `shortlist_students`, `funnel_counts`, `opportunities`, `student_placement_events` |

Alembic (`alembic/versions/e93c6591e1da_…py`) creates all ten and
`alembic/env.py:37-43` **filters out every table it does not own**, so running
Python migrations can never touch the .NET tables.

### 3.7 The legacy package is load-bearing

`src/placement_pipeline` is the original deterministic parser library, still
installed editable (`pyproject.toml:24-25`, `where = ["src"]`). 14 of its 17
modules are required by the live `app/` package:

> *"The parser/classifier/dedup logic is reused from `src/placement_pipeline`;
> `app/` is the wiring: mail transport, status machine, PostgreSQL persistence,
> taxonomy mapping."* — `README.md:62-64`

The actual reading of an email — forwarded-history stripping, table extraction,
date/number/package parsing, `cluster_key` — all lives there. **Do not delete it.**
Only `src/placement_pipeline/api/app.py` (its own old read API) and `db.py`
(SQLite write path) are legacy-only.

### 3.8 What `:8000` actually serves (12 routes, ops only)

```
POST /api/gmail/sync                    fetch raw → emails (PENDING)
POST /api/gmail/process-pending         classify + extract PENDING
POST /api/gmail/messages/{id}/process   retry one message
GET  /api/sync/status                   live sync counters
GET  /api/processing/status             live processing counters
GET  /api/gmail/messages[/{id}]         inspect the corpus
GET  /api/companies[/{id}/funnel]       company + funnel rollups
GET  /api/placements[ /summary]         student timeline + aggregates
GET  /api/opportunities                 hackathons/events/webinars
GET  /health
```

Envelope `{success, message, data}`. **No auth** — README `:316-321` assumes the
placement cell's own network. **No production caller**: neither React nor .NET
has a single `localhost:8000` reference.

---

## 4. REPO 2 — `JIITPlacement`

### 4.1 What it is

A **read API + admin console + two ingestion pullers**, all pointed at the same
Postgres. `Program.cs` (225 lines):

- DI: `DataEntity` (raw Npgsql, deliberately *not* EF), named `HttpClient`s for
  `"SuperSet"` (30 s) and `"Gemini"` (120 s), the Gmail stack, the admin
  script store/runner/coordinator.
- **JWT = HMAC-SHA256** with `Jwt:Secret`; the app **refuses to boot** if the
  secret is under 32 bytes (`Program.cs:67-73`). Logout = `jti` revocation
  (in-memory). Claim mapping `username`/`role`/`jti`.
- CORS comes from configuration (`Cors:AllowedOrigins`, env
  `Cors__AllowedOrigins`) — no origin is hardcoded in the source.
- Swagger (Development only) at `/swagger`.
- **One `BackgroundService`: `WorkerRuntimeHostedService`**
  (`Services/WorkerRuntimeHostedService.cs`, registered in `Program.cs:151`).
  On start it resumes every worker whose `admin_workers.desired_state` is
  automatic, then heartbeats them; on shutdown it stops the ones it owns
  without touching the desired state. No Hangfire, no cron, no Quartz.

**Two files people misread:**

| File | Actually is |
|---|---|
| `rsa_public_key.txt` | **SuperSet's login password-encryption key** — read by `SuperSetService.cs:206-217`, PKCS#1-encrypts the portal password. Nothing to do with JWT. |
| `credentials.json` | **Google OAuth client secrets** for the .NET Gmail subsystem (`GmailService.cs:161-173`). Its token lives in `token.json` under `%LocalAppData%\JIITPlacement`. |

### 4.2 Routes — 8 controllers, **41 actions**

```
PlacementController      4   company-wise · students · branch-stats · jobs/{id}/placed-students
NoticeController         3   notices (Superset) · notices/email · notices/email/{id}
DashboardController      1   /api/dashboard            ← [Authorize], and React never calls it
AdminController         15   login/logout + 6 scripts + 3 status + overview/activity/…
AdminWorkersController   9   supervisor status/history/logs + start/stop/run-now/heartbeat
AnalyticsController      4   GA4 overview · timeseries · breakdown · realtime  ← [Authorize]
JobController            3   jobs · jobs/{id} · jobs/{id}/documents/{docId}
GmailController          2   gmail/auth · gmail/auth/callback
```

> Counts are `[Http*]` attribute counts measured in the tree, not inherited
> from `CROSSCHECK.md` (which said 37 and had already drifted — it predates
> `AdminWorkersController` and `AnalyticsController`, and it over-counted
> `GmailController`, which really is two actions).

Every body is `select * from fn_api_*(...)` wrapped in
`Common.ReturnResponse` → `{ status, Message, Data }`. **The SQL functions are
where the cross-repo reading happens.** The exception is the GA4 group below:
it does not touch the database at all.

### 4.3 The three ways data gets in

```
① SuperSet pull  ── MANUAL ──► jobs, notices + documents on disk
     POST /api/admin/jobs/sync
       → AdminSyncCoordinator (single slot, 409 if busy)
       → SuperSetSyncService.SyncAllAsync
       → login (RSA-encrypted pwd) → notices → per-job detail
       → download documents to D:\JIITPlacementFiles
       → fn_api_post_job_v001 + 6 sibling functions

② .NET Gmail pull ── MANUAL ──► gmailmessages, gmailattachments, emailextractions
     POST /api/admin/gmail/sync   (or POST /api/gmail/admin/sync|full-sync)
       → GmailSyncService.SyncAllAsync
       → Google.Apis.Gmail.v1 with OAuth2 bearer (NOT IMAP)
       → list per Google Group  → fetch → EmailPreprocessor
       → attachments (PDF/DOCX/XLSX via iTextSharp/OpenXml)
       → EmailExtractionService → Gemini (11-category taxonomy)
       → EmailValidationService → PROCESSED | REVIEW_REQUIRED | IRRELEVANT

③ Python writes ── AUTOMATIC ──► emails, offers, shortlist_*, opportunities, …
     (no HTTP — the Python process writes to the same database directly)
```

And one join that stitches ① and ③ together:

```
④ Job ↔ student match  ── AUTOMATIC ──► job_placed_students
     MatchingWorkerHost — at startup, then every
     Workers:MatchingIntervalMinutes (production: 10 min),
     actor "system (matching worker)"
       → AdminScriptRunner.RunOfferSyncAsync
       → fn_api_sync_offer_students_v2
         (normalize company: jobs ⨝ Python offers/offer_students/emails)

     POST /api/admin/jobs/sync-offer-students runs the same code on demand.
```

`PlacementController.cs:15-16` is right about *what* writes the table — that one
function, and nothing else — and only wrong about *who triggers it*: the driver
is the matching worker, not a human. Measured 2026-10-08: ten consecutive
`offer_sync` rows, every one `by=system (matching worker)`, ~10 min apart, and
the run that landed two new Magicpin students reported
`delta.changes=[{"company":"Magicpin","students":2}]`. The admin button is
"run it now", not "make it happen".

### 4.4 Services map

| Service | Does |
|---|---|
| `SuperSetService` | HTTP to `app.joinsuperset.com/tnpsuite-core`: login (RSA), notices, job list/detail, document URL |
| `SuperSetSyncService` | the jobs+notices ingestion → 7 `fn_api_post_*` writes |
| `FileStorageService` | documents under `D:\JIITPlacementFiles` + **path-traversal guard** |
| `GmailSyncService` | OAuth token load/refresh, Gmail REST list/get/attachments, full sync loop, per-message pipeline |
| `EmailPreprocessor` / `AttachmentProcessor` | parse + strip tracking boilerplate; text from PDF/DOCX/XLSX |
| `EmailExtractionService` / `PlacementExtractionService` | Gemini structured extraction (11-category / placement rows) |
| `EmailValidationService` | deterministic gate → `PROCESSED` vs `REVIEW_REQUIRED` |
| `AdminSyncCoordinator` | **single script slot** for all six commands, 409 + `busyScript` when occupied |
| `AdminScriptStore` / `AdminScriptRunner` / `AdminDeleteScripts` | in-memory console output, background gmail/offer runs, wipes |
| `JobCleanupService` | delete-all-jobs: DB function **then** files on disk |
| `AdminTokenService` / `…RevocationStore` | JWT sign + logout revocation |

> ⚠️ Possible DI gap: `PlacementExtractionService` takes a concrete `HttpClient`
> (`:22`) but only *named* clients are registered (`Program.cs:38,47`) — no
> `AddHttpClient<T>`. Worth a live check before touching that endpoint.

### 4.5 The admin contract with React

Frontend `adminService.ts:299-306` maps six keys → paths; `runScript()`
(`:334-341`) sends them with a bearer token:

| key | HTTP | server-side runner |
|---|---|---|
| `jobs_sync` | `POST /api/admin/jobs/sync` | `AdminSyncCoordinator` → SuperSet |
| `gmail_sync` | `POST /api/admin/gmail/sync` | `AdminScriptRunner` → Gmail OAuth |
| `offer_sync` | `POST /api/admin/jobs/sync-offer-students` | `AdminScriptRunner` → `fn_api_sync_offer_students_v2` |
| `delete_gmail` | `DELETE /api/admin/gmail` | `AdminDeleteScripts` |
| `delete_mappings` | `DELETE /api/admin/jobs/placed-students` | `AdminDeleteScripts` |
| `delete_jobs` | `DELETE /api/admin/jobs` | `JobCleanupService` |

"Run script" does **not** shell out to an OS command — it runs a server-side
background job with real console output streamed into `output[]` and persisted
to `admin_script_runs`. All six share **one** slot.

### 4.6 The one read that leaves the box — GA4

`AnalyticsController` (4 actions, all `[Authorize]`) is the only controller
whose data never comes from this database:

```
browser ──gtag.js──▶ GA4 property 557873948          (public, write-only)
                          ▲
                          │ runReport / runRealtimeReport
                          │ OAuth: service-account JSON, path from
                          │ Analytics__ServiceAccountFile (server-side, 600)
backend  GaAnalyticsService ──▶ analyticsdata.googleapis.com
   │
   └─ GET /api/admin/analytics/{overview,timeseries,breakdown,realtime}
          ▲ JWT
frontend /admin/analytics   (AdminShell → AdminAnalytics)
```

* The **measurement id** (`G-…`) is in `frontend/index.html` and is public by
  design. The **service-account key** that reads reports exists only as a path
  in the server's `.env`; it is never in the repo and never in the bundle.
* Endpoints are read-only and cached (60 s for the three report calls, 15 s
  for realtime) so the dashboard cannot become a GA4 quota problem.
* Configuration is a tri-state: `Enabled=false` or a missing key file returns
  **200 with `enabled:false`** (the UI shows a setup state); an actual GA4
  refusal returns **502 with `{success:false,message}`** (the UI shows Retry).
* The realtime schema is *not* the reporting schema — `pagePath`, `sessions`
  and `engagementRate` are all rejected there. The live panel is therefore
  country/device based; see `docs/DEPLOYMENT.md` §13.4 for the measured
  dimension/metric lists.

---

## 5. REPO 3 — `frontend`

### 5.1 One base URL, full stop

```ts
// src/services/apiClient.ts
const BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/+$/, '');
```

- Production builds leave `VITE_API_BASE_URL` unset, so every request goes to
  whatever origin served the page (Caddy routes `/api/*` to the backend).
  `frontend/.env.development` sets `http://localhost:5104` for `npm run dev`.

- No axios (deps: react, react-dom, react-router-dom), no `server.proxy`
  (`vite.config.ts:7-17`), no second `VITE_*` var.
- Exactly three raw `fetch` sites: `apiClient.ts:99` (everything),
  `documentService.ts:29` (file bytes), `adminService.ts:245` (script commands,
  deliberately bypasses `ApiError` so a 409 `busyScript` body survives).
- 20 s timeout merged with caller `AbortSignal` (`combineSignals`).

### 5.2 Routes → service → endpoint

| Route | Service / hook | .NET endpoint | Reads table(s) |
|---|---|---|---|
| `/` Dashboard | `usePlacementSummary` (60 s cache, fan-out pages) | `GET /api/placements/company-wise` | `jobs` + `job_placed_students` + `offers` |
| `/analytics` | `usePlacementSummary` + `fetchBranchStats` | `company-wise`, `branch-stats` | same |
| `/jobs` | `useJobs` | `GET /api/jobs` | `jobs` (+ children) |
| `/jobs/:jobId` | `useJobDetails` | `GET /api/jobs/{id}` | `jobs` + `jobeligibilities`, `jobhiringflows`, `jobdocuments`… |
| `/placements` | `useCompanyPlacements` + `BranchStats` | `company-wise`, `branch-stats`, dialog → `jobs/{id}/placed-students` | `job_placed_students` |
| `/email-notices` | `useEmailNotices` + `useEmailNoticeDetail` (per-id cache) | `GET /api/notices/email[/{id}]` | **`emails`** (Python's) |
| `/superset-notices` | `useSupersetNotices` | `GET /api/notices` | `notices` |
| `/admin` (own shell) | `useAdminOverview` + `useActivity` + `useScriptRunner` | `GET /api/admin/*`, six script commands | `admin_script_runs` etc. |
| `*` | — | — | — |

**Two envelope shapes** — don't confuse them:

```
public:   { status: boolean, Message: string, Data: { Items, TotalCount, … } }
admin:    { success: boolean, message: string, data?, output[], status, busyScript? }
```

### 5.3 Hook pattern (hand-rolled, no react-query)

```
state { data, initialLoading, refreshing, error }
  initialLoading = previous data === null   → skeleton
  refreshing     = previous data !== null   → subtle spinner
retryToken       → manual retry
abortRef         → AbortController cancelled on every param change / unmount
catch swallows AbortError, stale data stays visible
```

`useEmailNoticeDetail` keeps a per-id `Map` in a ref, so flipping between
notices never re-hits the API.

### 5.4 What is *not* there

- No WebSocket, no SSE, no `EventSource`, no visibility-based refetch.
- The Dashboard does **not** poll — it mounts, fetches (60 s module cache),
  and computes every KPI client-side in `summarize()`.
- The only loop in the whole app is `useScriptRunner`'s **1.5 s status poll**,
  armed *only* while an admin script is active (plus a one-shot boot probe to
  adopt a run started in another tab).
- Email star/archive triage is **session-local only** — nothing is persisted.

---

## 6. THE MAIN EVENT — an email from inbox to pixels

```
 ┌──────────────────────────── STAGE A · INGEST (automatic) ────────────────────────────┐
 │                                                                                      │
 │   Google Group mail (e.g. list:jaypeeengg2027.googlegroups.com)                      │
 │                     │                                                                │
 │                     │  every 60 s   UID SEARCH UNSEEN X-GM-RAW "list:…"             │
 │                     ▼◀─────────────  IMAP4_SSL + app password                        │
 │   ┌─────────────────────────────────────────────────────────────┐                    │
 │   │ ① scripts/watch_mail.py  (REPO 1 · long-running, lock held)│                    │
 │   │    discover → store(BODY.PEEK[]) → mark \Seen → poison      │                    │
 │   │         → process → status file                            │                    │
 │   └──────────────────────────┬──────────────────────────────────┘                    │
 │                              │ INSERT (idempotent on gmail_message_id)               │
 │                              ▼                                                        │
 │   ┌─────────────────────────────────────────────────────────────┐                    │
 │   │ PostgreSQL  ·  table `emails`  ·  status = PENDING          │                    │
 │   │   + email_attachments (text if xlsx/csv/txt… and ≤ 5 MiB)   │                    │
 │   └──────────────────────────┬──────────────────────────────────┘                    │
 └──────────────────────────────┼────────────────────────────────────────────────────────┘
                                │  \Seen set only AFTER the commit
                                ▼
 ┌──────────────────────────── STAGE B · UNDERSTAND (automatic) ────────────────────────┐
 │   ┌─────────────────────────────────────────────────────────────┐                    │
 │   │ ② process PENDING, oldest first                             │                    │
 │   │                                                             │                    │
 │   │  prepare_parts ── strip fwd/quoted history                  │                    │
 │   │  classify      ── OFFER | SHORTLIST | OPPORTUNITY | OTHER   │                    │
 │   │  extract       ── tables, students, dates, packages         │  ← REPO 1 legacy  │
 │   │                  `src/placement_pipeline` library           │    library         │
 │   │  taxonomy      ── 14-value spec mapping                     │                    │
 │   │  LLM?          ── only if final-selection candidate         │                    │
 │   │                  Gemini→Groq→DeepSeek, 15 keys, quota aware │                    │
 │   │  delete-then-rebuild this email's rows (idempotent)         │                    │
 │   └──────────────────────────┬──────────────────────────────────┘                    │
 │                              ▼                                                        │
 │     offers · offer_students · shortlist_events · shortlist_students                   │
 │     funnel_counts · opportunities · student_placement_events · companies             │
 │                              │                                                        │
 │     emails.status → PROCESSED | FAILED (retry_count++) | PENDING (LLM outage)        │
 └──────────────────────────────┼────────────────────────────────────────────────────────┘
                                │
          ════════ SHARED DATABASE. NO HTTP. ════════
                                │
 ┌──────────────────────────── STAGE C · SERVE (.NET, automatic per request) ───────────┐
 │                              ▼                                                        │
 │   fn_api_select_email_notices_v1  (SQL/migration_job_placed_students.sql:1122)       │
 │     FROM emails                                                                    │
 │      WHERE is_canonical AND dedup_of IS NULL                                        │
 │        AND classification NOT IN ('FINAL_SELECTION','IRRELEVANT')                   │
 │     + facets GROUP BY classification                                                │
 │                              │                                                        │
 │   ┌──────────────────────────▼──────────────────────────────────┐                    │
 │   │ REPO 2 · :5104 · NoticeController                           │                    │
 │   │   GET /api/notices/email?page&pageSize&search&type          │                    │
 │   │   GET /api/notices/email/{id}   ← body + shortlist students │                    │
 │   │   → { status, Message, Data:{ Items, TotalCount, Facets } } │                    │
 │   └──────────────────────────┬──────────────────────────────────┘                    │
 └──────────────────────────────┼────────────────────────────────────────────────────────┘
                                │  fetch — the app's ONLY base URL
                                ▼
 ┌──────────────────────────── STAGE D · PRESENT (React) ───────────────────────────────┐
 │   noticeService.ts:81/103  →  useEmailNotices / useEmailNoticeDetail                 │
 │   /email-notices  3-column master-detail workspace                                  │
 │     rail (classification facets) │ list (notice cards) │ reading pane                │
 │     selection lives in the URL as ?notice=<id>   (replace: true)                    │
 │     star / archive = session-local, nothing persisted                                │
 └──────────────────────────────────────────────────────────────────────────────────────┘
```

**That is the whole trip.** Note what is *absent* from it: the React app never
calls Python, and .NET never calls Python. The handoff is a Postgres function
reading a Postgres table.

---

## 7. The other two data sources

```
SOURCE ①  Gmail mailing lists ──automatic──► emails ──► /email-notices
                                                  └───► offers/shortlists (stage B)
SOURCE ②  SuperSet portal ─────MANUAL──────► jobs + notices + D:\JIITPlacementFiles
                                                  └───► /jobs, /superset-notices
SOURCE ③  join of ① × ② ─────MANUAL──────► job_placed_students
                                                  └───► /placements, Dashboard KPIs
```

`fn_api_select_company_placements_v1` (`SQL/migration_job_placed_students.sql:911`)
— the Dashboard/Placements feed — spells the dependency out:

```sql
-- row universe = jobs (SuperSet, manual)
SELECT COUNT(DISTINCT fn_norm_company_v1(company)) FROM jobs;
-- placed counts = job_placed_students (the manual join)
JOIN job_placed_students jps ON jps.job_id = jc.id;
-- role / CTC breakdown = Python's tables
JOIN offer_students os …  JOIN offers o …  JOIN companies c …
```

So the Placements page and the Dashboard **render** as soon as jobs are synced,
but placed-student counts and role/CTC breakdowns stay empty until an admin
clicks **Job ↔ student sync**.

---

## 8. Automatic vs manual — the definitive split

### Automatic (once the process is up)

| | |
|---|---|
| Mail discovery, fetch, MIME decode | every 60 s inside the watcher |
| Attachment text extraction | auto, for xlsx/xlsm/csv/txt/md/tsv/log ≤ 5 MiB |
| Dedup/cluster/revision linking | auto |
| Classification → 14-taxonomy | auto |
| LLM failover across 15 keys, quota cool-downs, circuit breakers | auto |
| Delete-then-rebuild row writes, per-email error isolation | auto |
| `\Seen` marking after commit (crash self-healing) | auto |
| Poison valve (retry ≥ 5 → FAILED) | auto |
| Requeue to `PENDING` when all LLM providers are down | auto |
| Every frontend request | automatic on demand |
| Admin script status poll | automatic 1.5 s **while a script is active** |

### Manual — a human has to act

| # | Task | How | Cost of forgetting |
|---|---|---|---|
| 1 | **Start the mail watcher** | backend spawns + supervises it (see `DEPLOYMENT.md` → *Restart supervision*); bare `python scripts/watch_mail.py` only if you run the pipeline without the .NET API | ⚠️ **mail stops being ingested** — only when the API's `imap` worker is stopped and `Automatic` is OFF |
| 2 | Start the ops API | `uvicorn app.main:app --port 8000` | ops endpoints unavailable (UI unaffected) |
| 3 | **Sync jobs from SuperSet** | Admin → `jobs_sync` | `/jobs` empty, `/jobs/:id` 404 |
| 4 | Start `.NET` workers (`imap`, `superset`, `matching`) | Admin → workers, or `desired_state=running` at API boot | see the note below the table |
| 5 | .NET's own Gmail mirror | Admin → `gmail_sync` | admin review queue stays stale (**UI unaffected**) |
| 6 | Provision LLM keys | 15 vars in `.env`, or `PLACEMENT_HYBRID_LLM=false` | process won't boot |
| 7 | DB migrations | `alembic upgrade head` | tables missing |
| 8 | Admin login | `POST /api/admin/login` (JWT, 8 h) | console locked |

> **Removed from this table — it is automatic:** joining jobs ↔ placed students
> (`offer_sync`). The `matching` worker runs it at startup and then every
> `Workers:MatchingIntervalMinutes` (production: **10 min**); the admin button
> only forces an immediate run. Evidence 2026-10-08: ten consecutive
> `offer_sync` rows, all `by=system (matching worker)`. So a new offer mail
> reaches the Dashboard's placed-student counts with no human step at all —
> watcher ingests → Python writes `offers`/`offer_students` → matching worker
> joins them to `jobs`.

### Current live state (measured 2026-10-03 17:52 UTC)

| Service | Port | State |
|---|---|---|
| PostgreSQL | 5432 | ✅ up (pid 9300) |
| .NET API | 5104 + 5000 | ✅ up (pid 32156) |
| Vite dev server | 5173 | ✅ up (pid 41712) |
| Python FastAPI | 8000 | ❌ down |
| **IMAP watcher** | — | ❌ **down** — status file still says `state:"running"` (pid 8624, 174 cycles) but **no Python process exists**; file is ~2 h 48 m stale |

---

## 9. Diagram — process & data ownership

```
                    ┌──────────────── MANUAL (admin console) ────────────────┐
                    │                                                        │
   SuperSet ────────┤ jobs_sync ─────────────► jobs                          │
  (portal HTTPS)    │                             jobeligibilities           │
                    │                             jobeligibilitycourses      │
                    │                             jobgenders · jobskills     │
                    │                             jobhiringflows             │
                    │                             jobdocuments ──► D:\ files │
                    │                             notices                    │
                    │                                                        │
   Gmail REST ──────┤ gmail_sync ─────────────► gmailmessages        ⚠ v2   │
  (OAuth, .NET)     │                             gmailattachments    ⚠ v2   │
                    │                             emailextractions    ⚠ v2   │
                    │                                                        │
                    │ offer_sync ────┐                                       │
                    └────────────────┼───────────────────────────────────────┘
                                     │  joins jobs × Python's offers
                                     ▼
   ┌─────────── AUTOMATIC (Python watcher, 60 s) ───────────┐      job_placed_students
   │  Gmail IMAP ──► emails ──► offers · offer_students     │            ▲
   │                         shortlist_* · funnel_counts    │            │
   │                         opportunities · companies      ├────────────┘
   │                         student_placement_events       │   (needs both
   └─────────────────────────────┬───────────────────────────┘    sources)
                                 │
                                 ▼
                    fn_api_select_*  (Postgres functions)
                                 │
                                 ▼
                    .NET :5104  ──►  React :5173

   ⚠ v2 = .NET's SECOND, independent mail path. The React UI never reads these
           tables — they feed the admin review queue only.
```

---

## 10. Traps, dual paths, and known gaps

1. **Two independent mail transports write the same domain.**
   Python = IMAP + app password → `emails` (**this is what the UI reads**).
   .NET = Gmail REST + OAuth2 → `gmailmessages` (**admin/review queue only**).
   They never talk; only the unique `gmail_message_id` index stops double
   inserts (`docs/mail_transport_migration.md:212`). Both require *their own*
   credentials to be provisioned.

2. **The Python FastAPI on `:8000` is invisible to the product.** No React and
   no C# file references it. It exists for ops: trigger sync, trigger
   processing, inspect messages.

3. **`GET /api/dashboard` is dead from the UI's perspective.** The Dashboard
   computes every KPI client-side from `company-wise` (`usePlacementSummary.ts:103`).

4. **The six `startX`/`deleteX` helpers in `adminService.ts:344-366,409` are
   unused exports** — everything goes through `COMMAND_FOR` + `runScript()`.

5. **Double-processing hazard, documented but unfixed.** The watcher lives
   outside the in-process `JobRunner` guard, so firing
   `POST /api/gmail/process-pending` while the watcher is mid-cycle can process
   an email twice. A `pg_try_advisory_lock` was considered and *not* added
   (`docs/mail_transport_migration.md:215-220`).

6. **OAuth callback port trap.** .NET's Gmail redirect is hard-coded to
   `http://localhost:5000/api/gmail/auth/callback` while the frontend targets
   `:5104` — both are bound in `launchSettings.json`, so it works, but it is a
   configuration landmine.

7. **`DataEntity`'s non-parameterized overload** interpolates values with only
   `'` → space sanitizing (`Models/App_Code/DataEntity.cs:43-44`) — legacy SQL
   injection surface on the older call sites.

8. **`CROSSCHECK.md` is stale in two places:** it references
   `app/gmail/auth.py` / `client.py` (deleted in the transport migration) and
   says "37 actions" (the live count is 39).

9. **Secrets:** `backend/appsettings.json` contains live credentials
   (SuperSet password, Gemini key, JWT secret, Postgres password) and is
   gitignored — the same is true of `services/placement_pipeline/.env` and the
   root `.env`. The Docker build context excludes all three (`.dockerignore`
   names them explicitly), so no image can carry them; inside a container the
   configuration comes from `appsettings.Production.json` (no secrets) plus
   environment variables.

---

## 11. Running it — the actual command list

**One command for everything (recommended, and what production uses):**

```bash
cp .env.example .env      # then edit — see docs/DEPLOYMENT.md §4
docker compose up -d --build
#   → http://localhost/          frontend
#   → http://localhost/api/...   API (same origin, via Caddy)
```

The backend image also carries the Python venv + pipeline
(`backend/Dockerfile`), so the IMAP worker starts with the backend —
`WorkerRuntimeHostedService` resumes each configured worker and
`watch_mail.py` holds a kernel single-instance lock. The optional
`pipeline` service (`docker compose --profile ops up -d pipeline`) reuses
the same image to serve the FastAPI ops API on the internal `:8000`.

**Local development, service by service:**

```bash
# ── database (once) ───────────────────────────────────────────
psql -U postgres -c 'CREATE DATABASE jiit_placement;'
#   …then either restore a full dump, or apply the bootstrap schema
#   backend/SQL/schema.sql (pg_dump --schema-only, 40 tables / 60 functions)
#   Order and details: docs/DEPLOYMENT.md §5

# ── the ingestion brain ───────────────────────────────────────
cd services/placement_pipeline
pip install -r requirements.txt && pip install -e .
#   .env needs: PLACEMENT_PG_PASSWORD, IMAP_EMAIL, IMAP_APP_PASSWORD,
#               GEMINI_API_KEY_1..6, GROQ_API_KEY_1..5, DEEPSEEK_API_KEY_1..4
#               (or PLACEMENT_HYBRID_LLM=false to run deterministic)
python scripts/watch_mail.py            # ← starts the automation
python scripts/watch_mail.py --once     # one cycle
python scripts/watch_mail.py --status   # read the status file
python scripts/watch_mail.py --stop     # graceful stop
python -m uvicorn app.main:app --reload --port 8000   # ops API (optional)

# ── the API ───────────────────────────────────────────────────
cd backend
dotnet run                              # http://localhost:5104  (+ :5000)

# ── the UI ────────────────────────────────────────────────────
cd frontend
npm install && npm run dev              # http://localhost:5173
#   frontend/.env.development sets VITE_API_BASE_URL=http://localhost:5104;
#   the production build resolves it to "" (same origin).

# ── then, once, in the admin console at /admin ────────────────
#   Workers → start / stop / run-now, toggle AUTOMATIC per worker:
#     mail_sync      → IMAP mailbox → parsed placement notices
#     jobs_sync      → SuperSet jobs + placed-student counts
#     gmail_sync     → .NET's own mailbox review queue
```

Day-2 operations (start/stop/restart/logs/update/backup/restore/health)
live in **`docs/DEPLOYMENT.md` §10** — do not improvise them from here.
