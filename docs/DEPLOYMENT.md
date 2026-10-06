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
| `PLACEMENT_HYBRID_LLM` + `GEMINI_API_KEY_*`/`GROQ_API_KEY_*`/`DEEPSEEK_API_KEY_*` | `true` (default) makes pipeline startup **fail fast** unless at least one key per provider exists. Set `PLACEMENT_HYBRID_LLM=false` for the deterministic fallback. |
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

There is no CI/CD. On a box with enough RAM the flow is `git pull && docker
compose up -d --build`; this instance (2 GB RAM) is shipped the images built
locally instead — see §7.0.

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
— the supervisor relaunches it in ~5 s and the startup `reconcile()` sweep
re-reads the newest 500 group messages per list *regardless* of `\Seen`:

```bash
docker compose exec backend python -c "import json;print(json.load(open('/opt/pipeline/.imap_watcher_status.json'))['pid'])"
docker compose exec backend kill -TERM <pid>
```

Confirm in `admin_worker_logs`: `watcher.started` → `reconcile` (new_messages ≥ 1)
→ `process.email`, and the row in `emails` reads `processing_status = PROCESSED`.
Verified end-to-end on 2026-10-06 (mail ingested in 10 s, `offers` /
`offer_students` / `job_placed_students` written, visible in
`/api/placements/company-wise`). Known gap: a fix that would remove the need for
this manual step (a periodic reconcile sweep instead of UNSEEN-only polling) is
a watcher behaviour change and is deliberately not applied.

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
