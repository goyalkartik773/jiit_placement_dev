# Data Flow & Architecture

**Verified 2026-11-12** from `docker-compose.yml`, `Caddyfile`, `deploy/deploy-remote.sh`, the live container inventory, and the source.

---

## 1. Runtime topology

Four containers on one Docker network (`jiit-placement_default`). Only Caddy publishes ports.

```mermaid
flowchart TB
    U["Browser / chatbot client"] -->|"HTTPS 443"| P["proxy — caddy:2-alpine"]
    P -->|"/api/*"| B["backend — .NET 10<br/>internal :5104"]
    P -->|"/*"| F["frontend — nginx<br/>static React SPA"]
    B -->|"SQL over compose network"| D[("db — PostgreSQL 18.6<br/>internal :5432, not published")]
    B -->|"spawns subprocess"| W["Python IMAP watcher<br/>/opt/venv/bin/python watch_mail.py"]
    W -->|"SQL (SQLAlchemy)"| D
    W -->|"IMAP over TLS"| G["5 Gmail source groups"]
    B -->|"HTTPS API"| S["Superset placement portal"]
    B -->|"HTTPS OAuth + Gmail API"| G
    B -->|"HTTPS GA4 Data API"| A["Google Analytics 4"]
    B -->|"HTTPS (optional)"| L["LLM provider<br/>Gemini-compatible endpoint"]
```

| Component | Image / runtime | Exposure | State |
|-----------|-----------------|----------|-------|
| `proxy` | `caddy:2-alpine` | host `:80`, `:443` | config + certs in volumes |
| `frontend` | nginx + built SPA | internal only | stateless |
| `backend` | .NET 10 (ASP.NET Core) + Python venv + pipeline source | internal `:5104` | in-memory run stores, caches |
| `db` | `postgres:18-alpine` | internal `:5432` | volume `pgdata` |

The backend image carries Python **inside itself** so it can spawn the watcher; there is no separate long-running pipeline container in the deployed stack.

### Volumes

| Volume | Mount | Contents |
|--------|-------|----------|
| `jiit-placement_pgdata` | `/var/lib/postgresql` | the entire database |
| `jiit-placement_documents` | job document root | downloaded brochures/PDFs |
| `jiit-placement_gmail_tokens` | token path | OAuth refresh token |
| `jiit-placement_caddy_data` | `/data` | TLS certificates |
| `jiit-placement_caddy_config` | `/config` | Caddy autosave |

---

## 2. Read path — a dashboard request

```mermaid
sequenceDiagram
    autonumber
    participant C as Browser
    participant P as Caddy
    participant A as ASP.NET controller
    participant E as DataEntity
    participant DB as PostgreSQL

    C->>P: GET /api/placements/company-wise?season=202627&page=1
    P->>A: proxy to backend :5104
    A->>A: validate season (400 before DB if invalid)
    A->>E: ExecuteDataTableFN("fn_api_select_company_placements_v1", 1, 20, "")
    E->>DB: SELECT * FROM fn_api_select_company_placements_v1($1,$2,$3)
    DB->>DB: joins companies / jobs / job_placed_students / offers
    DB-->>E: one text column (JSON)
    E-->>A: DataTable(1 row)
    A->>A: parse JSON, wrap { status, Message, Data }
    A-->>P: 200 application/json
    P-->>C: response
```

Every read follows this shape. There is no caching layer in the backend for placement data (only GA4 is cached in memory). Each request re-runs the SQL function.

**Anonymous vs admin:** the same path, with `[Authorize]` adding JWT validation before the action. JWT validation does not touch the database.

---

## 3. Write path — mail to placement

Two ingestion paths converge on the same database but different tables.

```mermaid
sequenceDiagram
    autonumber
    participant G as Gmail (5 groups)
    participant W as Python watcher
    participant DB as PostgreSQL
    participant M as Matching worker (.NET)
    participant U as Public UI

    G-->>W: UNSEEN messages (poll ~65 s)
    W->>W: parse + classify + extract + validate
    W->>DB: emails / email_attachments / companies
    W->>DB: offers / offer_students / opportunities
    W->>DB: shortlist_events / shortlist_students / student_placement_events
    Note over W,DB: every write is an upsert keyed on a Gmail id / uuid
    loop every 10 minutes
        M->>DB: SELECT fn_api_sync_offer_students_v2()
        DB->>DB: score candidates, keep one job per (company, student)
        DB->>DB: insert new mappings, update changed, delete stale
    end
    U->>DB: fn_api_select_company_placements_v1 / branch_stats / students
```

### Reconcile (the safety net)

```mermaid
flowchart LR
    A["watcher cycle counter"] -->|"every 10 cycles ≈ 11 min"| B["reconcile sweep"]
    B --> C["fetch missed/seen mail per source group"]
    C --> D{"deployed: 500 total cap<br/>first group wins"}
    D -->|"budget exhausted"| E["later groups skipped"]
    E --> F["missing placements"]
    F --> G["operational fix: scripts/missing_mail.py --fix"]
```

The per-group budget fix is **not deployed** (see `DOCUMENTATION_GAPS.md` and `SECURITY_AND_DATA_QUALITY.md`).

---

## 4. Write path — Superset catalogue

```mermaid
sequenceDiagram
    autonumber
    participant T as Superset worker (15 min)
    participant S as Superset API
    participant B as Backend
    participant DB as PostgreSQL
    participant FS as documents volume

    T->>S: login (configured credentials)
    T->>S: GET notices
    T->>DB: fn_api_post_notice_v001 (upsert by supersetidentifier)
    T->>S: GET jobs
    loop each job
        T->>DB: fn_api_post_job_v001 (upsert by supersetjobidentifier)
        T->>DB: fn_api_post_jobeligibility_v001
        T->>DB: fn_api_post_jobeligibilitycourse_v001
        T->>DB: fn_api_post_jobgender_v001
        T->>DB: fn_api_post_jobhiringflow_v001
        T->>DB: fn_api_post_jobskill_v001
        T->>S: download documents
        T->>FS: write file
        T->>DB: fn_api_post_jobdocument_v001
    end
```

Jobs are never deleted by the sync. Documents are downloaded by the backend, not the browser.

---

## 5. Admin operation path

```mermaid
sequenceDiagram
    autonumber
    participant A as Admin UI
    participant C as AdminController
    participant X as AdminSyncCoordinator
    participant R as AdminScriptRunner / DeleteScripts
    participant DB as PostgreSQL

    A->>C: POST /api/admin/jobs/sync (Bearer token)
    C->>X: TryBeginScript("jobs_sync")
    alt busy
        X-->>C: busy script name
        C-->>A: 409 Conflict
    else free
        C->>R: start run
        R->>DB: fn_api_script_run_begin_v1(...)
        R->>DB: fn_api_post_job_v001 / fn_api_post_notice_v001 ...
        R->>DB: fn_api_script_run_finish_v1(...)
        C-->>A: 202/200 with run id
    end
    A->>C: GET /api/admin/jobs/sync/status
    C-->>A: run snapshot (in-memory, DB fallback after restart)
```

The coordinator is a process-wide single-flight gate: one long-running script at a time. It is **in-memory**, so a restart forgets the lock (the DB run log remains).

---

## 6. Chatbot path — **not deployed at inspection**

> The chatbot sources are untracked in the working tree; this diagram is the implemented design, not a live path.

```mermaid
flowchart LR
    Q["POST /api/chat"] --> RL{"rate limit 30/min/IP"}
    RL -->|"over"| E429["429"]
    RL --> P["ChatbotQueryParser<br/>intent + filters"]
    P --> D["ChatbotDataAccess<br/>fn_api_select_* (public reads)"]
    D --> C["deterministic computation<br/>counts / eligibility / stats"]
    C --> G{"LLM configured?"}
    G -->|"no"| O["computed answer + sources + kind"]
    G -->|"yes"| F["LLM narrows filters or narrates"]
    F --> Guard["LlmOutputGuard<br/>number/company/source preserved?"]
    Guard -->|"yes"| O
    Guard -->|"no"| O
    O --> R["{ status, Message, Data: ChatAnswer }"]
```

The chatbot never writes and never reads admin/worker/credential data. Its permitted reads are enumerated in `ChatbotCapabilities.DataSources`.

---

## 7. Season routing (structural)

```mermaid
flowchart TB
    R["request with season"] --> V{"valid?"}
    V -->|"no"| E["400"]
    V -->|"202627 / blank"| L["public.fn_api_*"]
    V -->|"202526"| H["public.fn_api_hist_*"]
    L --> PL[("public")]
    H --> HL[("hist")]
    PL -. "no join / no union" .- HL
```

---

## 8. Deployment and scheduled jobs

```mermaid
flowchart LR
    Dev["git push origin production"] --> CI["GitHub Actions<br/>build + test + push images"]
    CI --> GH["ghcr.io images<br/>production-&lt;sha&gt;"]
    CI --> SSH["SSH deploy"]
    SSH --> DR["deploy/deploy-remote.sh"]
    DR --> Pull["docker compose pull"]
    DR --> Up["docker compose up -d"]
    DR --> Health["health check + .deployed-sha"]
    DR --> Prune["prune images older than 7 days<br/>+ df warning"]
```

| Schedule | Job |
|----------|-----|
| every 5 min | DuckDNS dynamic-DNS update |
| 02:15 UTC | database backup |
| every 15 min | Superset worker cycle |
| every 10 min | matching worker cycle |
| ~65 s | IMAP poll |
| ~11 min | IMAP reconcile sweep |
| on push to `production` | CI build + remote deploy |

---

## 9. Storage map

| Data | Where | Who writes | Who reads |
|------|-------|-----------|-----------|
| Placements, jobs, notices, events | PostgreSQL `public` | watcher, matching worker, Superset worker | API, chatbot |
| 2025-26 archive | PostgreSQL `hist` | historical importer | season-parameter endpoints |
| Job documents | `documents` volume | Superset worker | `JobController` stream |
| Gmail refresh token | `gmail_tokens` volume | OAuth callback | `GmailSyncService` |
| Worker logs | `admin_worker_logs` | worker supervisor | SSE / admin UI |
| Run history | `admin_script_runs` | admin scripts | admin UI |
| GA4 metrics | **not persisted** — memory cache 60 s / 15 s | `GaAnalyticsService` | analytics endpoints |
| Chatbot answers | not persisted | — | — |

---

## 10. Failure and degradation behaviour

| Failure | Effect | Recovery |
|---------|--------|----------|
| IMAP watcher crash | no new mail ingested | supervisor restarts with backoff; state `FAILED` → `STARTING` |
| Reconcile ack timeout | run reported failed, watcher keeps running | next cycle / manual `run-now` |
| Matching worker stops | mapping table freezes | supervisor restart; manual `run-now` |
| Superset unreachable | no new jobs/notices; existing rows untouched | next cycle |
| GA4 unreachable | analytics endpoint returns 502 | retry; failures not cached |
| LLM quota/timeout | chatbot returns computed answer | automatic |
| DB disk pressure | PostgreSQL refuses connections (`57P03`) | free space, restart db (see ops notes) |
| Backend restart | in-memory run locks and GA4 cache lost | DB run log is the fallback; caches rebuild |

---

## 11. What this architecture implies for answers

* There is **one** source of truth for placements: `job_placed_students`, rebuilt every 10 minutes. Any count is "as of the last sync".
* Mail ingestion and catalogue sync are **independent**; a placement can exist without a live job posting (the historical archive even has a dedicated "hired without posting" endpoint).
* The public API and the chatbot read the **same functions**, so their numbers agree by construction.
* Deleting mail does not delete placements; deleting jobs does; deleting an email would (cascade).
* Season data never mixes, so a "2025 vs 2026" comparison is a client-side union of two independent responses, not a SQL join.
