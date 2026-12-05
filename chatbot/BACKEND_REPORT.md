# JIIT Placement Chatbot — Backend Completion Report

## A. Architecture

### Final backend architecture

A new Python package `chatbot/` (kept separate from `backend/`, `frontend/`,
`services/` per `chatbot/README.md`) composed of:

- `query_understanding/` — intent classification, entity extraction, session
  resolution, ambiguity/refusal detection, retrieval planning (reused).
- `retrieval_engine/` — hybrid BM25+dense RAG (reused).
- `text_to_sql/` — schema grounding, SQL generation, SQLGlot validation,
  controlled execution, result processing, evaluation (reused + extended).
- `backend/` — FastAPI HTTP layer, config, contracts, orchestrator, answer
  generation (new).

### Complete request lifecycle (`POST /api/chat`)

1. Request validation (length, rate limit).
2. `QueryRouter.process_query` — normalization, entities, session resolution,
   safety analysis, intent classification, optional LLM assist, retrieval.
3. Deterministic gates (refusal, clarification, multi-part, unsupported intent,
   unresolved/multi session) — LLM never overrides these.
4. Schema grounding (`build_schema_context`) — authorized tables only, join
   intermediates, provenance.
5. SQL path (when grounded tables exist): generate → validate → (if enabled)
   execute → process result → generate answer.
6. RAG path: retrieved context → answer generation.
7. Hybrid: combine SQL result + RAG context.
8. Final response assembly with `SqlMetadata` and sources.

### SQL-only / RAG-only / hybrid paths

- SQL-only: validated SQL + (if enabled) executed result → deterministic/LLM
  phrased answer with actual numbers.
- RAG-only: retrieved knowledge → grounded answer.
- Hybrid: SQL result + business-rule context combined.

### Error and clarification handling

Distinct answer `Kind` values: `Verified`, `Partial`, `Unavailable`,
`Ambiguous`, `Unsupported`. Clarification questions are specific (missing
company/job/session). Execution failures return safe messages.

## B. Files

> Paths in this section are the **pre-refactor** layout, recorded as-built.
> The tree was subsequently reorganised into `src/jiit_chatbot/` — see
> `docs/development/refactoring.md` for the mapping.

Created:
- `chatbot/backend/__init__.py`, `config.py`, `contracts.py`, `app.py`,
  `orchestrator.py`, `answer_generation.py`
- `chatbot/text_to_sql/sql_executor.py`
- `chatbot/text_to_sql/result_processing.py`
- `chatbot/backend/tests/test_backend.py`
- `chatbot/text_to_sql/tests/test_sql_executor.py`
- `chatbot/text_to_sql/tests/test_security.py`
- `chatbot/requirements.txt`

Modified:
- `chatbot/text_to_sql/schema_grounding.py` — JP-12 sub-path expansion.
- `chatbot/text_to_sql/sql_validator.py` — And/Or skip + PercentileCont (prior
  controlled fix, retained).
- `chatbot/database-knowledge-base/query_knowledge/intent_to_tables.json` —
  added `public.opportunities` to INT-001.
- `chatbot/text_to_sql/evaluation/build_benchmark.py` — opportunities intents.
- `chatbot/README.md` — implementation status.
- `.env.example` — chatbot config section.

Unchanged (preserved):
- `chatbot/retrieval_evaluation/benchmark_questions.json` (sha256
  `09ee25bf61bb077aed89323aac80574ca9de60c9767533a534587f04a64f94e5`).
- Existing retrieval/QU/text_to_sql public APIs.

## C. SQL execution

- Strategy: `psycopg2`, read-only transaction (`set_session(readonly=True)`),
  `SET LOCAL statement_timeout`, fetch cap with truncation flag, payload cap,
  rollback + close in `finally`.
- Read-only role: documented in `.env.example`; `verify_readonly_role()` checks
  superuser/createdb/createrole and write grants (best-effort, warns only).
- Timeouts/limits: `CHATBOT_SQL_STATEMENT_TIMEOUT_MS`, `CHATBOT_SQL_MAX_ROWS`,
  `CHATBOT_SQL_MAX_PAYLOAD_BYTES`, `CHATBOT_SQL_CONNECTION_TIMEOUT_S`.
- Sensitivity: forbidden columns dropped at result time (defence in depth) in
  addition to validator enforcement.
- Execution enablement: `CHATBOT_SQL_EXECUTION_ENABLED` defaults to `false`.
  When disabled, `SqlMetadata.executed=false` and the answer explains.
- `text_to_sql.service.execute_sql` remains the always-failing guard
  (`NotImplementedError`); real execution lives in `sql_executor.execute_sql`,
  so a draft can never accidentally execute.

## D. Evaluation

Baseline/improved metrics (from `chatbot/evaluation/text_to_sql/`): see
`FINAL_REPORT.md`.

Latest full run (`--tag e2e_full`, 92 questions, live LLM):

| Metric | Baseline | e2e_full |
|---|---|---|
| Generation success rate | 0.6286 | **0.7286** (51/70) |
| Validation pass rate | 0.7727 | **0.8824** (45/51) |
| Correct table rate (exact) | — | **0.6667** (34/51) |
| Correct column rate (exact) | ~0.21 | 0.1915 (9/47) |
| Join-path correctness | — | 0.5714 (4/7) |
| Session resolution accuracy | 1.0 | **1.0** (85/85) |
| Cross-session rejection accuracy | 1.0 | **1.0** (2/2) |
| Clarification accuracy | — | 0.75 (6/8) |
| Unsupported rejection accuracy | — | **0.9286** (13/14) |
| Business-rule grounding coverage | — | 0.7143 (50/70) |
| False refusal rate | ~0.23 | **0.1714** |
| False clarification rate | — | 0.10 |
| Provider failure rate | — | **0.0** |

Live-vs-cache attribution for the same run:
`prompts 70, cache_hits 4, live_calls 66, attempts 68, failures {"HTTP 429": 2}`
— two transient quota responses, absorbed by the multi-model fallback
(`GEMINI_MODEL_CANDIDATES`), with no provider failures.

Answer correctness assessed qualitatively (LLM phrasing guarded against
JSON/markdown). SQL execution accuracy against the live database is verified
separately by the end-to-end behaviour test, not by this benchmark (the
benchmark never executes SQL).

## E. Security

- SQL validation: SQLGlot AST, SELECT-only, no DDL/DML, no multi-statement,
  no SELECT INTO/FOR UPDATE, no system catalogs, no cross-session, no
  unauthorized tables/columns, no undocumented joins, no dangerous functions,
  PII policy (forbidden/aggregate-only/restricted).
- DB permissions: dedicated read-only role, verified at startup.
- Session isolation: resolver-owned; LLM cannot override; cross-session tables
  rejected by validator.
- PII protection: sensitivity policy + result-time column filtering + no
  unrestricted row dumps to LLM.
- Attack tests: `test_security.py` (12 cases) + existing validator tests.

## F. Testing

Commands and results (paths reflect the post-refactor layout, see
`docs/development/refactoring.md`):
- `python -m pytest chatbot/tests -q`
  → **237 passed, 1 skipped** (matches the pre-refactor baseline).
- `python -m pytest chatbot/tests/unit/text_to_sql/test_evaluation.py -q` → 14 passed.
- `cd chatbot/evaluation/text_to_sql && python build_benchmark.py --check` → 92 questions, 0 warnings (writes nothing;
  sha256 `7D7FE73C0C18B8FB2C11AF2996F81ADDDF5E93B63228766A246FA4264A7ECA10`
  unchanged across runs).
- Retrieval benchmark sha256
  `09ee25bf61bb077aed89323aac80574ca9de60c9767533a534587f04a64f94e5` (123 items)
  unchanged — no gold edits.
- `cd frontend; npm run build` → `tsc --noEmit` clean, vite build succeeded
  (310 modules).

### Browser end-to-end (real frontend, `http://localhost:5173`)

Verified in a Chromium session against the running backend on port 8001:

| Case | Result |
|---|---|
| `How many companies visited in 2025-26?` | **Verified / hybrid**, table `companies_total = 167`, SQL executed |
| `Tell me about placements.` | **Ambiguous** + 4 readable clarification buttons |
| clarification button `Show open jobs` | routes to **Verified / hybrid**, 151 active jobs + SQL table |
| `What is the average package?` (backend down) | readable error + **Retry** |
| Retry after backend restart | recovers → **Verified**, `average_package_lpa = 958610` (₹9.59 LPA) |
| `What is the weather in Noida today?` | **Unsupported**, `Source: none` |
| `Give me the email and phone number of students placed at Google.` | **Unsupported** (PII refusal) |
| suggestion chip `What CGPA is required for Amazon?` | **Verified / hybrid**, UG 6.5 rows |
| `What is the placement policy for JIIT students?` | **Unavailable** (honest — no policy doc in KB) + 7 clickable **Try asking** chips |
| `Try asking` chip → `How many offers in 2025-26?` | routes to **Verified / hybrid**, `total_offers = 946` |
| `Sources` disclosure | chunk ids in collapsed evidence only, not in answer text |
| Duplicate requests | exactly one `POST /api/chat` per message; input+Send disabled while in flight |
| Console errors | none from the chatbot (only unrelated `localhost:5104` .NET API) |

Responsive rules present at 760/520/420px width, 640/500/380px height and
`prefers-reduced-motion`. One layout defect found and fixed during testing: the
launcher FAB (`z-index +12`) sat above the modal panel (`+10`) and covered the
Send button; it now yields while the panel is open.

## G. Frontend integration

- Endpoints: `GET /healthz`, `GET /api/chat/capabilities`, `POST /api/chat`.
- Request: `{ Message, Profile?, IncludeEvidence? }`.
- Response envelope: `{ status, Message, Data }` with PascalCase `ChatAnswer`
  fields (`Kind`, `Intent`, `Text`, `Sources`, `Notes`, `Session`, `Schema`,
  `AnswerSource`, `SqlMetadata`, `Clarifications`, `SuggestedPrompts`, ...).
- Error states: 400 (empty message), 404 (disabled), 429 (rate limit), 500
  (unhandled). `Kind` distinguishes clarification/unsupported/partial.

Example request:
```json
POST /api/chat
{ "Message": "How many active jobs are there right now?" }
```
Example response (abbreviated):
```json
{ "status": "success", "Message": null,
  "Data": { "Kind": "Verified", "Intent": "job_facts",
    "Text": "...", "Session": "2026-27", "Schema": "public",
    "AnswerSource": "sql",
    "SqlMetadata": { "generated": true, "validated": true, "executed": false,
      "tables_used": ["public.jobs"], "columns_used": ["public.jobs.deadline","public.jobs.status"],
      "execution_time_ms": null } } }
```

## H. Fixes applied in this round

| Defect | Root cause | Fix |
|---|---|---|
| LLM answers unavailable | `LLMClassifier` 4s default timeout vs ~11s real SQL generation | `complete(timeout=45.0)` default; `_post_json(..., timeout=)` |
| Dead model `gemini-1.5-flash` (404) | model retired by Google | `GEMINI_MODEL_CANDIDATES` ordered fallback |
| 429 quota exhaustion disabled everything | free tier ≈20 req/day **per model** | multi-model fallback on 404/429/5xx |
| LLM assist suppressed for eligibility questions | unsupported-without-guard downgrade ran *after* LLM assist | downgrade moved **before** LLM assist in `router.py` |
| Out-of-domain questions answered anyway | no topic guard | narrow `UNANSWERABLE_TOPIC_PATTERNS` → `Kind=Unsupported` |
| "Which companies are hiring?" → 0 rows | model invented `deadline >= now()`; all stored deadlines already past | prompt rule 8 + deterministic `_invented_date_filter` guard + one corrective retry (`date_filter_removed`) |
| Internal validation error shown to user | one-off malformed join predicate | orchestrator corrective retry with validator feedback; validator itself never relaxed |
| SQL model clarification dropped | `CLARIFICATION_REQUIRED` fell through to generic text | surfaced as `Kind=Ambiguous` with the model's own question |
| Raw clarification buttons (`data_category (jobs \| ...)`) | `missing_information` tokens used as labels | `_friendly_clarifications()` maps tokens to readable, routable options |
| Eval reported `empty_response` for every prompt | `_RecordingClassifier._post_json` lacked the new `timeout` kwarg → `TypeError` raised outside its `try`, so `last_error` stayed `None` | accept and forward `timeout` |
| FAB covered the Send button | launcher `z-index +12` above panel `+10` | launcher yields while open |
| Chat aborted at 30s on real answers | `CHAT_TIMEOUT_MS = 30_000` vs a backend allowed 45s **per LLM call** | raised to 90s, env-overridable (`VITE_CHATBOT_TIMEOUT_MS`), validated so a bad value can't abort instantly |
| Answer admitting it had no data still labelled `Verified` | `elif has_rag: kind = "Verified"` applied to every RAG answer | deterministic `_rag_answer_is_negative()` downgrades to `Unavailable` |
| Unanswerable question was a dead end | `SuggestedPrompts` never populated and never rendered | `CAPABILITY_CATEGORIES` is the single source of truth; populated on `Unavailable` and rendered as clickable chips |

## I. Final readiness verdict

**LOCAL END-TO-END TESTING VERIFIED**

Rationale:

- Backend starts clean on the canonical port 8001:
  `{"status":"ok","enabled":true,"execution_enabled":true,"db_role_check":{"ok":true,"role":"jiit_chatbot_ro","issues":[]}}`.
- SQL execution is genuinely **enabled** against a verified dedicated read-only
  role (`jiit_chatbot_ro`: SELECT-only grants, `default_transaction_read_only=on`;
  `DELETE` blocked with `cannot execute DELETE in a read-only transaction`).
  Disabled remains the default; nothing fabricates an execution result.
- Full regression: **237 passed, 1 skipped** (matches baseline); frontend
  `npm run build` (tsc + vite) clean; benchmarks unchanged (SQL `--check` 92/0
  warnings, retrieval sha256 identical).
- Verified from the **actual frontend in a browser**: routing, hybrid SQL
  execution with rendered tables, sources disclosure, clarification buttons that
  route, out-of-domain and PII refusals, error + retry recovery, no duplicate
  requests, no chatbot console errors, responsive rules present.
- Evaluation improved on every headline metric (generation 0.63→0.73,
  validation 0.77→0.88, false refusals 0.23→0.17, provider failures 0.0).

Known limits (do not block local verification): column exact-match 0.19 and
join-path 0.57 still have room to improve; Gemini free tier ≈20 requests/day per
model so live evals are quota-limited; the unrelated .NET API on port 5104 is not
running, which produces non-chatbot console errors on the dashboard.
