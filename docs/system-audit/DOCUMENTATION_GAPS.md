# Documentation Gaps

Everything below is **not** covered at the stated confidence level. Nothing in the rest of the set depends on these being true; where a gap affects an answer, the affected document says so.

Inspection date: 2026-11-12.

---

## 1. Deployment boundary (confirmed, not a gap)

Two pieces of work were **not** in the deployed image and are therefore excluded from "live behaviour" claims:

1. **Chatbot** — `backend/Controllers/ChatController.cs`, `backend/Models/Chatbot/`, `backend/Services/Chatbot/` and the chatbot registrations in `Program.cs` are **untracked**. `/api/chat` and `/api/chat/capabilities` are not served in production.
2. **IMAP per-group reconcile fix** — `imap_watcher.py`, `sync_service.py`, `schemas/sync.py` and the watcher test are **modified but undeployed**. Production still uses the global 500-message sweep budget.

Both are documented as *design / working tree* and are the subject of the pending release.

---

## 2. Source that was not read line-by-line

| Area | What was covered | What is missing |
|------|------------------|-----------------|
| Python pipeline (127 `.py` files) | entrypoint, watcher lifecycle, reconcile handshake, table destinations, the four modified files | classification thresholds, extraction prompts, clustering/dedup algorithm, retry/backoff, queue/concurrency model, per-group query construction |
| `GaAnalyticsService.cs` (943 lines) | endpoint contracts, caching, failure shapes, credential handling | exact GA4 metric/dimension allow-lists, report-building internals, quota handling |
| `HistoricalImportService.cs` (741 lines) | snapshot layout, tables written, validation/logging contract | per-CSV column mapping and cleaning rules, duplicate policy per table |
| `ImapWorkerHost.cs` (1,290 lines) | spawn/stop/reconcile protocol, timeouts, status polling | internal health scoring, exact restart backoff, adopted-process adoption logic |
| `ChatbotService` / `ChatbotQueryParser` (763 lines) + guard | scope contract, answer kinds, data sources, LLM policy | exact intent grammar, per-intent edge cases, guard heuristics |
| `EmailExtractionService` / `EmailValidationService` | destination tables, LLM provider/model config, validation stage | prompt text, acceptance thresholds, per-field fallbacks |
| Four largest analytics functions (`branch_stats`, `company_placements`, `student_search`, `email_notices`) | rules, tables, return contracts | exact `ORDER BY` tie-breakers and every filter predicate were summarised, not transcribed |
| Frontend SPA | routes/consumers inferred from controllers | token storage, SSE authentication mechanism, season selector, response parsing, UI gating |
| `AdminScriptRunner` / `AdminDeleteScripts` | run lifecycle, counters, functions called | exact step ordering and per-step timeout values |

**Impact:** answers about *what the system does* are reliable; answers about *why a specific email was classified a certain way* or *how a specific CSV cell was cleaned* are not supported by this set.

---

## 3. Runtime / configuration not verified

| Item | Why it matters | Status |
|------|----------------|--------|
| OAuth `state` parameter | CSRF protection on the Gmail consent flow | controller shows no state round-trip; `GetAuthorizationUrl` internals unverified |
| `ForwardedHeaders` / real client IP | chatbot rate limiting and any IP-based logic behind Caddy | not verified |
| Backup destination, retention, restore test | disaster recovery | cron exists (02:15 UTC); content/restore unverified |
| Monitoring / alerting | outage detection | none found in the compose stack; external monitoring unknown |
| Caddy configuration beyond routing | security headers, compression, request limits | `Caddyfile` skimmed, not fully audited |
| Exact environment values | deployment reproducibility | deliberately not captured (secrets) |
| Image digests | supply-chain pinning | tags observed (`production-<sha>`); digests not checked |
| `run-now` for matching/superset | whether it triggers immediately or at next tick | inferred from supervisor design |
| Cron entries beyond DuckDNS + backup | other host automation | only the two known entries were audited |
| Gmail token file contents/expiry | ingestion continuity | file presence known; token internals not read |
| DB connection-string user | least privilege | `pg_stat_activity` shows `postgres`; the literal string was not read |

---

## 4. Data checks not performed

| Check | Status |
|-------|--------|
| Orphans for the other 15 FKs / all logical joins | not run (only 3 pairs checked, all clean) |
| Duplicate canonical emails per cluster | not checked |
| `offers` / `offer_students` duplicate risk on re-extraction | not checked (depends on pipeline semantics) |
| `student_branch_campus` coverage of all observed rolls | not computed |
| `jobeligibilities` rows pointing at vanished `sysjobuuid` | not checked |
| Referential integrity inside `hist` (no FKs) | not checked |
| Distribution of `jobs.status` values | not profiled |
| Package-unit consistency across `jobs.package` vs `offers.ctctotal` | not profiled |
| Row-level content of `hist.import_log` (2 rows) | not read |
| Row-level content of `emailextractions` (24 rows) | not read (would contain PII) |
| `funnel_counts` field semantics | inferred from names, not from the writer |
| Data freshness lag per table | not measured |
| Query plans / index usage | not analysed |

Deliberately **not** done: no `ANALYZE`, no `VACUUM`, no DDL, no writes, no row exports, no PII sampling.

---

## 5. Claims that are inferred rather than verified

These are labelled as such where they appear, and repeated here for traceability:

* `app_test` is a pytest scratch schema that mirrors `public` (column **names and counts** are now verified identical; its *use* by tests is inferred from the name and test layout).
* The `pipeline` compose service is optional/not running (only four containers were observed running).
* `jobskills` is empty because Superset supplies no skills (emptiness verified; the cause is inferred).
* `companies` duplicates can arise from normalisation (unique key is the raw name, not the canonical key) — structural inference.
* `offers`/`offer_students` duplication on re-extraction — inference from the absence of a unique constraint.
* Worker restart backoff details — inferred from the supervisor code structure.
* The 2025-26 archive is a one-off snapshot from a CSV/raw folder (provenance documented only by the importer's interface).

---

## 6. Time sensitivity

* All counts (rows, sizes) are as of **2026-11-12**; ingestion changes them continuously.
* The mapping table is rebuilt every 10 minutes, so placement counts can change between two reads.
* `admin_worker_logs` grows by design.
* The archive (`hist`) is static unless an import is run.

Any answer that quotes a count must carry its as-of timestamp.

---

## 7. What would close the biggest gaps

1. Read the Python extraction/classification modules and the dedup logic.
2. Confirm the OAuth `state` handling and forwarded-header configuration.
3. Verify a backup restore and record RPO/RTO.
4. Run the remaining orphan checks and the duplicate-canonical check.
5. Audit the frontend's token and SSE handling.
6. Deploy (or archive) the chatbot and the reconcile fix, then re-verify the affected sections.
