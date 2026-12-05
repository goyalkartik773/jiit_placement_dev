# JIIT Placement Alerts — System Documentation

Implementation-level documentation of the **live production backend** and its **PostgreSQL database** (both seasons), written to be the knowledge base for an AI chatbot answering questions about this system.

**Inspection timestamp:** 2026-11-12, ~06:50–07:40 UTC
**Target:** production stack on `jiitplacements.duckdns.org` (container `jiit-placement-db-1`, database `jiit_placement`, PostgreSQL 18.6).
**Method:** live catalog queries (`pg_class`, `pg_attribute`, `pg_constraint`, `pg_indexes`, `pg_proc`, `pg_stat_*`), full dumps of all 72 application functions, and a complete read of the backend source tree at `HEAD` (`b69188b`), which is the code the deployed image `production-31d2dcd…` was built from.

### Deployed vs working tree (important)

At inspection the working tree held uncommitted work. This set is explicit about the boundary:

| Item | State | How it is documented |
|------|-------|----------------------|
| Chatbot (`ChatController`, `Models/Chatbot/`, `Services/Chatbot/`, `Program.cs` DI, `docs/CHATBOT*.md`) | **Untracked — NOT in the deployed image** | marked *designed / working tree*, never described as live |
| IMAP per-group reconcile fix (`imap_watcher.py`, `sync_service.py`, `schemas/sync.py`, tests) | **Modified — NOT deployed** | the deployed (defective) behaviour is described, with the pending fix called out |
| Everything else | Deployed | described as live |

The deployed image also contains the uncommitted-free parts of `Program.cs`; the only local diff there is chatbot registration, so all non-chatbot wiring described here matches production.

---

## What this set contains

| File | Contents |
|------|----------|
| `README.md` | This file — scope, method, confidence rules, reading order |
| `DATABASE_OVERVIEW.md` | Server, schemas, roles, extensions, settings, sizes, access model, season model |
| `COMPLETE_TABLE_CATALOG.md` | Every table and every column, with keys, checks, indexes, row counts and purpose |
| `TABLE_RELATIONSHIPS.md` | ER diagrams, real FKs, logical joins that are *not* FKs, orphan-check results |
| `POSTGRES_FUNCTION_CATALOG.md` | All 72 functions: signature, return shape, tables read/written, internal logic, callers |
| `API_DOCUMENTATION.md` | All 11 controllers / 50 routes (48 live; the 2 `/api/chat` routes are not deployed): auth, parameters, response envelope, DB function behind each |
| `BUSINESS_LOGIC.md` | Ingestion, extraction, matching, eligibility, seasons, deletions, worker supervision |
| `DATA_FLOW_ARCHITECTURE.md` | End-to-end diagrams: services, mail → answers, write paths, cron/deploy |
| `CHATBOT_KNOWLEDGE_MAP.md` | Question → table/function/endpoint matrix, answerability limits |
| `SESSION_ARCHITECTURE.md` | Admin JWT, revocation, worker state, SSE, chatbot rate limiting; no student accounts |
| `SECURITY_AND_DATA_QUALITY.md` | Verified security posture, PII exposure, data-quality findings |
| `DOCUMENTATION_GAPS.md` | What could not be verified and why |
| `COMPLETENESS_VERIFICATION.md` | Discovered-vs-documented object counts and residual gaps |

## Reading order

1. `DATABASE_OVERVIEW.md` — the shape of the system.
2. `DATA_FLOW_ARCHITECTURE.md` — how data moves.
3. `COMPLETE_TABLE_CATALOG.md` + `TABLE_RELATIONSHIPS.md` — the data model.
4. `POSTGRES_FUNCTION_CATALOG.md` — where all behaviour actually lives.
5. `API_DOCUMENTATION.md` + `BUSINESS_LOGIC.md` — the application layer.
6. `CHATBOT_KNOWLEDGE_MAP.md` — what can be answered.
7. `SECURITY_AND_DATA_QUALITY.md`, `DOCUMENTATION_GAPS.md`, `COMPLETENESS_VERIFICATION.md`.

## Confidence rules used throughout

* **Verified** — read directly from the live catalog, a full function definition, or the deployed source. No hedging.
* **Inferred** — derived from naming/structure and stated as such. Never presented as fact.
* **Not verified** — explicitly listed in `DOCUMENTATION_GAPS.md`.

Row counts are exact `count(*)` at the inspection timestamp. Sizes are `pg_total_relation_size`. Counts drift as ingestion runs; treat them as of 2026-11-12.

## Safety / redaction

This documentation **contains no credentials, tokens, connection strings, private addresses or student PII**. Where the system uses a secret, only the configuration key name is recorded. Column lists are metadata only; no row values were exported. The one exception is intentionally coarse: aggregate counts (e.g. "550 mappings") are included because they are non-identifying and needed to explain behaviour.

## One-paragraph executive summary

The system is a .NET 10 API over PostgreSQL 18 plus a Python mail-ingestion worker. All database access goes through **PL/pgSQL functions** (`public.fn_api_*`), which return JSON text; there is no ORM, no view, no trigger. Two seasons exist: live `202627` in schema `public`, archived `202526` in schema `hist`; they are physically isolated and never joined. Five Gmail source groups feed the watcher, which extracts placements into an event model (`emails` → `offers` / `offer_students` → `job_placed_students`) and a Superset sync fills the job/notice catalogue. The public UI reads placements and jobs; an admin JWT gates sync/delete/worker control; a separate anonymous chatbot answers from the same public functions.
