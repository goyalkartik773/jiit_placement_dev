# Production deployment — DuckDNS + HTTPS on EC2

This runbook takes the stack live at **`https://jiitplacements.duckdns.org`**
with **no purchased domain, no Cloudflare, no Kubernetes/RDS/CI-CD**.
Everything runs under one `docker compose` project on a single Ubuntu box, and
Caddy is the only process the internet can reach.

---

## 1. What runs where

| Service    | Image / build                        | Inside the network | Published |
|------------|--------------------------------------|--------------------|-----------|
| `proxy`    | `caddy:2-alpine`                     | —                  | **80, 443** |
| `frontend` | `frontend/Dockerfile` (node → nginx) | 80                 | —         |
| `backend`  | `backend/Dockerfile` (.NET + Python) | 5104               | —         |
| `pipeline` | same image as `backend` (`ops` profile) | 8000           | —         |
| `db`       | `postgres:18-alpine`                 | 5432               | —         |

Only the proxy is reachable from the internet. 5432, 8000 and 5104 never get a
host port, so exposing them is impossible rather than merely discouraged.

### DNS, HTTPS and ports

| Layer | How it is set up |
|---|---|
| **DNS** | DuckDNS A record `jiitplacements` → the instance's public IPv4. Free, no domain purchase. The DuckDNS token lives **only** in `~/duckdns/token` (`chmod 600`, outside the repository) — it is never committed, never in `.env`, never in a log line in this file. |
| **Certificate** | Caddy orders it itself (Let's Encrypt, HTTP-01 on port 80, ZeroSSL as fallback), keeps it in the `caddy_data` volume and renews it. No manual certificate, no self-signed certificate, no "skip TLS verify" anywhere. Re-issuance was proven by deleting the live certificate and letting Caddy obtain a new one with the redirect already active. |
| **HTTP** | Port 80 serves no content: it answers `308` for `jiitplacements.duckdns.org` and `301` for anything else (the raw IP included) — both to `https://jiitplacements.duckdns.org`, path and query preserved. |
| **Browser origin** | Exactly one origin. The SPA calls `/api/...` relative because production builds with `VITE_API_BASE_URL=""`, so there is no CORS and no backend address in the JavaScript bundle. |
| **Public ports** | `22` (SSH), `80`, `443`. Everything else times out. |

**Dynamic IP.** The public address is refreshed against DuckDNS every five
minutes by cron, so a change in the address cannot silently point the name at
the wrong box:

```cron
*/5 * * * * bash $HOME/duckdns/update.sh     # token in ~/duckdns/token, log in ~/duckdns/updater.log
```

If the instance is later given an **Elastic IP**, keep the job — it costs
nothing and simply re-asserts the same address. Changing the address at all
means re-pointing the A record before anything else; certificates follow the
name, not the IP, so they survive the change.

**Why Python lives inside the backend image:** the API supervises the watcher
and starts it as a child process
(`backend/Services/WorkerHosts/ImapWorkerHost.cs` → `ProcessStartInfo` with
`Workers:Imap:PythonExecutable` + `Workers:Imap:WorkingDirectory`). The
pipeline must exist in the same container as that `ProcessStartInfo`.

**Why the `pipeline` service is off by default:** the always-on IMAP watcher is
owned by the backend (Admin → Workers → Automatic), and `watch_mail.py` takes a
kernel-enforced single-instance lock. A second copy would only fight it. Use the
service for the ops API and one-off commands:

```bash
docker compose --profile ops up -d pipeline     # uvicorn app.main:app on :8000 (internal)
docker compose --profile ops run --rm pipeline python scripts/email_extraction_report.py --help
```

---

## 2. Server

* **AMI:** Ubuntu 24.04 LTS or newer, `t3.small` or bigger, ≥ 20 GB gp3.
  (The box this runbook was executed against runs **Ubuntu 26.04** on a
  `t3.small`: 2 GB RAM, 8 GB volume grown to 20 GB.)
* **Security group — inbound:** `22` (your IP), `80` and `443` (0.0.0.0/0).
  `80` must stay open — Caddy renews the certificate through it. **Never**
  open `5432`, `8000`, `5104`.
* **Security group — outbound:** all (Docker pulls and API calls need it).
* **Memory:** 2 GB is enough to *run* the stack but not enough to *build* it.
  On a 2 GB instance add swap first, or build the images elsewhere (§7):

```bash
sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile
sudo swapon /swapfile && echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

```bash
sudo apt-get update && sudo apt-get install -y ca-certificates curl git
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"     # then log out and back in
docker compose version              # must print a version
```

No Docker Compose plugin step is needed — `get.docker.com` installs it.

---

## 3. Get the code

The repository is **private**, so the box needs one of these. Pick one:

**a. Deploy key (recommended, one-time).** On the server
`ssh-keygen -t ed25519 -N '' -f ~/jiit_deploy`, then add `~/.jiit_deploy.pub`
on GitHub → repo → *Settings → Deploy keys* (read-only). Then:

```bash
git clone --branch production git@github.com:goyalkartik773/jiit_placement_dev.git jiit_placement_alerts
cd jiit_placement_alerts
```

**b. Ship a bundle (no GitHub access needed).** From the machine that has the
clone — this is what the first deployment used:

```powershell
# Windows
git bundle create repo.bundle --all
scp repo.bundle ubuntu@<EC2_PUBLIC_IP>:/tmp/
```

```bash
# server
cd /home/ubuntu && git clone -b main /tmp/repo.bundle jiit_placement_alerts
cd jiit_placement_alerts
git remote set-url origin https://github.com/goyalkartik773/jiit_placement_dev.git
```

A later update is the same idea: build a fresh bundle, `git fetch origin` from
it, or add the deploy key and use plain `git pull` (§9).

---

## 4. Configure

```bash
cp .env.example .env
chmod 600 .env
nano .env
```

`.env` is gitignored — it never goes to GitHub and never leaves the server.

**Must be filled in or the stack will not start:**

| Variable | Why |
|---|---|
| `POSTGRES_PASSWORD` | compose refuses to start without it (`:?` guard) |
| `ConnectionStrings__DefaultConnection` | the API's ADO connection (host `db`) |
| `PLACEMENT_PG_PASSWORD` | the pipeline's DSN |
| `Jwt__Secret` | signs admin sessions — `openssl rand -base64 48` |
| `Admin__Username` / `Admin__Password` | admin login — **the local credentials are not carried over automatically** |
| `SuperSet__*` | job sync; empty ⇒ that worker fails its runs |
| `IMAP_EMAIL` / `IMAP_APP_PASSWORD` | IMAP watcher; empty ⇒ it exits `4` |
| `PLACEMENT_HYBRID_LLM` + `GEMINI_API_KEY_*`/`GROQ_API_KEY_*`/`DEEPSEEK_API_KEY_*` | `true` (default) makes pipeline startup **fail fast** unless *every* key enumerated in `LLM_ACCOUNT_SPECS` exists (7 Gemini + 5 Groq + 4 DeepSeek). Set `PLACEMENT_HYBRID_LLM=false` for the deterministic fallback. |
| `IMAP_RECONCILE_INTERVAL_CYCLES` | optional; `10` (default) re-runs the bounded 500-message reconcile every ~11 min on the live watcher, `0` = start-up sweep only |
| `LLM_RETRY_MAX` / `LLM_RETRY_BACKOFF_SECONDS` / `LLM_PENDING_ALERT_MINUTES` | optional; `50` / `900` / `30` (defaults) bound and pace LLM retries — see `docs/ARCHITECTURE.md` §3.5 |
| `PLACEMENT_LLM_MODEL_GEMINI` | optional; overrides the Gemini model (default `gemini-2.5-flash`). Newer Gemini keys only serve current models. |
| `Gemini__ApiKey` | the API's own LLM calls |
| `GoogleGmail__*` | optional — see §7.3 |

Non-secret defaults live in `backend/appsettings.Production.json` and need no
action.

---

## 5. Database

Pick **one**. Never run both.

### 5a. Production keeps the existing data (recommended)

On the machine that holds the current database:

```bash
pg_dump -h localhost -U postgres -d jiit_placement --no-owner --no-privileges \
  -f jiit_placement_full.sql
```

Copy it over and load it into the **empty** container:

```bash
scp jiit_placement_full.sql ubuntu@<EC2_PUBLIC_IP>:~/

cd jiit_placement_alerts
docker compose up -d db
docker compose exec -T db psql -v ON_ERROR_STOP=1 -U postgres -d jiit_placement \
  < ~/jiit_placement_full.sql
```

Verify before going further:

```bash
docker compose exec db psql -U postgres -d jiit_placement -c "
  select (select count(*) from jobs)          as jobs,
         (select count(*) from notices)        as notices,
         (select count(*) from companies)      as companies,
         (select count(*) from emails)         as emails,
         (select count(*) from job_placed_students) as placed,
         (select count(*) from jobdocuments)   as docs;"

docker compose exec db psql -U postgres -d jiit_placement -c "\df"     # functions present
docker compose exec db psql -U postgres -d jiit_placement -c "\dt public.*"
```

Reference numbers from the source database at the time of writing:
`jobs 109 · notices 72 · companies 121 · emails 612 · job_placed_students 423 ·
jobdocuments 87`.

The original local database is untouched by all of this — nothing here writes
to it.

### 5b. Production starts empty

```bash
docker compose up -d db
docker compose exec -T db psql -v ON_ERROR_STOP=1 -U postgres -d jiit_placement \
  < backend/SQL/schema.sql
```

`backend/SQL/schema.sql` is a `pg_dump --schema-only` of the live database, so
an empty start has exactly the schema the application expects. It contains 30
`public` tables (what the app uses), the 10-table legacy `app_test` schema, 60
functions, and `CREATE EXTENSION pg_trgm` — the extension supplies the other 31
`public` functions you will see in `pg_proc`, so a count of 60 in the file vs 91
in a live database is expected, not a gap.

---

## 6. Documents

Documents are runtime data. They are never in git and never in an image —
they live in the compose `documents` volume mounted at
`/var/lib/jiit/documents` (`FileStorage__RootPath`).

```bash
# from the machine that holds them
scp -r "D:/JIITPlacementFiles/Jobs" ubuntu@<EC2_PUBLIC_IP>:/tmp/Jobs

# on the server, into the volume
docker compose up -d backend
docker compose cp /tmp/Jobs backend:/var/lib/jiit/DocumentsTmp
docker compose exec backend sh -c 'cp -a /var/lib/jiit/DocumentsTmp/. /var/lib/jiit/documents/ && rm -rf /var/lib/jiit/DocumentsTmp'
```

Then confirm:

```bash
docker compose exec backend sh -c 'find /var/lib/jiit/documents -type f | wc -l'
```

87 `jobdocuments` rows were present against 86 files on disk — check whether
the odd row out is an orphan before treating a mismatch as a failure.

**Downloads go through the API**, so verify in the UI (§8), not just with
`find`.

---

## 7. Build and start

```bash
docker compose up -d --build
docker compose ps
```

Expected: `proxy` running on `0.0.0.0:80->80/tcp`, everything else `running`
with no published port. `db` reports `healthy` before `backend` starts.

### 7.0 When the box cannot build (what was actually used the first time)

An 8 GB volume and 2 GB of RAM cannot hold a Node + .NET build. Compose only
builds an image that is missing, so build on your machine and ship the images —
the two base images (`caddy`, `postgres`) are pulled by the server as usual:

```powershell
# Windows, from the repo root
docker compose build frontend backend
cmd /c "docker save jiit-placement-backend jiit-placement-frontend | ssh -i <key> ubuntu@<EC2_PUBLIC_IP> docker load"
```

```bash
# server — no --build, the images already exist
docker compose up -d
```

Same flow for an update: rebuild locally, ship the changed image, then
`docker compose up -d` (compose recreates only the containers whose image
moved). This was used for the `robots.txt` fix on 2026-10-06: 75 MB shipped,
frontend container recreated, `/robots.txt` verified on the public IP.

### 7.1 Watch it come up

```bash
docker compose logs -f backend        # API boot, worker resume
docker compose logs -f proxy
docker compose logs -f pipeline       # only when the ops profile is on
```

### 7.2 Turn the workers on

Admin → Workers → start `imap` / `superset` / `matching`, then switch each to
**Automatic** so `WorkerSupervisor` resumes them after every restart. That state
is stored in the database, so it survives `docker compose down`.

### 7.3 Gmail OAuth (optional, local only)

Google accepts only a **loopback** callback, so authorization cannot happen
against the EC2 IP. Do it once against a local run:

1. locally: `GET http://localhost:5104/api/gmail/auth` → consent → token written.
2. copy the token into the volume:
   ```bash
   docker compose cp token.json backend:/app/gmail/token.json
   ```
3. `GoogleGmail__TokenFilePath=/app/gmail/token.json` is already the default in
   `.env.example`.

The IMAP watcher does not need this at all — it uses an app password.

---

## 8. Verification checklist

Open `https://jiitplacements.duckdns.org` and walk all of it:

- [x] login works, and a wrong password is rejected
- [x] dashboard loads
- [x] jobs list, search, filters, pagination
- [x] companies pages
- [x] placements (students, company-wise, branch stats)
- [x] notices (email + superset)
- [x] a document download returns the real file
- [x] admin → workers: statuses are live (run now / log stream still manual)
- [x] SuperSet sync completes; job matching completes
- [x] page refresh works on a deep route (e.g. hard reload `/placements`)
- [x] API error and loading states render (stop `backend` briefly and retry)
- [ ] mobile width — only the `viewport` meta and responsive CSS were checked;
      no device emulation was available to the tester
- [x] view source: **no `localhost`, no `http://<ip>:5104`, no internal UUID** in
      the rendered UI
- [x] `docker compose ps` → only `proxy` publishes a port
- [x] `ss -tlnp | grep -E ':(5432|8000|5104)'` → nothing listening publicly
      (host listens on `22`, `80`, `443` and the local resolver only)
- [x] `http://jiitplacements.duckdns.org/...` → `308`/`301` with `Location:
      https://jiitplacements.duckdns.org/...` and path + query preserved
- [x] `https://jiitplacements.duckdns.org` → certificate chain trusted
      (ISRG Root X2), TLS 1.3, no browser warning
- [x] port scan from outside: `22`, `80`, `443` open; `2019`, `5104`, `5432`,
      `8000`, `5173`, `8443` filtered

> **Status: executed against `http://<EC2_PUBLIC_IP>` on 2026-10-06, and the
> whole checklist re-run against `https://jiitplacements.duckdns.org` later the
> same day after the switch to DuckDNS + HTTPS.**
>
> *An 11-check script passed on the public origin* — SPA load, deep-route
> refresh, hashed asset with no dev API origin, `/api/jobs`, `/api/notices`,
> admin login JWT, worker states, a real document download (200,
> `application/pdf`, 367 737 bytes), only the proxy publishing, `/admin`
> refresh, and `index.html` free of `localhost` / `127.0.0.1` / `:5104` /
> `:8000` / `development` / `sourceMappingURL`.
>
> *The browser walk-through* covered: dashboard live figures (423 placed, 46
> companies), jobs list (110 jobs) with search (`Infosys` → 2), the Location
> filter (20 rows → 5 → back to 20) and pagination, a job detail page with its
> Documents panel and a click-through download (fetch returned 200 in 1.3 s),
> hard reload on that deep route, company-wise placements (95 companies, 423
> records, 46 with placements), student search, email notices (507, with
> category chips), superset notices (75 — matches the database), analytics
> (346 of 1 322 placed, 26.17 %), and the admin console after a real sign-in
> (3 services healthy, heartbeats seconds old).
>
> *The pipeline is genuinely live, not just deployed:* the first sync on the
> box moved the counters from the restored dump — jobs 109 → 110, notices
> 72 → 75, companies 121 → 122, emails 612 → 615, placed students 423 → 424,
> documents 87 → 88. Backend log: `Admin sync finished - Jobs: 156 fetched,
> 0 ins, 156 upd, 0 fail | Docs: 88 found, 87 dl, 1 fail | Duration: 61.4s`;
> the matching worker last succeeded at 08:42 UTC; the IMAP watcher reconciled
> the mailbox with `mailbox_failed: 0` and `error: null`. Since cutover there
> are **no `ERROR` rows** in `admin_worker_logs` — only benign
> "matching pass skipped — sync is running" warnings.
>
> *Failure behaviour* was exercised rather than assumed: with `backend`
> stopped, `/jobs` rendered its loading state and then
> `Could not load jobs — Request failed (502 Bad Gateway)` with a **Try again**
> button; after `docker compose start backend`, clicking it repopulated the
> table without a page reload. A wrong password on the public origin returns
> `401 {"success":false,"message":"Invalid credentials"}`.
>
> *Lighthouse on `/`*: accessibility **1.00**, best practices **1.00**, SEO
> **1.00**, no failed audits (an earlier run on `/admin` scored SEO 0.80
> because `/robots.txt` was missing — `frontend/public/robots.txt` was added,
> the frontend image rebuilt and shipped, and the file now served correctly).
>
> *The HTTPS run* passed the same 11-check script on the secure origin — SPA,
> deep-route refresh, bundle, `/api/jobs`, `/api/notices`, admin JWT, the three
> workers `RUNNING`, a real PDF download, only the proxy publishing, `/admin`
> refresh, clean `index.html`. Browser walk-through over TLS: dashboard (424
> placed / 47 companies), jobs (110, filters populated), job detail
> (`Pod.ai · ₹9.08 LPA` with its Documents panel and **Download**), company
> detail `/placements/Pod.ai`, placements, students, email notices, superset
> notices, analytics, `/admin` sign-in — all rendered with no error state.
> Redirects were checked from the outside: `http://` on the name → `308`, on
> the raw IP → `301`, both landing on `https://…` with the path and query intact
> (`/admin` → `200`, `/api/jobs` → `200`). The certificate was then **re-issued
> on purpose** — the live certificate was deleted from the `caddy_data` volume
> and Caddy obtained a fresh one in under a second with the redirect already
> active, which is the only real proof that automatic renewal will hold.
>
> Still unverified: **mobile width** (no device emulation available) and the
> admin *Run now* / log-stream buttons.

---

## 9. Day-2 operations

| Task | Command |
|---|---|
| Start | `docker compose up -d` |
| Stop | `docker compose down` (keeps volumes = data survives) |
| Restart one service | `docker compose restart backend` |
| Logs | `docker compose logs -f --tail=200 backend` |
| Rebuild after a code change | `git pull && docker compose up -d --build` |
| Rebuild only the SPA | `docker compose build frontend && docker compose up -d frontend` |
| Shell into a container | `docker compose exec backend bash` |
| One-off pipeline command | `docker compose --profile ops run --rm pipeline python scripts/<name>.py` |
| Stop everything **and** delete data | `docker compose down -v` ← destructive |
| Container health | `docker compose ps` (status + healthcheck), `docker inspect -f '{{.State.Health.Status}}' <container>` |
| Disk left | `df -h`; Docker space: `docker system df` |
| Certificate status | `docker compose logs --since 24h proxy \| grep -i certificate` |
| Reload the proxy after a `Caddyfile` change | `docker compose restart proxy` (the admin API is off, so `caddy reload` is not available) |
| DuckDNS updater now | `bash $HOME/duckdns/update.sh && tail -2 ~/duckdns/updater.log` (expected answer: `ok`) |
| Is the name still pointing here? | `dig +short jiitplacements.duckdns.org` — must print the instance's public IPv4 |

Production is deployed by GitHub Actions: push the `production` branch and the
workflow validates, builds the images, publishes them to GHCR and redeploys
this box — see **§12**. On a box with enough RAM the flow would be `git pull &&
docker compose up -d --build`; this instance (2 GB RAM) never builds, the
images are built on the runner — see §7.0 for the manual equivalent.

### An email that never showed up (IMAP)

The watcher's normal cycle is deliberately **UNSEEN-only**
(`UID SEARCH UNSEEN X-GM-RAW "list:<group>"`, one cycle per ~60 s). A group mail
that some other client marks read *before* the next cycle — or that a long-lived
IMAP session stops reporting — is skipped: the cycle keeps logging `found=0`
while a fresh connection does find it. Nothing is lost from the mailbox, the row
just never gets written.

```bash
# both scripts live in services/placement_pipeline/scripts/; on an already-built
# box copy them into the running container first:
docker compose cp services/placement_pipeline/scripts/missing_mail.py backend:/opt/pipeline/scripts/

docker compose exec backend sh -c 'cd /opt/pipeline && python scripts/missing_mail.py 06-Oct-2026'          # report  (DD-Mon-YYYY)
docker compose exec backend sh -c 'cd /opt/pipeline && python scripts/missing_mail.py 06-Oct-2026 --fix'      # clear \Seen on the skipped uids
docker compose exec backend sh -c 'cd /opt/pipeline && python scripts/discover_probe.py'                      # what the watcher's own discovery path sees
```

If `--fix` is still not picked up (stale session), restart **only** the watcher
— supervision relaunches it within a few seconds (5 s child-exit backstop, or
at most one 15 s watchdog tick) and the startup `reconcile()` sweep
re-reads the newest 500 group messages per list *regardless* of `\Seen`:

```bash
docker compose exec backend python -c "import json;print(json.load(open('/opt/pipeline/.imap_watcher_status.json'))['pid'])"
docker compose exec backend kill -TERM <pid>
```

Confirm in `admin_worker_logs`: `watcher.started` → `reconcile` (new_messages ≥ 1)
→ `process.email`, and the row in `emails` reads `processing_status = PROCESSED`.
Verified end-to-end on 2026-10-06 (mail ingested in 10 s, `offers` /
`offer_students` / `job_placed_students` written, visible in
`/api/placements/company-wise`).

**The manual step is now automated.** The watcher re-runs that same bounded
sweep on a *live* process every `IMAP_RECONCILE_INTERVAL_CYCLES` normal cycles
(default `10` ≈ 11 minutes at a 60 s poll), so already-`\Seen` or late mail is
picked up without restarting anything (`watcher.reconcile_due` →
`watcher.reconcile` in the log). Set `IMAP_RECONCILE_INTERVAL_CYCLES=0` to
restore start-up-only sweeps. The scripts above remain useful for a
date-scoped report of what the mailbox has that the database does not.

### Restart supervision

Three independent layers keep the watcher alive. They act in this order:

1. **Child-exit backstop — reacts immediately.** `ImapWorkerHost.ScheduleRestart`
   fires the moment the child actually exits, instead of waiting for the next
   watchdog tick: exponential backoff 5 s → 300 s, reset after a run that
   lasted ≥ 5 minutes, never gives up, logged as `watcher_exited` →
   `watcher_restarting` → `starting` → `watcher_recovered`.
2. **Watchdog tick — the pre-existing supervisor.**
   `WorkerSupervisor.HeartbeatTickAsync` runs every `Workers:HeartbeatSeconds`
   (production: **15 s**, floor 5 s) and, when `Automatic` is ON and nothing
   owns the worker, `AttemptRecoveryAsync` relaunches it and logs
   `recover` → `starting`. It is a **rate limit, not a dead end**: at most
   `MaxRecoveries` (5) starts per `RecoveryWindow` (10 min); exceeding it
   marks the worker `Degraded`, and because the window slides *and* a live
   worker clears its own budget on the next tick, it resumes by itself.
3. **Container (`restart: unless-stopped`)** — for the case where the whole
   API process dies.

The two in-process layers are **mutually exclusive**: both go through an
ownership flag (`CompareExchange` on `_owned`), so whichever gets there first
spawns the child and the other stands down without logging. Two deliberate
`kill -9` of the watcher on **2026-10-08 (UTC)** exercised both branches:

```
# watchdog won (next tick happened to be 0.8 s away)
04:42:00.521 ERROR watcher_exited   code 137
04:42:01.316 WARN  recover          Automatic recovery attempt 1/5 for IMAP WATCHER
04:42:02.880 INFO  watcher.started  pid=879

# backstop won (next tick was > 5 s away)
04:51:01.433 ERROR watcher_exited      code 137
04:51:06.438 WARN  watcher_restarting  restarting it 5s later (attempt 1)
04:51:07.097 INFO  watcher.started     pid=944
04:51:26.451 INFO  watcher_recovered   The watcher is running again — polling resumed
```

Every unexpected exit is retried — **including** exit `4` (IMAP auth failed)
and exit `3` (another instance holds the lock). Refusing to restart on a
credential error would recreate the failure this supervision exists to
prevent: a watcher that stays dead until a human notices. The cost of being
wrong is bounded and visible instead — layer 1 caps at 5 starts/10 min, layer
2 at one `watcher_exited` + `watcher_restarting` pair per 5 minutes — and both
stop by themselves as soon as the cause heals (or as soon as the container
restarts with a corrected `.env`; the child inherits the API's environment, so
editing `.env` alone does not reach a running watcher). Only an
operator-requested stop is not restarted.

---

### A congratulations mail shows as "Unclassified" and produced no offers

**Symptom.** A mail whose body is plainly an offer — *"!!! Congratulations !!!, the
following students of the 2027 batch have been offered by …"* — sits in **Email
Notices** with the label *Unclassified*, and the company's placed-student count
never grows even though the students are named right there in the body.

**Why.** For a final-selection candidate the hybrid layer asks the LLM, and the
deterministic parse has usually already got it right:

```
det:category=FINAL_SELECTION   det:offer_rows=2   det:normalized=OFFERED:2
llm:email_type=NOT_FINAL_SELECTION          <-- the model's verdict
llm:overrides_deterministic=suppresses_offers
written:offers=0
```

When the model answers `NOT_FINAL_SELECTION` it wins: the row is downgraded to
`UNKNOWN`, and **no** offer, no `offer_students` row and no timeline event is
written. That override is deliberate and must stay — it is exactly what stops
the LTIMindtree *"4 offers **withdrawn**"* mail (2026-06-17) and the HackWithInfy
results table whose 232 rows are mostly `REJECTED` from becoming false
"placed" records. Removing it reopens the bug Phase 0 found.

**Diagnose.**

```bash
docker compose exec -T db psql -U postgres -d jiit_placement -tAc \
  "select classification_signals from emails where id='<id>';"
```

`llm:overrides_deterministic=suppresses_offers` confirms this is what happened.
Then check what the model says *now* — the model in use is
`PLACEMENT_LLM_MODEL_GEMINI`. The 2026-10-06 Magicpin mail was a false negative
on the old default (`gemini-2.5-flash`); the identical body answered
`FINAL_SELECTION` **3 times out of 3** on `gemini-3.8-flash`. A stale or
wrongly-defaulted model is the usual root cause, not the classification code.

**Fix — requeue, never hand-insert.** `_extract_and_store` is idempotent: it
deletes that email's derived rows and rebuilds them, so reprocessing converges
instead of duplicating.

```bash
docker compose exec -T db psql -U postgres -d jiit_placement -c \
  "update emails set processing_status = 'PENDING', error_message = NULL,
          retry_count = 0, updated_at = now()
    where id = '<id>' and processing_status = 'PROCESSED';"
```

The next watcher cycle reclassifies it and writes the offer + students; the
matching worker copies them into `job_placed_students` within ≤ 10 min. You do
**not** need to press `offer_sync`. Do not `INSERT` into `offer_students` or
`job_placed_students` by hand — the next reprocess or sync would quietly
overwrite whatever you wrote.

**Related, and not a bug:** hackathon-winner mails (HCLTech AMPlified, Hyperdart
HyperSprint) also arrive here. They are genuinely not placements, so `UNKNOWN`
is the right *record* even though the *label* reads oddly; they are the
remaining `congratulation` rows in `UNKNOWN` and can be left alone.

---

## 10. Backup

Everything that matters is in exactly two places: the `pgdata` volume and the
`documents` volume.

### PostgreSQL

```bash
STAMP=$(date +%Y%m%d-%H%M%S)
mkdir -p ~/backups
docker compose exec -T db pg_dump -U postgres -d jiit_placement --no-owner \
  > ~/backups/jiit_placement-$STAMP.sql
gzip ~/backups/jiit_placement-$STAMP.sql
ls -lh ~/backups/
```

Nightly with cron — installed with `crontab -e` (or by piping the line in):

```cron
15 2 * * * cd /home/ubuntu/jiit_placement_alerts && mkdir -p $HOME/backups && STAMP=$(date +\%Y\%m\%d-\%H\%M\%S) && docker compose exec -T db pg_dump -U postgres -d jiit_placement --no-owner --no-privileges | gzip > $HOME/backups/jiit_placement-$STAMP.sql.gz 2>> $HOME/backups/backup.log
```

Check it with `crontab -l`. The `%` in `date` must stay escaped (`\%`) — cron
treats an unescaped `%` as "run as a command via stdin".

### Restore (the half that actually proves the backup)

```bash
docker compose down
docker volume rm jiit-placement_pgdata          # name: <project>_pgdata
docker compose up -d db
docker compose exec -T db psql -v ON_ERROR_STOP=1 -U postgres -d jiit_placement \
  < ~/backups/jiit_placement-<STAMP>.sql.gz     # gunzip first if you pipe it
docker compose up -d
```

> **Status: tested on the server, 2026-10-06.** The same procedure was run on
> the EC2 box against the production database: `pg_dump` produced 155 MB
> (22 MB gzipped), it restored with `ON_ERROR_STOP=1` and exit code 0 into a
> scratch `jiit_restore_test`, and a **table-by-table row-count comparison
> came back identical — 30 tables, 184 162 rows, zero differences**. The
> scratch database was then dropped. The documents tarball came out at 50 MB
> with all **86 files** inside. Total `~/backups/` footprint: 71 MB; the box
> had 13 GB free afterwards.
>
> The nightly cron line above is **installed** and proven to execute: a
> one-shot probe entry fired at `07:25:01` (verified in
> `~/backups/cron_probe.log`) and was then removed, leaving only the 02:15
> backup job. The first *real* nightly dump is due at 02:15 UTC — check
> `~/backups/` and `~/backups/backup.log` tomorrow morning before calling the
> schedule proven.
>
> An earlier run of the same test on the local machine gave the same shape of
> result (154.1 MB dump, exit 0, 30 tables identical except two
> `admin_worker_logs` rows written while the test ran).

### Documents

```bash
docker run --rm -v jiit-placement_documents:/docs -v "$HOME/backups":/out alpine \
  tar czf /out/documents-$(date +%Y%m%d).tar.gz -C /docs .
```

Copy `~/backups/` somewhere off the box (S3, another machine). A backup that
only exists on the server that already failed is not a backup.

---

## 11. Known limitations (deliberate, this phase)

1. **HTTPS is live** — `https://jiitplacements.duckdns.org` with a Let's
   Encrypt certificate Caddy obtained and renews by itself, and port 80 only
   redirects. *(Closed on 2026-10-06; this was previously the biggest open
   risk.)* One follow-up: the stack ran plain-HTTP for a while, so **rotate the
   admin password** before treating any pre-HTTPS traffic as private.
2. **No CI/CD.** On a box that can build: `git pull && docker compose up -d
   --build`. On this instance (2 GB RAM, 20 GB disk) use the ship-images path
   in §7.0 instead — that is how the first deployment and the `robots.txt`
   fix were done.
3. **The nightly backup schedule is young.** The cron line is installed and a
   one-shot probe proved cron runs this user's jobs, but the first *real*
   dump lands at 02:15 UTC — check `~/backups/` in the morning before
   trusting it. Copying backups off the box is still manual (§10).
4. **Gmail OAuth is local-only** (§7.3). IMAP is unaffected.
5. **CORS is unused** in production (same origin). `Cors__AllowedOrigins` is
   set to `https://jiitplacements.duckdns.org` so the API never falls back to
   the localhost dev origins in `Program.cs`; only change it if the SPA is ever
   served from a second origin.
6. **Mobile width was not verified.** No device emulation was available during
   testing; only the `viewport` meta tag and responsive CSS were confirmed.
   Check it on a phone before announcing the URL.
7. **Startup prints `libgssapi_krb5.so.2: cannot open shared object file`.**
   The backend image does not ship the Kerberos library some .NET auth probe
   looks for. It appears once per boot, before the worker supervisor resumes
   `imap` / `superset` / `matching`, and has no effect — all three workers run
   and IMAP authenticates (mailbox reconciled 500 messages, 0 failures).
   Adding `libgssapi-krb5-2` to `backend/Dockerfile` would silence it.
8. **One upstream document 404s.** SuperSet no longer serves
   `Software Developer(Fresher-2027 Batch)-12 Months.pdf`, so each sync logs
   `87 downloaded, 1 failed`. That is a portal-side problem; the other 87
   documents download and open normally.
9. **It was not confirmed whether the public IPv4 is an Elastic IP.** That
   needs the AWS console (EC2 → Elastic IPs), which this deployment has no
   credentials for. Until it is checked, treat the address as dynamic and rely
   on the 5-minute DuckDNS updater in §1 — if the address ever changes, the
   name follows it and no certificate has to be re-issued.

---

## 12. Production deployment with GitHub Actions

### 12.1 What fires a deploy

| Trigger | Workflow | Deploys? |
|---|---|---|
| `git push origin production` | `.github/workflows/production-deploy.yml` | **yes** |
| Manual run (Actions → *Run workflow*) | same file, `workflow_dispatch` | **yes** |
| Pull request, any branch | `.github/workflows/validate.yml` | never — build/test only |
| Push to `main` | `.github/workflows/validate.yml` | never — build/test only |
| `develop`, `feature/*` | — | nothing runs |

`main` stays the working branch. Publishing is
`git push origin main:production` — that push is the deploy signal.

Both workflows run with `permissions: contents: read` (the deploy workflow adds
`packages: write` so it can publish images). Nothing else is granted.

### 12.2 The pipeline

```
git push origin production
        |
        v
  1. validate   docker compose config --quiet · docker build --check (both
                Dockerfiles) · npm ci && npm run build (tsc --noEmit is the
                lint) · dotnet build -c Release · pytest against a throw-away
                PostgreSQL 18 service (backend/SQL/schema.sql +
                migration_job_placed_students.sql loaded first;
                test_golden_dataset.py excluded, it needs the production
                corpus in public.emails)
                -> any failure stops everything, nothing is deployed
        |
        v
  2. build      docker compose build frontend backend   (the repo's own
                compose file, so VITE_API_BASE_URL="" and every build arg
                live in exactly one place)
                tag + push to GHCR:
                  ghcr.io/<owner>/<repo>/jiit-placement-backend:production-<git sha>
                  ghcr.io/<owner>/<repo>/jiit-placement-backend:production-latest
                  (frontend likewise)
        |
        v
  3. deploy     SSH -> bash deploy/deploy-remote.sh
                fetch the exact commit, pull the exact images,
                `docker compose up -d --no-build backend frontend proxy`,
                health-check, roll back on failure
        |
        v
  LIVE PRODUCTION
```

The EC2 box **never builds** — it only pulls (2 GB RAM, §7.0).

### 12.3 GitHub secrets

Settings → Secrets and variables → Actions. Names only are documented here;
never commit a value.

| Secret | Required | Used for |
|---|---|---|
| `EC2_HOST` | yes | the box's public IPv4 / DNS name |
| `EC2_USER` | yes | SSH user (`ubuntu`) |
| `EC2_SSH_PRIVATE_KEY` | yes | private key content, `-----BEGIN ... OPENSSH PRIVATE KEY-----` through `-----END ...-----`, pasted as-is |
| `GHCR_USERNAME` | only if the packages are private | `docker login ghcr.io` on the box |
| `GHCR_TOKEN` | only if the packages are private | a PAT with `read:packages` |

Set them from a shell that has the `gh` CLI authenticated as a repository
administrator:

```bash
gh secret set EC2_HOST            -R <owner>/<repo> --body '203.0.113.10'
gh secret set EC2_USER            -R <owner>/<repo> --body 'ubuntu'
gh secret set EC2_SSH_PRIVATE_KEY -R <owner>/<repo> < ~/downloads/jiit_placements.pem
# Optional, only for a private GHCR package:
gh secret set GHCR_USERNAME       -R <owner>/<repo> --body '<github user>'
gh secret set GHCR_TOKEN          -R <owner>/<repo> < ~/ghcr-token.txt
```

If the three `EC2_*` secrets are missing the deploy job fails immediately with
a `Missing GitHub Actions secrets: ...` annotation and **the box is never
contacted**.

The runner receives **no application secrets**: `.env` stays on the box, the
job environment carries only the image references, the commit SHA and the SSH
transport credentials. Workflow logs never print `.env` or the SSH key.

### 12.4 EC2 prerequisites

* Port **22** open in the security group (for GitHub's runner IPs, or
  `0.0.0.0/0` as it is today), key auth only, password auth disabled.
* The key pair behind `EC2_SSH_PRIVATE_KEY` is in
  `~ubuntu/.ssh/authorized_keys`.
* Docker Engine + the compose plugin (already installed; compose v5.x).
* The application directory with a filled-in `.env`
  (`/home/ubuntu/jiit_placement_alerts`, §4).
* Outbound **443** to `github.com` (source fetch) and `ghcr.io` (image pull).
* The repository is readable anonymously over HTTPS — the deploy script does
  `git fetch https://github.com/<owner>/<repo>.git <sha>`; no GitHub
  credentials are stored on the box.

### 12.5 GHCR

* Images are pushed with the workflow's own `GITHUB_TOKEN`
  (`permissions: packages: write`) — no PAT is needed to *publish*.
* Tags: `production-<full git sha>` (immutable, what production runs) and
  `production-latest` (convenience). Production never runs `latest` alone.
* A package created for a **private** repository starts private → EC2 then
  needs `GHCR_TOKEN`, or make the package public (Package settings →
  Change visibility). The repo itself is public and the images contain no
  secrets: `.env` is never copied into an image.
* The deploy script fails with an explicit message if the pull is refused —
  the running containers are untouched in that case.

### 12.6 What the remote script does (and refuses to do)

`deploy/deploy-remote.sh`, run over SSH, in order:

1. `git fetch` + `git reset --hard <sha>` so `docker-compose.yml` and
   `Caddyfile` on the box are exactly that commit.
2. `docker pull` the two `production-<sha>` images — **it never runs a build**.
3. Records the currently live commit (`.deployed-sha`) for rollback, plus a
   `emails` row count and the volume list as safety baselines.
4. Points `.env` at those images (`BACKEND_IMAGE` / `FRONTEND_IMAGE`, two
   non-secret lines, updated in place).
5. `docker compose config --quiet` — invalid configuration aborts **before**
   anything is restarted.
6. `docker compose up -d --no-build backend frontend proxy` — `db` is never in
   the list; no volume is created, removed or modified; no SQL is run.
7. Health checks, then the data-safety assertions, then the markers.

It **never** runs `docker compose down`, `down -v`, a migration, a `DROP`, or
any command against the database other than `select count(*) from emails`.

Because the workflow feeds the whole file to `ssh … bash -s` on **stdin**, the
script starts by re-execing itself from a temp file (removed on every exit
path). Without that, the first child which reads stdin — `docker compose exec`
does — silently eats the rest of the source and the deploy stops halfway
through with exit 0, which is exactly what happened in the first live attempt.

### 12.7 Health checks

Retried for up to ~2 minutes, all through the real public path
(`curl --resolve jiitplacements.duckdns.org:443:127.0.0.1`):

| Check | Expect |
|---|---|
| `GET /` | 200 (Caddy → nginx SPA) |
| `GET /api/jobs` | 200 (Caddy → .NET API → PostgreSQL) |
| `docker compose ps --status running` | `backend frontend proxy db` all present |
| volume set before vs after | identical |
| `emails` row count before vs after | not decreased |

On failure the script prints `docker compose ps`, the last 120 log lines of
each application container and the image refs in use, rolls back if a previous
commit is known, and exits non-zero so the GitHub Actions job is reported
**FAILED**.

### 12.8 Version visibility

* Workflow log: commit SHA, image references and their digests.
* On the box, next to the checkout (git-ignored): `.deployed-sha`,
  `.deployed-at` (UTC), `.deployed-images`.

```bash
cat /home/ubuntu/jiit_placement_alerts/.deployed-sha
docker compose images        # what is actually running
```

The application has no `/version` endpoint, so the commit is exposed through
these files and the image digest rather than by changing API code.

### 12.9 Rollback

**Automatic** — if the health checks fail after a deploy, the script rewrites
the two image keys to the previous `production-<sha>`, runs
`docker compose up -d --no-build` again, re-checks health and still fails the
workflow run so the failure is visible.

**Manual** — any known-good SHA:

```bash
ssh ubuntu@<EC2_HOST>
cd /home/ubuntu/jiit_placement_alerts
git fetch https://github.com/<owner>/<repo>.git <good-sha> && git reset --hard <good-sha>
# put the previous refs back, e.g.:
#   BACKEND_IMAGE=ghcr.io/<owner>/<repo>/jiit-placement-backend:production-<good-sha>
#   FRONTEND_IMAGE=ghcr.io/<owner>/<repo>/jiit-placement-frontend:production-<good-sha>
docker compose config --quiet
docker compose up -d --no-build backend frontend proxy
curl -fsS --resolve jiitplacements.duckdns.org:443:127.0.0.1 https://jiitplacements.duckdns.org/api/jobs >/dev/null && echo OK
```

### 12.10 Manual deploy (GitHub Actions unavailable)

The remote half is a plain script, so the same deploy can be driven by hand
once the images exist:

```bash
# runner-side equivalent, from the repo root
docker compose build frontend backend
docker save jiit-placement-backend jiit-placement-frontend |
  ssh -i <key> ubuntu@<EC2_HOST> docker load      # §7.0 — no registry needed
```

then, on the box (the script pulls from GHCR first; with the images already
loaded, tag them to the reference you pass):

```bash
cd /home/ubuntu/jiit_placement_alerts
bash deploy/deploy-remote.sh \
  ghcr.io/<owner>/<repo>/jiit-placement-backend:production-<sha> \
  ghcr.io/<owner>/<repo>/jiit-placement-frontend:production-<sha> \
  <sha> <owner>/<repo>
```

If neither Actions nor GHCR is reachable, fall back to §7.0 (ship the built
images) plus `docker compose up -d` — that is how every deploy before §12 was
done.

### 12.11 Never through a deploy

* Dropping, recreating or migrating the database — migrations are a separate,
  explicitly reviewed step (§5).
* Deleting a volume (`down -v`), the `documents` volume included.
* Publishing any port other than 80/443 (22 for SSH): PostgreSQL 5432, the API
  5104, the pipeline 8000 and the Caddy admin 2019 stay internal.
* Giving the workflow application secrets (`Jwt__Secret`, `Admin__Password`,
  `IMAP_APP_PASSWORD`, `Gemini__ApiKey`, …).

---

## 13. Google Analytics 4 — Admin → Analytics

Two completely different credentials are involved. Confusing them is the one
mistake that actually leaks something.

| | Measurement id `G-XXXXXXXXXX` | Service-account JSON |
|---|---|---|
| Purpose | **Writes** pageviews from browsers | **Reads** reports for the dashboard |
| Visible to | Everyone (it is in the page source by design) | The server only |
| Lives in | `frontend/index.html` | host: `/home/ubuntu/.config/ga4/service-account.json`, mode `600` → container: `/var/lib/ga4/service-account.json`, read-only bind mount (see §13.2) |
| Committed to git? | Yes, deliberately | **Never** |

The dashboard talks to `GET /api/admin/analytics/*`, every action is
`[Authorize]`, and the route is `/admin/analytics` behind the existing console
sign-in. No analytics number ever reaches the browser except through that JWT.

### 13.1 One-time Google-side setup

1. **GA4 property + web data stream** for `https://jiitplacements.duckdns.org`,
   with *Enhanced measurement* on (and Site search if you want search events).
2. **Google Cloud project → APIs & Services → enable "Google Analytics Data
   API"** (`analyticsdata.googleapis.com`).
3. **IAM & Admin → Service Accounts → create** one (e.g. `ga4-reports-reader`),
   then *Keys → Add key → Create new key → JSON*. Download once.
4. **GA4 → Admin → Property access management → + → Add property users** →
   paste the service account email
   (`ga4-reports-reader@<project>.iam.gserviceaccount.com`) → role **Viewer**.
   *This is the step everybody forgets.* Without it every report call answers
   `403 PERMISSION_DENIED: User does not have sufficient permissions for this
   property.` while the OAuth token exchange still succeeds — which makes it
   look like a code problem when it is not.
5. Copy the numeric **Property ID** (Admin → Property details — it is a number,
   not the `G-` id).
6. Admin → Data settings → Data retention → **14 months** (default is 2; the
   90-day range on the dashboard silently truncates otherwise).

### 13.2 Putting the key on the server

**Stage it on the host first** — root-only, outside any repository:

```bash
# from the operator machine
scp -i <key>.pem service-account.json \
  ubuntu@<host>:/home/ubuntu/.config/ga4/service-account.json
ssh -i <key>.pem ubuntu@<host> \
  'mkdir -p /home/ubuntu/.config/ga4 && chmod 700 /home/ubuntu/.config/ga4 \
   && chmod 600 /home/ubuntu/.config/ga4/service-account.json'
```

**The container reads that exact file through a read-only bind mount** — this
is deliberately *not* a named volume:

```yaml
# docker-compose.yml, backend service
- ${GA4_SERVICE_ACCOUNT_FILE:-/home/ubuntu/.config/ga4/service-account.json}:/var/lib/ga4/service-account.json:ro
```

So there is only ever the one copy you staged above: nothing for `docker
compose up` to strand inside a volume, nothing for the container to rewrite,
and `docker compose up -d` is all the "installation" there is. Different host
location? Set `GA4_SERVICE_ACCOUNT_FILE=/elsewhere/key.json` in `.env` —
compose interpolates it and the container path does not change.

`.env` names the **container** path:

```bash
Analytics__Enabled=true
Analytics__PropertyId=557873948
Analytics__ServiceAccountFile=/var/lib/ga4/service-account.json
```

Both paths above are non-secret: `ServiceAccountFile` is a *path*, and a
`.env.example` entry carries only the path and the property id. The key file
itself must never appear in a commit, in an image layer, or in a log line.
Rotate it (`gcloud iam service-accounts keys delete`) if it ever does.

Two operational notes:

* **Why a bind mount and not a named volume** (this cost a failed deploy
  once): `deploy/deploy-remote.sh` snapshots `docker volume ls` before
  `docker compose up -d` and again afterwards, and dies if the set differs —
  that guard exists to protect `pgdata`, so it should not be relaxed for a
  credential. A named volume first appearing on the deploy that introduces it
  trips it. A bind mount never appears in that listing, so the guard keeps
  watching exactly what it was written for.
* If the file is missing when the container starts, nothing fails: the
  controller's `IsConfigured` is false and every endpoint answers 200 with
  `enabled:false`, which the dashboard renders as its setup state.

### 13.3 Verify before you trust the dashboard

The smoke test needs no `pip install`: it signs the service-account JWT with
`openssl` and calls every request body the backend will make — KPIs, daily
series, all five breakdowns, both filters, and the three realtime shapes.

```bash
# it lives in the repo, so it ships with the deploy:
backend/scripts/ga4_smoke.sh

# runs ON THE HOST, so GA4_SA defaults to the host staging path above (NOT the
# /var/lib/ga4 container path — this script is not run inside the container)
GA4_SA=/home/ubuntu/.config/ga4/service-account.json \
GA4_PROP=557873948 \
  backend/scripts/ga4_smoke.sh

# optional: re-derive the dimension/metric matrix one field at a time
GA4_PROBE_SCHEMA=1 backend/scripts/ga4_smoke.sh
```

**Everything must print `OK`.** The state of this property on 2026-10-09 was
every line green with `rowCount=absent` — that is *zero rows*, which is data
state, not an error: tracking had not been deployed yet.

```
== service account ==
   token OK
== report: KPIs (7 days, 2 ranges) ==     OK
== report: daily series ==                OK
== report: breakdowns ==                  OK  (device · source · country · city · event · page)
== report: filters ==                     OK  (device EXACT · page CONTAINS)
== realtime: the two shapes the dashboard actually uses ==
   headline    OK   rowCount=1  dims=-    mets=activeUsers,screenPageViews
   by country  OK   rowCount=1  dims=country
   by device   OK   rowCount=1  dims=deviceCategory
```

Two traps this script exists to tell apart — both look identical from the UI
("Analytics could not be loaded"), but they are opposites:

| output | cause | fix |
|---|---|---|
| `403 PERMISSION_DENIED — User does not have sufficient permissions` | key is valid, API is enabled, the service account is simply not a property user | GA4 → Admin → **Property access management** → add `ga4-reports-reader@…` as **Viewer**. Nothing to change in code. |
| `403 API has not been used in project … or it is disabled` | Data API is off | `gcloud services enable analyticsdata.googleapis.com` |
| `token exchange failed` | bad key or clock skew > 15 min | check NTP, re-download the key |
| `INVALID_ARGUMENT` on a field name | you invented a dimension/metric — see §13.4 | use the measured list, not the docs page |

### 13.4 What the dashboard shows, and what it refuses to show

* KPIs: Active Users, Users, Sessions, Page Views, Engagement Rate, Avg.
  Engagement Time — each with a previous-period delta **only when GA4 actually
  supplied a previous period**. Otherwise the card says "No previous period to
  compare against" instead of inventing `+0%`.
* Traffic chart (metric switcher), Live Activity, Top Pages, Traffic Sources,
  Devices, Countries, Cities, Top Events.
* Live Activity is labelled *"Users active in the last 30 minutes"* — GA4
  realtime is a trailing window, not socket presence. It must never be
  re-labelled "currently connected". It breaks down by **country and device**,
  not by page (see the schema note below).
* Sections with no data render `—` / an empty state. There is no mock data
  path, so the first days after enabling tracking will honestly look empty.

#### The two schemas are not the same (measured, 2026-10-09)

`runReport` and `runRealtimeReport` accept different fields, and the realtime
list is much smaller. These were probed one field at a time against property
`557873948`:

| | `runReport` | `runRealtimeReport` |
|---|---|---|
| Dimensions | `date`, `pagePath`, `pageTitle`, `country`, `city`, `deviceCategory`, `sessionDefaultChannelGroup`, `eventName` | `city`, `country`, `deviceCategory`, `platform`, `minutesAgo`, `eventName` |
| Metrics | `activeUsers`, `totalUsers`, `sessions`, `screenPageViews`, `engagementRate`, `userEngagementDuration`, `eventCount`, `keyEvents`, `conversions`, `bounceRate`, `averageSessionDuration` | `activeUsers`, `screenPageViews`, `eventCount`, `conversions` |
| Filters | `stringFilter` `EXACT` / `CONTAINS` all verified | — |

Realtime rejections that look like bugs but are not:

* `pagePath` → `Did you mean city? Field pagePath is not a valid dimension.`
* `sessions`, `engagementRate`, `totalUsers` → not realtime metrics
* `eventName` + `activeUsers` → `Selected dimensions and metrics cannot be
  queried together` (`eventName` pairs only with `eventCount`)

So there is no "what is being read right now" list — producing one would mean
inventing it. The live panel shows countries and devices instead.

### 13.5 Failures you will actually see

| Symptom | Cause | Fix |
|---|---|---|
| Every panel: `Analytics could not be loaded` + Retry, KPI strip fine | GA4 refused one request — other sections keep working on purpose | Read the panel message; `403` → property access (13.1.4), `404` → wrong Property id |
| KPI strip: `Analytics is not connected to this deployment yet.` | `Analytics__Enabled=false` or the JSON path is missing/unreadable | Set the three `.env` keys, `docker compose restart backend` |
| All panels empty but no error | Tracking started recently, or the range predates it | Wait for hits, widen the range |
| One panel errors, the rest live | Intentional partial failure | Use that panel's Retry |
