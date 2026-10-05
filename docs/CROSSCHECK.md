# Dead code / stale caller cross-check

Generated 2026-09-28 by a repo-wide symbol inventory across the three projects
under `D:\jiit_placement_alerts`.

Spot-checked before publishing: `adminService.ts`'s seven "dead" exports (one
grep hit each — their own definition; the live path is `COMMAND_FOR` +
`runScript()` at `adminService.ts:334`), `to_pipeline_received`, `status_counts`
and the shadowed `_NullHandle` import. All four claims reproduced exactly.

Rules used: **ENTRY-POINT** = reachable only from an outside entry (CLI, FastAPI
route, pytest, React router, npm script, controller action); **USED** = called
from at least one non-test production site; **TEST-ONLY** = only from tests;
**DEAD** = no reference outside its own definition. Conservative: anything
ambiguous is listed under "borderline" instead of being called dead.

---

## 1. Summary counts

| Area | Module-level defs/classes | Notes |
|---|---:|---|
| `placement_pipeline/app/` (live pkg) | 191 production | +106 in `app/tests/` |
| `placement_pipeline/src/placement_pipeline/` (legacy) | 148 | +154 in `tests/` |
| `placement_pipeline/scripts/` | 53 | 10 files |
| `placement_pipeline/tests/` | 154 | 10 files |
| `placement_pipeline/alembic/` | 5 | `env.py`, 1 revision |
| **Python total** | **~657** | |
| **DEAD (Python)** | **8 defs** | |
| **TEST-ONLY (Python)** | **2** | `app/db.py:23 configure`, `app/container.py:22 set_client_factory` |
| **DEAD (frontend exports)** | **7** | all in `adminService.ts` |
| TODO/FIXME/HACK/XXX | **0 real** | every hit is the domain string "HACKATHON" |
| Frontend routes / links / scss / orphans | 8 routes, 0 broken, 0 missing scss, 0 orphan files | |

---

## 2. DEAD code table

Conservative — exactly one repo-wide hit, the definition itself.

| Symbol | Location | Recommendation |
|---|---|---|
| `to_pipeline_received` | `placement_pipeline/app/gmail/mime.py:273` | Delete. Superseded by `_received_at` (`mime.py:208`). |
| `status_counts` | `placement_pipeline/app/repositories/email_repo.py:76` | Delete, or wire into `/processing/status` if aggregate counts were intended (route exists at `app/api/status.py:25`). |
| `init_db` | `placement_pipeline/src/placement_pipeline/db.py:137` | Delete (legacy SQLite bootstrap; live schema is Alembic/SQLAlchemy). |
| `iter_extractions` | `placement_pipeline/src/placement_pipeline/db.py:376` | Delete. |
| `primary_date` | `placement_pipeline/src/placement_pipeline/dates.py:318` | Delete; `deadline_from`/`extract_dates` are the live paths (`tests/test_dates.py:5`). |
| `within_days` | `placement_pipeline/src/placement_pipeline/dates.py:334` | Delete. |
| `normalize_table_text` | `placement_pipeline/src/placement_pipeline/normalize.py:302` | Delete. |
| `optional` | `placement_pipeline/src/placement_pipeline/normalize.py:316` | Delete. |
| `fetchAdminJobCount` | `frontend/src/services/adminService.ts:148` | Delete; superseded by `getOverview():114`. |
| `startJobSync` | `frontend/src/services/adminService.ts:344` | Delete; `runScript():334` covers it. |
| `startGmailSync` | `frontend/src/services/adminService.ts:349` | Delete. |
| `startOfferSync` | `frontend/src/services/adminService.ts:354` | Delete. |
| `deleteGmail` | `frontend/src/services/adminService.ts:359` | Delete. |
| `deletePlacedStudents` | `frontend/src/services/adminService.ts:364` | Delete. |
| `deleteAllJobs` | `frontend/src/services/adminService.ts:409` | Delete. |

> The six `start*` / `delete*` helpers are **not** the live admin path. Every
> POST/DELETE console action goes through `COMMAND_FOR` (`adminService.ts:299`)
> + `runScript()` (`:334`); the six helpers are older one-off wrappers left
> behind when the console was unified onto `runScript`.

### Borderline / dead-import (flag, don't delete blindly)

- `placement_pipeline/scripts/phase1_regression.py:68` imports `_NullHandle`
  from `scripts.run_backend_validation`, but its own `class _NullHandle` at
  `:129` shadows it; the module uses the local one at `:349`. Remove the name
  from the import.
- `placement_pipeline/app/classifiers/__init__.py:3,5` re-exports
  `TaxonomyResult` in `__all__`; nothing imports it from the package root (all
  callers use `app.classifiers.taxonomy`). The class itself is USED
  (`taxonomy.py:82`).
- `placement_pipeline/app/gmail/__init__.py:3,9-10` re-exports
  `GmailAuth`/`GmailAuthError`; live importers use `app.gmail.auth` directly
  (`app/api/gmail.py:14`, `app/container.py:8`, `app/gmail/client.py:20`).

---

## 3. Entry points

### FastAPI — live `app/`, prefix `/api` via `app/api/__init__.py:7`, mounted `app/main.py:39`

`app = create_app()` at `app/main.py:57` — run as `uvicorn app.main:app`.

| Method | Path | Defined at |
|---|---|---|
| GET | `/health` | `main.py:41` |
| GET | `/api/sync/status` | `api/status.py:16` |
| GET | `/api/processing/status` | `api/status.py:26` |
| POST | `/api/gmail/sync` | `api/gmail.py:33` |
| POST | `/api/gmail/process-pending` | `api/gmail.py:87` |
| POST | `/api/gmail/messages/{message_id}/process` | `api/gmail.py:129` |
| GET | `/api/gmail/messages` | `api/messages.py:18` |
| GET | `/api/gmail/messages/{message_id}` | `api/messages.py:56` |
| GET | `/api/companies` | `api/companies.py:19` |
| GET | `/api/companies/{company_id}/funnel` | `api/companies.py:53` |
| GET | `/api/placements` | `api/placements.py:18` |
| GET | `/api/placements/summary` | `api/placements.py:51` |
| GET | `/api/opportunities` | `api/opportunities.py:21` |

### Legacy FastAPI — `src/placement_pipeline/api/app.py`, `app = FastAPI()` (`:32`)

10 routes: `/` `:114`, `/companies` `:123`, `/companies/{name}/funnel` `:156`,
`/offers` `:195`, `/offers/summary` `:244`, `/shortlists` `:287`,
`/opportunities` `:332`, `/students/{roll_no}` `:377`,
`/emails/{email_id}` `:423`, `POST /sync` `:443`.
Run as `placement_pipeline.api.app:app` (README:387). Exercised by tests only
(`tests/test_api.py:9`).

### CLI / scripts (`if __name__ == "__main__"`)

`run_validation.py:371`, `run_backend_validation.py:634`, `corpus_seed.py:196`,
`phase0_diagnose.py:599`, `phase1_smoke_llm.py:156`, `phase1_regression.py:1045`,
`probe_rate_limits.py:82`, `probe_gemini_quota.py:65`,
`probe_gemini_models.py:58`, `compare_groq_models.py:98`, plus
`src/placement_pipeline/ingest.py:450`. Documented at README:251,259-261,384-387.

> `scripts/` has no `__init__.py`; cross-script imports
> (`run_backend_validation.py:58-59`, `phase1_regression.py:68`,
> `compare_groq_models.py:26`) rely on implicit namespace packages — they only
> work when CWD is `placement_pipeline/`.

### pytest

`pyproject.toml:27-28` — `testpaths = ["tests", "app/tests"]`.
10 legacy files (`test_{tables,parse,numbers,normalize,ingest,dedup,dates,company,classifier,api}.py`)
+ 9 app files (`test_{endpoints,taxonomy,golden_dataset,sync,processing,hybrid_llm,llm_router}.py`,
`conftest.py`, `fake_gmail.py`). Current status: **250 passed**.

### Frontend routes — `frontend/src/App.tsx:37-47`

| Path | Component | Page file |
|---|---|---|
| `/` | Dashboard | `src/pages/Dashboard/Dashboard.tsx` |
| `/jobs` | Jobs | `src/pages/Jobs/Jobs.tsx` |
| `/jobs/:jobId` | JobDetails | `src/pages/JobDetails/JobDetails.tsx` |
| `/placements` | Placements | `src/pages/Placements/Placements.tsx` |
| `/email-notices` | EmailNotices | `src/pages/EmailNotices/EmailNotices.tsx` |
| `/superset-notices` | SupersetNotices | `src/pages/SupersetNotices/SupersetNotices.tsx` |
| `/admin` | Admin | `src/pages/Admin/Admin.tsx` |
| `*` | NotFound | `src/pages/NotFound/NotFound.tsx` |

All 8 resolve to existing files. Every internal `to=`/`href=` target validated:
`ClientSidebar.tsx:16-20`, `JobDetails.tsx:50`, `EmailNotices.tsx:79`,
`NotFound.tsx:13`, `JobHeader.tsx:35`, `Dashboard.tsx:174,187,245,246`,
`SupersetNotices.tsx:63` — all match a registered route.
npm scripts: `dev` / `build` / `preview` only.

### ASP.NET — 6 controllers, 37 actions

- `PlacementController.cs:32,76`
- `NoticeController.cs:19,66`
- `DashboardController.cs:21`
- `AdminController.cs:60,83,114,134,176,212,250,261,299,309,355,401,441,508,546`
- `JobController.cs:23,64,110`
- `GmailController.cs:41,84,130,165,193,229,278,319,366,386,438,585,635,676`

`Program.cs:30-145` registers every service interface with its implementation
(incl. `GmailSyncService : IGmailService`) — no orphan DI.

---

## 4. Stale callers / broken references

- **Stale import:** `scripts/phase1_regression.py:68` — `_NullHandle` imported
  then shadowed by the local class at `:129`.
- **Dead re-exports:** `app/classifiers/__init__.py:3,5`;
  `app/gmail/__init__.py:3,9-10`.
- **SCSS:** 60 `import './X.scss'` statements; all 60 resolve to a sibling
  file. No missing, no orphan `.scss`.
- **TS/TSX orphans:** none — all 90 `src/**/*.{ts,tsx}` files are reachable
  from `main.tsx` → `App.tsx`.
- **Backend import graph:** no references to nonexistent modules.

---

## 5. TODO / FIXME / HACK / XXX inventory

**Zero.** A word-boundary regex over `*.{py,ts,tsx,js,jsx,cs,scss,md,json}`
returned no matches; every apparent "HACK" hit is a substring of the domain
term `HACKATHON` (e.g. `app/tests/test_taxonomy.py:129
test_hackathon_kind_maps_to_hackathon`).

---

## 6. Test map

| Test file | Covers |
|---|---|
| `tests/test_normalize.py` | legacy `normalize` |
| `tests/test_parse.py` | `parse_offer/opportunity/shortlist/util`, `tables` |
| `tests/test_numbers.py` | `numbers` |
| `tests/test_dates.py` | `dates` |
| `tests/test_company.py` | `company` |
| `tests/test_classifier.py` | `classifier` |
| `tests/test_dedup.py` | `dedup` |
| `tests/test_ingest.py` | `db`, `dedup`, `ingest`, `models` |
| `tests/test_tables.py` | `tables`, `normalize.prepare_body` |
| `tests/test_api.py` | `api/app.py`, `db.connect` |
| `app/tests/conftest.py` | fixtures (`configure` `:67,69`; `set_client_factory` `:115`) |
| `app/tests/test_endpoints.py` | all `/api` GET routes + health/status envelopes |
| `app/tests/test_sync.py` | `POST /gmail/sync` (inserts, idempotency, quota abort, attachments) |
| `app/tests/test_processing.py` | extractors, events, idempotent processing, error isolation |
| `app/tests/test_taxonomy.py` | `classify_taxonomy` incl. 14-value exhaustiveness (`:252`) |
| `app/tests/test_hybrid_llm.py` | LLM hybrid gate in `processing_service` + `normalize_roll` |
| `app/tests/test_llm_router.py` | `llm/router.py`, `llm/prompt.py`, `llm/schema.py`, config LLM parsing |
| `app/tests/test_golden_dataset.py` | golden corpus, reprocess idempotency |

### Uncovered production modules (gaps)

- `app/gmail/auth.py` — `GmailAuth` (`:66`) is never instantiated in a test;
  only production code references it (`app/gmail/__init__.py`, `client.py:20`,
  `container.py:31`, `api/gmail.py:14`).
- `app/gmail/client.py` — the real `GmailClient` (`:48`) is replaced by
  `FakeGmailClient` (`app/tests/fake_gmail.py`); only `GmailApiError` is
  imported by tests (`fake_gmail.py:15`). `is_quota_error` (`:41`) is never
  asserted directly.
- `app/classifiers/llm_fallback.py` — `extract_funnel_counts` (`:78`) is
  imported only by `processing_service.py:48` (`:158`, gated by
  `settings.llm_enabled`); no test references the module.
- `app/api/gmail.py:134 gmail_process_message` single-message success path —
  `test_endpoints.py:170` covers validation guards only.
- `app/utils/logging.py` (`setup_logging`, `JsonFormatter`, `log_event`) — no
  assertions.
- `scripts/*` — all 10 files untested (only `run_backend_validation.GOLDEN` /
  `_evaluate` are reused, by `phase1_regression.py` and
  `compare_groq_models.py`).

---

## 7. Legacy `src/placement_pipeline` liveness per module

| Module | Status | Evidence |
|---|---|---|
| `config.py` | **LIVE (direct)** | `app/config.py:19` (`PROJECT_ROOT`); `scripts/phase0_diagnose.py:50`, `probe_rate_limits.py:21` |
| `models.py` | **LIVE (direct)** | `app/classifiers/taxonomy.py:17`, `app/extractors/*.py`, `app/parsers/email_adapter.py:8`, `app/services/processing_service.py:46` |
| `normalize.py` | **LIVE (direct)** | `app/repositories/email_repo.py:12` (`prepare_parts` `:21`), `app/extractors/{evidence,opportunities,offers,shortlists}.py` |
| `dedup.py` | **LIVE (direct)** | `app/repositories/email_repo.py:11` (`cluster_key` `:29`), `app/services/processing_service.py:44` |
| `ingest.py` | **LIVE (direct)** | `app/services/processing_service.py:45` (`extract_email` `:45,147`); own `__main__` `:450` |
| `classifier.py` | LIVE (transitive via `ingest`) | `ingest.py:35` |
| `company.py` | LIVE (transitive) | `ingest.py:36`, `parse_shortlist.py:29`, `parse_opportunity.py:26`, `parse_offer.py:27` |
| `dates.py` | LIVE (transitive) | `ingest.py:37`, `parse_util.py:9`, `parse_offer.py:28` |
| `numbers.py` | LIVE (transitive) | `parse_offer.py:30` |
| `parse_offer.py` | LIVE (transitive) | `ingest.py:42` |
| `parse_opportunity.py` | LIVE (transitive) | `ingest.py:43` |
| `parse_shortlist.py` | LIVE (transitive) | `ingest.py:44` |
| `parse_util.py` | LIVE (transitive) | `parse_shortlist.py:32`, `parse_opportunity.py:29`, `parse_offer.py:31` |
| `tables.py` | LIVE (transitive) | `ingest.py:45` (`extract_students`) — only reachable through `ingest.extract_email` |
| `db.py` | **TEST-ONLY + partly DEAD** | live only via `ingest.py:38` and `api/app.py:29` (itself tests-only); `init_db` / `iter_extractions` DEAD |
| `api/app.py` | **TEST-ONLY** | imported only by `tests/test_api.py:9`; README:387 documents it as an alternate server |
| `__init__.py` | USED (package marker) | — |

**Net:** 14 of 17 legacy modules are load-bearing for the live `app/` package —
only `api/app.py` is tests-only, and `db.py` is reachable only through `ingest`
(itself live) plus tests. **Do not delete the legacy package.**
