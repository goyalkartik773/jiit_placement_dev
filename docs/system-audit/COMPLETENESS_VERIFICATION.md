# Completeness Verification

Reconciliation of what exists in production vs what this documentation set covers. Captured 2026-11-12.

---

## 1. Database objects

| Object class | Discovered | Documented | Where | Undocumented |
|--------------|-----------:|-----------:|-------|-------------:|
| Schemas | 3 | 3 | `DATABASE_OVERVIEW.md` | 0 |
| Tables (`public`) | 34 | 34 | `COMPLETE_TABLE_CATALOG.md` | 0 |
| Tables (`hist`) | 11 | 11 | `COMPLETE_TABLE_CATALOG.md` | 0 |
| Tables (`app_test`) | 10 | 10 | `COMPLETE_TABLE_CATALOG.md` (parity-verified) | 0 |
| **Tables total** | **55** | **55** | — | **0** |
| Columns (`public`) | 398 | 398 | catalog, one row each | 0 |
| Columns (`hist`) | 99 | 99 | catalog, one row each | 0 |
| **Columns total (public+hist)** | **497** | **497** | — | **0** |
| Columns (`app_test`) | 138 | 138 | verified identical names/counts to `public` | 0 |
| Primary keys | 40 | 40 | catalog "Keys / checks" | 0 |
| Foreign keys | 18 | 18 | catalog + `TABLE_RELATIONSHIPS.md` | 0 |
| Unique constraints | 2 | 2 | catalog | 0 |
| CHECK constraints | 3 | 3 | catalog | 0 |
| NOT NULL constraints | 204 | 204 | catalog "Nullable" column | 0 |
| Indexes | 110 | 110 | catalog (PK in keys, rest listed, uniqueness labelled) | 0 |
| Sequences | 3 | 3 | `DATABASE_OVERVIEW.md` | 0 |
| Functions | 72 (71 names, 1 overload) | 72 | `POSTGRES_FUNCTION_CATALOG.md` | 0 |
| Views / materialised views | 0 | — | — | — |
| Triggers | 0 | — | — | — |
| RLS policies | 0 | 0 | `SECURITY_AND_DATA_QUALITY.md` | 0 |
| Login roles | 1 (`postgres`) | 1 | `SECURITY_AND_DATA_QUALITY.md` | 0 |
| Extensions | 2 | 2 | `DATABASE_OVERVIEW.md` | 0 |
| Table/column comments | 1 (app_test) | noted | `DATABASE_OVERVIEW.md` | 0 |

### Function coverage by group

| Group | Count | Functions |
|-------|------:|-----------|
| Live read APIs | 20 | admin overview, count, dashboard, jobs, job detail, company placements, student search, branch stats, placed students, notices, email notices ×2, gmail ×3, review queue, script runs, legacy ×3 |
| Historical APIs | 12 | `fn_api_hist_*` ×6, `fn_hist_*` ×6 |
| Ingestion writes | 13 | insert ×3, update status, save extraction, post job ×7, post notice |
| Derivation / sync | 4 | sync v1/v2, offer-sync changes, branch/campus refresh |
| Admin / worker / deletes | 15 | 3 deletes, script-run ×4 (incl. overload), worker ×8 |
| Pure helpers | 8 | roll ×4, norm ×2, role score, `t_jsonparam` |
| **Total** | **72** | — |

---

## 2. Application objects

| Object class | Discovered | Documented | Where | Residual |
|--------------|-----------:|-----------:|-------|----------|
| Controllers | 11 | 11 | `API_DOCUMENTATION.md` | 0 |
| HTTP routes | 50 (48 deployed) | 50, deployment status marked | `API_DOCUMENTATION.md` | 0 |
| Auth schemes | 1 (JWT bearer) | 1 | `SESSION_ARCHITECTURE.md` | 0 |
| Background workers | 3 (`imap`, `matching`, `superset`) | 3 | `BUSINESS_LOGIC.md`, `DATA_FLOW_ARCHITECTURE.md` | 0 |
| Seasons | 2 (`202627`, `202526`) | 2 | all docs | 0 |
| DB functions called by controllers | 27 distinct | 27 | API → function mapping | 0 |
| `public` tables written by the API | 12 | 12 | function catalog §G | 0 |
| Python pipeline modules | 127 `.py` files | module/flow level (entrypoint, watcher, sync, schemas, tests) | `BUSINESS_LOGIC.md` | per-file internals not documented |
| Backend `.cs` files | 86 | 14 read in depth; all public surfaces covered | API/business/session docs | private helpers not individually documented |
| Backend service/interface files | 51 | behavioural ones covered | `BUSINESS_LOGIC.md` | DTO-only/interface files not itemised |

The database and HTTP surface are **fully enumerated**. The code coverage is behavioural rather than file-by-file; `DOCUMENTATION_GAPS.md` states exactly which modules were not read line-by-line.

---

## 3. Cross-checks performed

| Check | Result |
|-------|--------|
| Table count in `pg_class` vs catalog headings | 34 / 11 / 10 — match |
| Column rows in dump vs catalog rows | 398 + 99 = 497 — match |
| `app_test` column names vs `public` | **0 differences** (query returned 0 rows) |
| Function list vs function catalog entries | 72 vs 72 |
| Index list vs catalog | 99 public + 11 hist = 110 |
| Constraint list vs catalog | 267 rows = 40 PK + 18 FK + 2 U + 3 CHECK + 204 NOT NULL |
| Controller count vs route table | 11 controllers, 50 routes |
| Every route's DB function exists in the function list | yes (27 distinct) |
| Season isolation | no `hist` reference in live functions; no `public` reference in `hist` functions |
| FK orphan checks (3 pairs) | 0 orphans |
| Claims of "no views/triggers/RLS" | confirmed by catalog queries |
| Chatbot deployment status | files untracked ⇒ not deployed |
| Ingest fix deployment status | files modified ⇒ not deployed |

---

## 4. Documentation artefacts

| Required file | Present | Lines (approx.) |
|---------------|:-------:|----------------:|
| `README.md` | yes | 65 |
| `DATABASE_OVERVIEW.md` | yes | 134 |
| `COMPLETE_TABLE_CATALOG.md` | yes | 1,369 |
| `TABLE_RELATIONSHIPS.md` | yes | 147 |
| `POSTGRES_FUNCTION_CATALOG.md` | yes | 435 |
| `API_DOCUMENTATION.md` | yes | 303 |
| `BUSINESS_LOGIC.md` | yes | 253 |
| `DATA_FLOW_ARCHITECTURE.md` | yes | 284 |
| `CHATBOT_KNOWLEDGE_MAP.md` | yes | 149 |
| `SESSION_ARCHITECTURE.md` | yes | 180 |
| `SECURITY_AND_DATA_QUALITY.md` | yes | 151 |
| `DOCUMENTATION_GAPS.md` | yes | 110 |
| `COMPLETENESS_VERIFICATION.md` | yes (this file) | 126 |

All 12 required files exist, plus this verification report.

---

## 5. Reconciliation statement

* **Every schema object that exists is documented**: 3 schemas, 55 tables, 497 live/archive columns (+138 mirrored), 72 functions, 110 indexes, 267 constraints, 3 sequences.
* **Every HTTP route in the deployed build is documented** (48), plus the 2 chatbot routes that exist only in the working tree, explicitly marked as not deployed.
* **No object was invented**: all names, columns, keys and counts come from live catalog queries or the source.
* **No production data was modified** in producing this set: only `SELECT` queries were executed.
* **No credentials, connection strings, tokens, private addresses or student PII** appear in this set.

### Residual documentation risk

1. Python extraction/classification internals (127 files) are documented at the flow level only.
2. Four large analytics functions are described at rule level, not predicate-by-predicate.
3. The frontend was not audited.
4. Backup restore, monitoring and forwarded-header configuration are unverified.
5. Counts are a 2026-11-12 snapshot and will drift.

These are recorded in `DOCUMENTATION_GAPS.md` and do not affect the completeness of the schema/API inventory.
