# JIIT Placement Chatbot — Live Production Database Verification

**Verification date:** 2026-12-04 / 2026-12-05  
**Production host:** `ubuntu@16.192.165.41` (`jiitplacements.duckdns.org`)  
**Production database:** `jiit-placement-db-1`, PostgreSQL 18.6, database `jiit_placement`  
**Local production clone:** `jiit_placement_prod` on `localhost:5432`  
**Branch under test:** `feature/chatbot-refactor` (untracked `chatbot/`, modified frontend/backend)  
**Status:** verification complete; **deployment is blocked on approval and on the prerequisites in §8**.

---

## 1. Why a clone was used

The local `jiit_placement` database was a stale snapshot. The production
database has moved since it was taken, so a local-only audit could not prove
that the chatbot survives real production data. The live DB was inspected over
SSH, and a full-fidelity clone (schema + data, including PII, as approved) was
restored locally as `jiit_placement_prod`. The chatbot was then pointed at the
clone with a read-only role and audited over real HTTP.

The clone was used only for verification and is dropped after the final re-run.
No production row was written and no production deployment was performed.

---

## 2. Production stack inventory (observed)

| Component | Production state |
|---|---|
| Reverse proxy | Caddy 2, ports 80/443 only |
| Frontend | `production-31d2dcd9854c9046297f672f8b001fa32a1e7c1a` |
| Backend | `production-31d2dcd9854c9046297f672f8b001fa32a1e7c1a` (.NET, internal :5104) |
| Database | `postgres:18-alpine`, internal :5432, **not published** |
| Compose services | `db`, `backend`, `frontend`, `proxy` |
| Checked-out revision | `main` at `31d2dcd` (“Merge main: prune old images after deploy”) |
| Chatbot service | **absent** |
| `POST /api/chat` | **404** (falls through the SPA) |
| `jiit_chatbot_ro` role | **absent**; only `postgres` exists |

Caddy currently sends every `/api/*` request to `backend:5104`. The .NET
backend has no chat route, so the chatbot cannot be reached until a proxy route
and a service are added.

---

## 3. Schema comparison (production vs local)

The table and column surface is **identical**. The remaining differences are
immaterial to the chatbot:

| Difference | Impact |
|---|---|
| `fn_norm_company_v1` has an extra `ion` alias in production | none; company normalisation is only used for grouping/links |
| an unrelated `fn_api_script_run_begin_v1` overload differs | none; never called by the chatbot |
| PostgreSQL 18.6 (production) vs 18.4 (local) / encoding artifacts | none observed; all audited SQL and functions behave the same |
| `student_branch_campus` = 2,156 rows | same as local; `pg_stat_user_tables` zeros are stale statistics |

No migration is required to run the chatbot against production. The missing
piece is the read-only role and its grants.

---

## 4. Production data divergences (live vs local snapshot)

| Metric | Local snapshot | Production | Notes |
|---|---:|---:|---|
| Live jobs | 151 | **164** | production is live and still changing |
| Distinct job companies | 125 | **132** | |
| `companies` registry | 158 | **165** | not every job company is registered |
| Notices | 159 | **172** | |
| Student directory | 626 | **648** | `fn_api_select_student_search_v1` identity rows |
| `job_placed_students` rows | 556 | **685** (587 unique rolls) | |
| Branch-stat placed (7 JIIT branches) | 431 | **522** | |
| Live offers | 134 | **152** | |
| Historical 2025-26 | 734 / 1,149 / 946 | **734 / 1,149 / 946** | identical; 63.8816% |
| Historical companies | 167 / 155 with data | **167 / 155** | identical |
| Hired without posting (2025-26) | 137 | **137** | identical |
| Jobs with NULL deadline | 17 | **18** | |
| Jobs with a future deadline | 0 | **0** | R-01 therefore reports 0 open jobs |
| Zero-package jobs | 6 | **6** | Google, Stripe, Rubrik, Fidelity, Imarticus, Keyence |
| `job_placed_students` unique rolls not in the 7 branches | — | **65** (JUIT 44, MTech 5, Other 16) | explains 587 vs 522 |
| `offer_students` identities not placed | — | **45** (plus 16 no-roll identities) | explains 648 vs 587 |

Live branch rates changed because the numerator moved, not the denominator:

| Branch | Local | Production | Denominator |
|---|---:|---:|---:|
| CSE | 40.20% | **49.51%** | 709 |
| ECE | 23.69% | **27.38%** | 325 |
| IT | 51.61% | **64.52%** | 62 |
| BT | 7.27% | **9.09%** | 55 |
| Intg. MTech | 31.58% | **33.33%** | 57 |
| EC-ACT | 15.38% | **21.15%** | 52 |
| EE-VLSI | 11.29% | **11.29%** | 62 |

The chatbot reads these numbers from the database; none is hardcoded. The
deterministic INT-012 statement reproduces `fn_api_select_branch_stats_v1()`
row-for-row on the clone.

---

## 5. The three “students placed” numbers are different definitions

| Number | Source | Meaning |
|---:|---|---|
| **522** | `fn_api_select_branch_stats_v1()` / `job_placed_students` roll ranges | JIIT students placed in the seven reported branches |
| **587** | `count(distinct student_roll_no)` from `job_placed_students` | every placed roll, including JUIT (44), MTech (5) and Other (16) |
| **648** | `fn_api_select_student_search_v1()` | the student/offer directory (offer identities, including 45 not in placements and 16 no-roll identities) |

These are not inconsistent. The branch-stat answer is deliberately
JIIT-branch-scoped; the unique-student answer is placement-scoped; the
directory includes offer-only identities. The audit asserts each against its
own source.

---

## 6. Clone audit result

**Final post-fix runs (exact final code):**

- Clone: `chatbot/evaluation/audit/results_prod/audit_20261205T074649Z.json` / `.jsonl`
- Local: `chatbot/evaluation/audit/results/audit_20261205T075946Z.json` / `.jsonl`

The 74-case harness was executed against `http://127.0.0.1:8002`
(`AUDIT_DB_NAME=jiit_placement_prod`) and `http://127.0.0.1:8001`
(`AUDIT_DB_NAME=jiit_placement`), both as `jiit_chatbot_ro`, **after** all
seven fixes in §7 and with the processes restarted.

| Result | Clone | Local |
|---|---|---|
| Cases | 74 | 74 |
| Passed | **74 (100%)** | **74 (100%)** |
| Failed | **0** | **0** |
| HTTP errors | **0** | **0** |
| Catalog intents | **39 / 39** | **39 / 39** |
| API checks | **11 / 11** | **11 / 11** |
| Answer kinds | 51 Verified, 8 Ambiguous, 15 Unsupported | 51 Verified, 8 Ambiguous, 15 Unsupported |
| CSE / ECE branch stats | **49.51% / 27.38%** | **40.20% / 23.69%** (stale local data) |
| Highest package | **80.0 LPA** | **80.0 LPA** |
| Unique students | **587** | **486** (stale local data) |
| Historical 2025-26 | **734 / 1,149 / 946 / 63.8816%** | **734 / 1,149 / 946 / 63.8816%** |

Every answer was checked against the database it actually ran on, so the local
run's lower live-season figures are the expected stale-snapshot values, not
regressions. The archive figures are identical because both databases carry
the same 2025-26 data.

Latency (74 cases):

| Run | Avg | Median | P95 | P99 | Max |
|---|---:|---:|---:|---:|---:|
| Clone | 7,291 ms | 2,637 ms | 26,105 ms | 58,601 ms | 62,525 ms |
| Local | 9,602 ms | 2,293 ms | 46,380 ms | 64,629 ms | 64,640 ms |

The tail is the generative LLM path (`typical` questions such as “How many
companies are hiring?”, “package distribution” and session-switch cases), not
the deterministic SQL path, which stays in the low hundreds of milliseconds.
No case failed or timed out at the 180 s harness timeout. Provider variance
between runs is the main operational risk called out in §9.

### 6.1 Production-only edge cases

`chatbot/evaluation/audit/run_prod_edge_cases.py` covers the shapes the main
harness does not: all seven branch filters, company-scoped package aggregates,
`Pvt Ltd` / trailing-full-stop company names, NULL deadlines, R-01 with zero
future deadlines, zero packages, the three denominators, refusals and the
archive branch filter.

Run it against the clone with:

```powershell
$env:AUDIT_DB_NAME='jiit_placement_prod'
$env:AUDIT_BASE_URL='http://127.0.0.1:8002'
python chatbot/evaluation/audit/run_prod_edge_cases.py
```

The machine-readable result is written to
`chatbot/evaluation/audit/results_prod/prod_edge_cases_<timestamp>.json`.
The final run on the exact final code is
`prod_edge_cases_20261205T080136Z.json`: **25 / 25 passed**, including all
seven branch percentages, company-scoped packages, punctuation company names,
NULL deadlines, zero future deadlines, the three denominators, and the
refusal cases. Branch-scoped package aggregates (`highest`/`average`/`median`
for CSE, ECE, IT) were additionally verified over HTTP against
`fn_api_select_branch_stats_v1()` on the clone (see §7.8).

### 6.2 Evidence privacy

The audit JSON/JSONL files and the clone contain real student names and roll
numbers. They are kept **local only**: `chatbot/.gitignore` excludes
`evaluation/audit/results/`, `results_prod/`, `prod_evidence/`, caches and
generated reports. Committable source, tests and docs were scrubbed of real
PII (a real roll in a test is now `99999999`; the real student name in a
docstring/test default is now `Test Student` / `KB_TEST_STUDENT_NAME`). Do not
commit the evidence directories or paste their contents into issues.

---

## 7. Defects found during production verification and fixed

The seven fixes below (7.5 documents deliberate zero-package semantics, not a
code change) were reproduced against the clone, fixed, covered by regression
tests, and re-tested. The main 74-case audit still passes after the fixes.

### 7.1 Branch filters ignored BT / EC-ACT / EE-VLSI / Intg. MTech / JUIT

`_BRANCH_RE` recognised only `CSE`, `ECE`, `IT` and `BIOTECH`, and
`_live_branch_stats()` accepted only `CSE`/`ECE`/`IT`/`BT`. A question such as
*“What is the placement percentage for BT?”* silently returned **all seven
branches**. Fixed with canonical branch patterns (multi-word branches before
acronyms, case-sensitive `IT`) and a shared `_question_branch()` helper used by
both live and archive branch queries.

### 7.2 Company-scoped package aggregates used the whole season

*“What is the highest package at Infosys?”* returned the season maximum
**80.0 LPA**; the correct Infosys maximum is **7.0 LPA**. The same applied to
average/median and threshold queries. Fixed by applying the company predicate
to every package aggregate and threshold path.

### 7.3 A trailing full stop or `Pvt Ltd` broke company lookup

*“Show jobs at Servosys Solutions.”* produced
`company ILIKE '%Servosys Solutions.%'` (the `.` is literal in SQL `LIKE`) and
returned zero rows even though three jobs exist. *“Pvt Ltd”* also tripped the
gibberish guard (the no-vowel tokens pushed the vowel ratio below 0.28) and
returned “I couldn't understand that question.” Fixed by:

- stripping trailing sentence punctuation in the entity extractor;
- using a robust `_company_like_term()` that removes corporate forms
  (`Pvt`, `Ltd`, `Inc`, …) but keeps meaningful punctuation;
- ignoring corporate-form tokens in the gibberish vowel ratio.

### 7.4 False “No matching records” note

Company-scoped aggregates printed the right number and then appended
*“No matching records were found for Infosys.”* because the note only checked
whether the company name appeared in the rendered text. Fixed by making the
note result-aware: a non-null aggregate or a result without a company/name
column no longer triggers it; comparisons still report the genuinely absent
side.

### 7.5 Zero-package semantics (documented, not changed)

Six production jobs store `package = 0` (Google, Stripe, Rubrik, Fidelity,
Imarticus, Keyence). The displayed maximum for those companies is `0.0 LPA`.
This is faithful to the stored value and matches the rest of the API; treating
0 as “not disclosed” would change the documented season average and is left as
a data-quality decision for the placement office.

### 7.6 Job-listing intent was non-deterministic for corporate suffixes

*“Show jobs at Servosys Solutions Pvt. Ltd.”* usually returned `INT-001`
(job listings) but occasionally returned `INT-009` (student roster). The base
BM25 score put `INT-009` first (2.959 vs `INT-002` 2.857 and `INT-001` 2.767)
because the corporate tokens shifted the vocabulary match; the classifier
confidence (≈0.61) then fell below the 0.85 threshold, so the Gemini assist
ran. The assist usually corrected the label to `INT-001`, but not always, so
the same question produced two different intent ids.

The answer text stayed correct because the deterministic SQL family is chosen
from the question itself, but a non-deterministic intent id is still a routing
defect: it can change retrieval planning on less deterministic questions. A
deterministic rule now pins a company-scoped job listing
(`show/list/find ... jobs|openings|positions|roles ... at <company>`) to
`INT-001` at confidence 0.90, while excluding package, deadline, eligibility,
location, roster, student and stage wording so `INT-003/004/005/008/009`
keep their own rules. Ten consecutive calls after the fix all returned
`INT-001`, and new tests pin the positive and negative cases.

### 7.7 “How many students were placed at <company>?” returned a roster

The roster rule matched *“students were placed”* before the count rule, so
*“How many students were placed at Infosys?”* produced the student list
instead of an aggregate. The list still contained the count in its preamble,
but it returned names and roll numbers the question did not ask for. The
roster branch now runs only when the question has no count cue; count
questions reach the `count(*) / count(DISTINCT student_roll_no)` branch.
Roster wording (*“show the roster”*, *“which students were placed”*) is
unchanged. Covered by tests for both the count and roster shapes.

Note: an unqualified *“how many students were placed at <company>?”* still
returns the documented R-02 clarification (*“unique students or placement
mappings?”*) because the count grain is genuinely ambiguous; that is the
intended behavior, not a regression. Once the grain is explicit
(*“how many students did Infosys select?”*, *“how many unique students were
placed?”*) the aggregate path answers directly.

### 7.8 Branch-scoped package questions returned only a percentage

*“What is the highest package for CSE?”* routed to `INT-012` and returned the
branch placement percentage, with no package figure. The same happened for
*“What is the average package for ECE?”*, *“What is the median package for
IT?”* and *“Which branch has the highest package?”*. Two causes:

- The branch-statistics intent had no package aggregate; the only
  `INT-012` statement was the percentage query.
- The branch rule matched a fixed acronym list that omitted `IT` (the
  case-sensitive pronoun guard), so a branch-scoped median question drifted to
  the offer-based `INT-013` path and answered the whole season instead.

Fixed by routing any `BRANCH` entity plus a package cue to `INT-012`, and by
adding a deterministic branch-package statement. It takes one best disclosed
CTC per student from `job_placed_students` → `offers` (documented as `JP-14`),
`LEFT JOIN`s so placed students with no disclosed figure still count, and
aggregates per branch. The validator initially refused two earlier shapes
(`derived_table_join`, `pii_column_not_aggregated`); the final statement joins
base tables only and passes the same read-only validator.

Verified against the canonical `fn_api_select_branch_stats_v1()` on the clone:

| Branch | Placed | With package | Average | Median | Highest |
|---|---|---|---|---|---|
| CSE | 351 | 240 | 9.78 | 8.00 | 56.00 |
| ECE | 89 | 52 | 7.79 | 6.00 | 24.00 |
| IT | 40 | 31 | 8.26 | 6.00 | 24.00 |

Without a session cue the bot asks the documented session clarification
(*“2025-26 or 2026-27?”*); with *“this season”* or `Session=2026-27` it
answers directly. Covered by positive routing/SQL tests and negative tests
for the pronoun “it” and missing `offers` grounding.

---

## 8. Deployment prerequisites (not yet applied)

These are required before the chatbot can serve production. **None has been
performed.**

1. **Create the read-only role** in production:

   ```sql
   CREATE ROLE jiit_chatbot_ro LOGIN PASSWORD '<secret>'
     NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
   -- Defense in depth: even a stray INSERT/UPDATE/DELETE aborts.
   ALTER ROLE jiit_chatbot_ro SET default_transaction_read_only = on;
   ALTER ROLE jiit_chatbot_ro SET statement_timeout = '5s';
   GRANT USAGE ON SCHEMA public, hist TO jiit_chatbot_ro;
   GRANT SELECT ON ALL TABLES IN SCHEMA public, hist TO jiit_chatbot_ro;
   GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public, hist TO jiit_chatbot_ro;
   ALTER DEFAULT PRIVILEGES IN SCHEMA public
     GRANT SELECT ON TABLES TO jiit_chatbot_ro;
   ALTER DEFAULT PRIVILEGES IN SCHEMA hist
     GRANT SELECT ON TABLES TO jiit_chatbot_ro;
   ```

   Verify `INSERT`/`UPDATE`/`DELETE`/`CREATE` are rejected **and** that the
   role has no table write privilege
   (`has_table_privilege(...,'INSERT'|'UPDATE'|'DELETE') = false`). On the
   clone, every one of the 103 `public` functions is `SECURITY INVOKER`, so
   `GRANT EXECUTE` does not let the role write through a wrapper function; a
   call to `fn_api_delete_all_jobs_v001()` still fails with
   `cannot execute DELETE in a read-only transaction`.

2. **Build and add a `chatbot` service** to `docker-compose.yml`
   (`chatbot/Dockerfile`, internal port 8001, `depends_on: db`,
   `env_file: .env`). Proposed block (not applied):

   ```yaml
   chatbot:
     build:
       context: .
       dockerfile: chatbot/Dockerfile
     image: ${CHATBOT_IMAGE:-jiit-placement-chatbot}
     restart: unless-stopped
     env_file:
       - .env
     expose:
       - "8001"
     depends_on:
       db:
         condition: service_healthy
   ```

   The image needs the `chatbot/pyproject.toml` dependencies;
   `sentence-transformers` is the heavy one (pin a CPU-only torch wheel to
   keep the image small). Bake the embedding model into the image at build
   time (`BAAI/bge-small-en-v1.5`, ~130 MB) and set `HF_HOME` — otherwise the
   first dense query downloads it at runtime, adding seconds and a network
   dependency to the request path. `chatbot/.retrieval_cache/` already holds
   `dense_embeddings.npy`, so index build is cheap; only query encoding needs
   the model.

   Do **not** copy `.env.example`'s placeholder
   `CHATBOT_DATABASE_PASSWORD=change-me-to-a-long-random-string` into
   production. The example already names the read-only role and requires it
   (`CHATBOT_PG_REQUIRE_READONLY_ROLE=true`); only the password is a
   placeholder to replace.


3. **Environment** (never commit the password): the chatbot already falls back
   to the existing `PLACEMENT_PG_*` variables, but it must use the read-only
   user. Add:

   ```dotenv
   CHATBOT_ENABLED=true
   CHATBOT_SQL_EXECUTION_ENABLED=true
   CHATBOT_DATABASE_HOST=db
   CHATBOT_DATABASE_PORT=5432
   CHATBOT_DATABASE_NAME=jiit_placement
   CHATBOT_DATABASE_USER=jiit_chatbot_ro
   CHATBOT_DATABASE_PASSWORD=<secret>
   CHATBOT_PG_REQUIRE_READONLY_ROLE=true
   CHATBOT_RATE_LIMIT_PER_MINUTE=30
   ```

   The Gemini keys already exist as `GEMINI_API_KEY_1..7`; `QU_LLM_*` is
   optional.

4. **Route only the chat paths** in `Caddyfile`, before the catch-all
   `/api/*` handler:

   ```caddy
   handle /api/chat* {
       reverse_proxy chatbot:8001
   }
   ```

   Leave every other `/api/*` on `backend:5104`.

5. **Frontend**: build production with `VITE_CHATBOT_API_BASE_URL` **empty**.
   No change is needed in `frontend/Dockerfile`: Vite only loads
   `.env.development` in development mode, and the repository has no
   `.env.production`, so `chatService.ts` falls back to `''` and calls
   `/api/chat` through Caddy. Confirm no `.env.production(.local)` is added
   later, and keep the dev-only `127.0.0.1:8001` value out of any file Vite
   loads for the production build. `VITE_CHATBOT_TIMEOUT_MS` is likewise
   unset in production and falls back to 90 s.


6. **Health gate**: `/healthz` must report
   `execution_enabled=true` and `db_role_check.ok=true` before traffic is
   shifted.

---

## 9. Staged merge / deployment plan

| Stage | Action | Gate |
|---|---|---|
| 0 | Review `chatbot/` and the seven fixes; keep `chatbot/` untracked until approved | approval |
| 1 | Add the regression tests and the audit harness changes to the branch; run `pytest`, `ruff`, frontend build | green |
| 2 | Create `jiit_chatbot_ro` and grants in production; verify write denial | `/healthz` role check |
| 3 | Build the chatbot image and add the compose service; deploy to the EC2 box **without** changing Caddy | container healthy, internal `:8001` reachable |
| 4 | Add the Caddy `/api/chat*` route; reload Caddy | `/api/chat` returns 200, other `/api/*` unchanged |
| 5 | Build the frontend with an empty chat base URL; deploy | widget talks to same-origin |
| 6 | Run the 74-case audit + edge cases against production | 74/74 and all edge cases |
| 7 | Watch latency/errors; roll back Caddy + stop the chatbot service if needed | stable |

**Rollback:** remove the `/api/chat*` Caddy block (or restore the previous
Caddyfile), `docker compose stop chatbot`, and redeploy the previous frontend
image. The database role can remain; it is read-only.

**Latency risk:** the clone run showed multi-second LLM tails. If production
traffic is bursty, cap `CHATBOT_RATE_LIMIT_PER_MINUTE`, keep the SQL statement
timeout at 5 s, and consider a provider timeout/fallback policy before opening
the widget to all students.

### 9.1 Proposed commit grouping (nothing committed)

The working tree also carries changes that predate this audit. Keep them in
separate commits so the chatbot change can be reviewed and reverted on its own:

| Commit | Contents | Notes |
|---|---|---|
| 1 | `chatbot/` (service, KB, tests, audit harness, `run_prod_edge_cases.py`) | new, untracked today |
| 2 | `frontend/src/components/chat/**`, `frontend/src/services/chatService.ts`, `frontend/src/types/chat.types.ts`, season switcher/layout files | chat UI refactor |
| 3 | `.env.example`, `frontend/.env.development` | chatbot variables; verify no secret is added |
| 4 | `docs/CHATBOT*.md`, `docs/system-audit/` | audit evidence |
| 5 | `services/placement_pipeline/**` | **unrelated to the chatbot**; review and commit separately |
| — | delete `test_output.json` | stray debug response from 2026-11-29; do not commit |

Before committing: `git diff --check`, `python -m pytest chatbot/tests -q`,
`python -m ruff check chatbot/src chatbot/tests`, and
`cd frontend && npm run build` (all green at the time of writing).

---

## 10. Verdict

**NOT YET DEPLOYED.** The chatbot is functionally correct against a
full-fidelity clone of the live production database: **74/74 main cases and
all production edge cases pass**, with the production-specific defects in §7
fixed and regression-tested.

The remaining blockers are operational, not code correctness:

- no `jiit_chatbot_ro` role in production;
- no chatbot service/image in the compose stack;
- no Caddy route for `/api/chat`;
- no production deployment approval.

Once §8 is applied and the stage-6 production audit passes, the chatbot is
ready to serve production traffic. No commit, push, merge or deploy has been
performed.
