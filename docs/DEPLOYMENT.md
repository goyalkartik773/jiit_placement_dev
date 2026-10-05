# Production deployment — EC2 public IP

This runbook takes the stack live at `http://<EC2_PUBLIC_IP>` with **no domain,
no Cloudflare, no Kubernetes/RDS/CI-CD**. Everything runs under one
`docker compose` project on a single Ubuntu box.

---

## 1. What runs where

| Service    | Image / build                        | Inside the network | Published |
|------------|--------------------------------------|--------------------|-----------|
| `proxy`    | `caddy:2-alpine`                     | —                  | **80**    |
| `frontend` | `frontend/Dockerfile` (node → nginx) | 80                 | —         |
| `backend`  | `backend/Dockerfile` (.NET + Python) | 5104               | —         |
| `pipeline` | same image as `backend` (`ops` profile) | 8000           | —         |
| `db`       | `postgres:18-alpine`                 | 5432               | —         |

Only the proxy is reachable from the internet. 5432, 8000 and 5104 never get a
host port, so exposing them is impossible rather than merely discouraged.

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

* **AMI:** Ubuntu 24.04 LTS, `t3.small` or bigger, ≥ 20 GB gp3.
* **Security group — inbound:** `22` (your IP), `80` (0.0.0.0/0).
  `443` only when a domain is added later. **Never** open `5432`, `8000`, `5104`.
* **Security group — outbound:** all (Docker pulls and API calls need it).

```bash
sudo apt-get update && sudo apt-get install -y ca-certificates curl git
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"     # then log out and back in
docker compose version              # must print a version
```

No Docker Compose plugin step is needed — `get.docker.com` installs it.

---

## 3. Get the code

```bash
git clone --branch production git@github.com:goyalkartik773/jiit_placement_dev.git jiit_placement_alerts
cd jiit_placement_alerts
```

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

`backend/SQL/schema.sql` is a `pg_dump --schema-only` of the live database
(40 tables, 60 functions), so an empty start has exactly the schema the
application expects.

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

Open `http://<EC2_PUBLIC_IP>` and walk all of it:

- [ ] login works, and a wrong password is rejected
- [ ] dashboard loads
- [ ] jobs list, search, filters, pagination
- [ ] companies pages
- [ ] placements (students, company-wise, branch stats)
- [ ] notices
- [ ] a document download returns the real file
- [ ] admin → workers: statuses, run now, logs stream
- [ ] SuperSet sync completes; job matching completes
- [ ] page refresh works on a deep route (e.g. hard reload `/placements`)
- [ ] API error and loading states render (stop `backend` briefly and retry)
- [ ] mobile width
- [ ] view source: **no `localhost`, no `http://<ip>:5104`, no internal UUID** in
      the rendered UI
- [ ] `docker compose ps` → only `proxy` publishes a port
- [ ] `ss -tlnp | grep -E ':(5432|8000|5104)'` → nothing listening publicly

> **Status:** the machine-independent part of this list was executed against the
> compose stack locally on 2026-10-06 (the host port was `HTTP_PORT=8080`
> because a local web server owned `:80`; on the server it is `80`). Ten checks
> ran through the proxy on that one origin — SPA load, deep-route refresh,
> hashed asset without a dev API origin, `/api/jobs`, `/api/notices`, admin
> login, worker states, a real document download (200, `application/pdf`),
> only the proxy published, `/admin` refresh — and all ten passed. What still
> has to be repeated on the public IP is everything browser-side: real login
> and navigation, mobile width, error/loading states, and view-source.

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

There is no CI/CD: images are built on the server by `docker compose build`.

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

Nightly with cron (`crontab -e`), only once the daily run has been seen to
succeed:

```cron
15 2 * * * cd /home/ubuntu/jiit_placement_alerts && STAMP=$(date +\%Y\%m\%d-\%H\%M\%S) && docker compose exec -T db pg_dump -U postgres -d jiit_placement --no-owner | gzip > ~/backups/jiit_placement-$STAMP.sql 2>> ~/backups/backup.log
```

### Restore (the half that actually proves the backup)

```bash
docker compose down
docker volume rm jiit-placement_pgdata          # name: <project>_pgdata
docker compose up -d db
docker compose exec -T db psql -v ON_ERROR_STOP=1 -U postgres -d jiit_placement \
  < ~/backups/jiit_placement-<STAMP>.sql.gz     # gunzip first if you pipe it
docker compose up -d
```

> **Status: tested, 2026-10-06, on this machine.** A `pg_dump` taken from the
> running compose database came out at 154.1 MB and was restored with
> `ON_ERROR_STOP=1` into a scratch database with exit code 0. Row counts were
> then compared table by table against the live database: 30 tables,
> 184 090 rows, identical — the only delta was `admin_worker_logs`, where the
> restored copy was two rows behind because the API was writing logs while the
> test ran. The documents tarball below was produced and unpacked too (61 MB
> gzipped, all 86 files present). Both commands are therefore known good;
> re-run them on the server before trusting a server-side backup.

### Documents

```bash
docker run --rm -v jiit-placement_documents:/docs -v "$HOME/backups":/out alpine \
  tar czf /out/documents-$(date +%Y%m%d).tar.gz -C /docs .
```

Copy `~/backups/` somewhere off the box (S3, another machine). A backup that
only exists on the server that already failed is not a backup.

---

## 11. Known limitations (deliberate, this phase)

1. **HTTP only.** With no domain there is no certificate, so the admin password
   and every API response cross the internet in clear text. This is the single
   biggest open risk — add a domain + `https://` in Caddy as the very next
   phase. Until then, treat the admin password as disclosed.
2. **No CI/CD.** `git pull && docker compose up -d --build` on the box.
3. **Backups are manual** until the cron line above has run unattended for a
   few days.
4. **Gmail OAuth is local-only** (§7.3). IMAP is unaffected.
5. **CORS is unused** in production (same origin). `Cors__AllowedOrigins`
   stays empty; only fill it if the SPA is ever served from a second origin.
