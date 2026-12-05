# Documentation Gaps

## 1. Gaps inherited from the source audit

`DOCUMENTATION_GAPS.md` explicitly lists these limits:

| Area | What is known | What is missing |
|---|---|---|
| `GaAnalyticsService.cs` (943 lines) | endpoint contracts, caching, failure shapes, credential handling | exact GA4 metric/dimension allow-lists, report-building internals, quota handling |
| `HistoricalImportService.cs` (741 lines) | snapshot layout, tables written, validation/logging contract | per-CSV column mapping and cleaning rules, duplicate policy per table |
| `ImapWorkerHost.cs` (1,290 lines) | spawn/stop/reconcile protocol, timeouts, status polling | internal health scoring, exact restart backoff, adopted-process logic |
| Old chatbot service/parser (763 lines) | scope contract, answer kinds, data sources, LLM policy | exact intent grammar, per-intent edge cases, guard heuristics |
| `EmailExtractionService` / validation | destination tables, provider/model config, validation stage | prompt text, acceptance thresholds, per-field fallbacks |
| Four largest analytics functions | rules/tables/return contracts | exact ORDER BY tie-breakers and every filter predicate were summarised, not transcribed |
| Frontend SPA | routes/consumers inferred from controllers | token storage, SSE auth, season selector, response parsing, UI gating |
| `AdminScriptRunner` / deletes | lifecycle, counters, functions called | exact step ordering and per-step timeout values |

**Impact:** answers about what the system does are reliable. Answers about why a specific email was classified a certain way, or how a specific CSV cell was cleaned, are not supported by this source set.

## 2. Gaps specific to this KB

1. **app_test types.** The source verifies 10 tables and 138 column names/counts identical to `public`, but does not capture per-column types/nullability. The KB marks them `DOCUMENTED (mirror parity)` and does not claim type identity.
2. **Some legacy signatures.** `fn_api_select_studentplacements_v001(...)` and legacy stats/summary argument lists are elided. Exact invocation is UNKNOWN.
3. **Value vocabularies.** `jobs.status`, `emails.classification`, `emails.processing_status`, `shortlist_events.stage`, `student_placement_events.event_type/normalized_status`, `admin_script_runs.status/run_trigger`, `offers.method/ctc_basis` are not exhaustively enumerated. The KB lists only observed/documented values and marks the rest UNKNOWN.
4. **Funnel counts semantics.** `funnel_counts.round_name/round_order/count/evidence` are described by names and the read function; the writer was not read line-by-line. Treat field meaning as INFERRED.
5. **Archive normalisation.** `hist.companies.company_key` and the display `company` fields in `hist.offers`/`hist.placed_students` have no FK. The exact archive normalisation rule is not fully documented.
6. **`hist.offers.matched_job_id`.** The column name suggests a link to `hist.jobs.job_id`, but no relationship or function contract confirms it. Marked LOW-confidence INFERRED; validate before use.
7. **Admin run ↔ log link.** `admin_worker_logs.run_id` is a text field with no FK. The docs do not define a reliable join to `admin_script_runs.id`; do not claim one.
8. **Function internals.** The four largest analytics functions were summarised, not transcribed. Exact tie-breakers/filters may differ from the KB's simplified SQL.
9. **No row-level validation.** No SQL was executed. Row counts, cardinalities and distributions are snapshot facts, not current guarantees.
10. **Old chatbot docs.** `docs/CHATBOT.md` and `docs/CHATBOT_QA_REPORT.md` describe a chatbot that was later removed. They are historical; do not use them as current implementation documentation.
11. **PII.** The audit docs deliberately avoid real PII. The KB likewise contains no real student emails/phones/rolls; examples use placeholders.

## 3. What the KB deliberately refuses to guess

- That a missing eligibility row means “eligible”.
- That `jobs.status='Active'` alone means “open”.
- That `COUNT(*)` on placements equals unique students.
- That `jobs.package` and `offers.ctc_total` share a unit.
- That company raw-name equality is canonical identity.
- That a shortlist/rejection event is a final outcome.
- That `hist` and `public` rows can be unioned.
- That `jobskills` has skills (it is empty).
- That an application/registration/rejection-reason table exists.
- That a placement probability can be predicted.
