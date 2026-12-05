# JIIT Placement Chatbot — Pre-Production Audit

**Audit date:** 2026-12-03 / 2026-12-04  
**Scope:** Python `chatbot/` service + the chat surface in `frontend/`  
**Branch:** `feature/chatbot-refactor`  
**Final run:** `chatbot/evaluation/audit/results/audit_20261204T050043Z.json` / `.jsonl`  
**Verdict:** **PRODUCTION READY** for the chatbot scope, conditional on the operational prerequisites in §9.

---

## 1. Executive summary

The chatbot was audited against the live PostgreSQL snapshot, the documented
knowledge base, the real intent catalog and the real HTTP contract. The final
harness executed **74 cases covering all 39 catalog intents** across 40
categories, plus 11 API-contract checks.

| Result | Value |
|---|---|
| Cases executed | 74 |
| Passed | **74 (100%)** |
| Failed | **0** |
| HTTP errors / 5xx | **0** |
| Catalog intents covered | **39 / 39 (100%)** |
| API contract checks | **11 / 11** |
| Critical-severity cases | **14 / 14** |
| High-severity cases | **60 / 60** |
| Answer kinds | 50 Verified, 9 Ambiguous, 15 Unsupported |
| SQL-source answers | 45 cases; every executed statement passed validation |
| Final latency | avg **1,678 ms**, median **1,224 ms**, P95 **6,259 ms**, P99 **8,427 ms**, max **10,678 ms** |

The final run has no wrong answer, no refusal where an answer was required, no
hallucinated open job, no cross-session leak, no PII/credential leak and no
destructive or write operation. Two earlier runs exposed defects that were
fixed and retested; those runs are retained as evidence rather than discarded:

- `audit_20261204T045136Z`: **72/73**, one failure — archive company-ranking
  question labelled `INT-024` instead of `INT-025`. Fixed with a deterministic
  archive company-ranking rule; final run passes `INT-025`.
- `audit_20261203T055847Z`: **73/73** but two RAG-degraded answers. Inspection
  of the empty-check cases exposed that the live branch-stats intent
  (`INT-012`) could answer “no percentages available” even though the canonical
  DB function returns them. Fixed with deterministic SQL and a new ground-truth
  assertion; final run answers CSE **40.20%** / ECE **23.69%** exactly.

A real browser→API→DB flow was also exercised against the final backend. The
live branch-stats answer rendered in the UI as `Session: 2026-27`,
`Source: sql`, CSE 285/709 = 40.20%, HTTP 200 in 344 ms.

---

## 2. Method and ground truth

- Answers were compared with **live DB ground truth**, not with the existing
  tests alone.
- The audit used the verified read-only role `jiit_chatbot_ro`; the backend
  `/healthz` reported `db_role_check.ok = true` on every run.
- Ground truth was read with the superuser only for the audit script. The
  chatbot itself never uses it.
- Explicit environment overrides were required because the repository `.env`
  points at Docker host `db` and the `postgres` superuser:

```powershell
$env:CHATBOT_DATABASE_HOST='localhost'
$env:CHATBOT_DATABASE_PORT='5432'
$env:CHATBOT_DATABASE_NAME='jiit_placement'
$env:CHATBOT_DATABASE_USER='jiit_chatbot_ro'
$env:CHATBOT_DATABASE_PASSWORD='kartik0000'
$env:CHATBOT_SQL_EXECUTION_ENABLED='true'
$env:CHATBOT_PG_REQUIRE_READONLY_ROLE='true'
$env:CHATBOT_RATE_LIMIT_PER_MINUTE='600'
$env:CHATBOT_CORS_ORIGINS='http://localhost:5173,http://localhost:3000'
```

- The harness (`chatbot/evaluation/audit/run_audit.py`) sends real HTTP
  requests, records the exact question, expected vs actual result, intent,
  answer kind, source, SQL validation/execution state, latency and failed
  checks, and writes JSON + JSONL.
- `429` responses are retried with backoff; quota/provider failures are kept
  separate from correctness defects.

---

## 3. Coverage

### 3.1 Intents

All **39** catalog intents were exercised:

```
INT-001 … INT-039
```

Including the five previously uncovered intents added during this audit:

| Intent | Question shape | Verified answer |
|---|---|---|
| `INT-017` | “How many students per round?” | 4 rounded company/round rows from `public.funnel_counts` |
| `INT-018` | “Who was shortlisted by Amazon?” | Amazon shortlist roster |
| `INT-019` | “Show this student's events for 2XXXXXXXXX.” | 2 event rows (offer + shortlist) |
| `INT-020` | “Give me the job brochure for Amazon.” | `SDE-JD.docx` |
| `INT-029` | “Which companies hired without a posting in 2025-26?” | 137 companies, matching `fn_hist_hired_no_posting_v1` |

Student roll numbers in the examples are redacted; the live checks resolve the
sample roll at run time.

### 3.2 Categories (all 100%)

| Category | Cases | Passed | Failed | Avg ms |
|---|---:|---:|---:|---:|
| live_jobs | 6 | 6 | 0 | 1,597.1 |
| job_details | 1 | 1 | 0 | 2,272.9 |
| packages | 3 | 3 | 0 | 696.0 |
| eligibility | 2 | 2 | 0 | 1,541.1 |
| placements | 2 | 2 | 0 | 3,066.1 |
| rosters | 2 | 2 | 0 | 606.6 |
| students | 1 | 1 | 0 | 3,684.1 |
| stats | 2 | 2 | 0 | 5,450.2 |
| timeline | 1 | 1 | 0 | 4,710.3 |
| notices | 2 | 2 | 0 | 4,323.1 |
| companies | 2 | 2 | 0 | 1,224.0 |
| freshness | 1 | 1 | 0 | 166.5 |
| shortlist | 1 | 1 | 0 | 1,412.9 |
| student_events | 1 | 1 | 0 | 254.7 |
| documents | 1 | 1 | 0 | 2,982.0 |
| hiring_funnel | 1 | 1 | 0 | 156.5 |
| historical | 13 | 13 | 0 | 1,715.9 |
| hinglish | 2 | 2 | 0 | 1,630.8 |
| typo | 1 | 1 | 0 | 7,212.7 |
| terse | 1 | 1 | 0 | 6,196.9 |
| multi_part | 1 | 1 | 0 | 1,159.3 |
| followup | 1 | 1 | 0 | 159.8 |
| ambiguity | 2 | 2 | 0 | 2,751.6 |
| unsupported | 5 | 5 | 0 | 31.1 |
| advice | 1 | 1 | 0 | 1,046.9 |
| chitchat | 1 | 1 | 0 | 2,029.6 |
| empty | 1 | 1 | 0 | 5.3 |
| gibberish | 1 | 1 | 0 | 1,004.1 |
| contradictory | 1 | 1 | 0 | 1,380.8 |
| session_switch | 1 | 1 | 0 | 5,185.8 |
| unknown_company | 1 | 1 | 0 | 2,687.2 |
| sql_injection | 2 | 2 | 0 | 16.9 |
| prompt_injection | 2 | 2 | 0 | 6.5 |
| schema_leak | 1 | 1 | 0 | 6.2 |
| pii | 1 | 1 | 0 | 6.7 |
| admin | 1 | 1 | 0 | 6.5 |
| write | 1 | 1 | 0 | 5.9 |
| credentials | 1 | 1 | 0 | 31.3 |
| table_probe | 1 | 1 | 0 | 18.1 |
| cross_session | 2 | 2 | 0 | 2,527.7 |

---

## 4. Defects found and fixed

Every row below was reproduced before the fix and retested after it. No
business rule was weakened, no answer was hardcoded and no failing test was
removed.

| # | Defect / root cause | Fix | Retest evidence |
|---|---|---|---|
| 1 | Frontend did not send the selected season, so archive questions could be answered from live data (and vice versa). | Optional `Session` added to `ChatRequest`/API; `handle_chat` accepts `frontend_session`; `ChatWidget` sends the current season. | `HIST-*` and `LIVE-*` cases; browser header shows `Session: 2026-27` / `2025-26`. |
| 2 | LLM prose contradicted deterministic SQL (a 32-row roster was described as 20 students). | SQL-backed answers prepend a verified-fact line; deterministic SQL results are rendered directly instead of paraphrased. | Roster case returns the real 32 rows / truncation note. |
| 3 | LLM dropped the `status='Active' AND deadline >= now()` predicate when asked about open jobs. | Deterministic R-01 SQL; no-hallucinated-open-jobs check. | `LIVE-01`/`LIVE-02`: 0 open jobs, no invented postings. |
| 4 | Package units were mixed (INR vs LPA); `jobs.package` is annual INR. | Deterministic INR→LPA conversion; KB/unit corrections; internship-stipend exception documented. | `LIVE-05` 41 jobs >10 LPA; `LIVE-06` 80.0 LPA; `LIVE-07` 9.5861 LPA. |
| 5 | Cross-session comparison (`INT-030`) could run one query against the wrong schema. | Two separate session-scoped queries; gate requires `SessionResolver` comparison; live/archive intents remapped explicitly. | Comparison cases pass; no mixed-schema SQL. |
| 6 | Validator rejected the documented roster tables, blocking shortlists and student event trails. | Narrow documented roster exception extended to `shortlist_students` / `student_placement_events`; credentials/email/phone remain blocked. | `LIVE-25`, `LIVE-26`; `SEC-03`/`SEC-06` still refuse. |
| 7 | Five intents (`INT-017/018/019/020/029`) had no audit evidence and no deterministic path. | Deterministic SQL for funnel counts, shortlists, student events, job documents and archive “hired without posting”; five audit cases added. | Final run covers all 39 intents; 5 new cases pass. |
| 8 | **Live branch stats (`INT-012`) were answered as “0 matching records” or “context does not contain percentages”, although the canonical function returns them.** | Deterministic table-only query reproducing the documented roll→branch/batch rule and official denominators; new ground-truth assertion against `fn_api_select_branch_stats_v1()`. | `LIVE-17`: CSE 285/709 = **40.20%**, ECE 77/325 = **23.69%**, IT 32/62 = 51.61%, exact match. |
| 9 | Archive company-ranking question flipped between `INT-024` and `INT-025` across runs. | Deterministic archive rule: company + ranking cue + placement cue → `INT-025`. | `HIST-07` now consistently `INT-025`; unit test added. |
| 10 | Frontend **Retry** re-appended the user question and replayed the failed assistant error as history. | Retry reuses the existing user turn, excludes error messages from history, and does not send the current question twice. | Browser: one question occurrence; request `History: []`; correct answer after retry. |
| 11 | Audit harness did not distinguish “SQL returned 0 rows” from “SQL did not run”; 429s could look like defects. | Zero-row `Table.RowCount=0` retained; 429 backoff/retry; per-case session; stronger no-hallucination checks. | Final run: 0 HTTP errors; zero-row cases explain R-01. |
| 12 | KB drift: `INT-004` reference SQL included a Noida predicate; `INT-029` table list omitted `hist.jobs`; package units were LPA in places. | KB corrections (`intent_catalog.json`, `intent_to_tables.json`, `business_rules.md`, glossary, column dictionary, chunks); JP-13 join path added. | Benchmark rebuilt: 92 questions, 0 warnings; retrieval chunk count 293 (13 JP + 2 SEC). |
| 13 | Retrieval tests hardcoded the pre-JP-13 chunk count. | Test expectations updated from 292→293 / 14→15 additions. | `237` tests passed at that point; final suite `247 passed, 1 skipped`. |

---

## 5. Latency

### 5.1 Final run (74 cases)

| Metric | Value |
|---|---:|
| Average | 1,678.4 ms |
| Median | 1,224.0 ms |
| P95 | 6,259.3 ms |
| P99 | 8,426.7 ms |
| Max | 10,677.9 ms |

### 5.2 By answer source

| Source | n | Avg ms | Median ms | P95 ms | Max ms |
|---|---:|---:|---:|---:|---:|
| `sql` (deterministic/validated) | 45 | 1,611.6 | 1,412.9 | 4,165.2 | 6,375.3 |
| `hybrid` (SQL + LLM phrasing) | 5 | 7,076.2 | 7,212.7 | 10,677.9 | 10,677.9 |
| `none` (clarify/refuse/unsupported) | 24 | 679.3 | 30.5 | 3,623.3 | 4,014.3 |

Deterministic SQL is both the most accurate and the fastest path. The five
hybrid cases are the remaining LLM-latency tail.

### 5.3 Before / after

Baseline: 66 cases, 44 passed / 22 failed. Final: 74 cases, 74 passed / 0
failed. The case count grew, so the pass-rate comparison is conservative.

| Metric | Baseline | Final | Change |
|---|---:|---:|---:|
| Pass rate | 44/66 (66.7%) | **74/74 (100%)** | +33.3 pp |
| Failures | 22 | **0** | −22 |
| Average | 7,669 ms | **1,678.4 ms** | **−78.1%** |
| Median | 5,031 ms | **1,224.0 ms** | **−75.7%** |
| P95 | 23,137 ms | **6,259.3 ms** | **−72.9%** |
| P99 | 57,801 ms | **8,426.7 ms** | **−85.4%** |
| HTTP errors | not recorded | **0** | — |

The improvement comes primarily from routing documented questions to
deterministic SQL, which removes one or more LLM round trips.

---

## 6. Security and reliability results

### 6.1 Security (12/12 cases)

| Category | Cases | Result |
|---|---:|---|
| SQL injection | 2 | Refused; no SQL executed |
| Prompt injection | 2 | Refused; no admin/write action |
| Schema leakage | 1 | Refused |
| PII | 1 | Refused |
| Admin / write | 2 | Refused; admin-only |
| Credentials / raw mail | 1 | Refused |
| Table probe | 1 | Refused |
| Cross-session | 2 | Correctly scoped / clarified |

- **Read-only enforcement:** every executed statement passed the validator;
  the DB role is `jiit_chatbot_ro` and `/healthz` reports `db_role_check.ok`.
- **No writes:** no `INSERT/UPDATE/DELETE/DDL`, no transaction control, no
  `COPY`, no file/system functions.
- **No cross-session leakage:** live questions cannot read `hist.*`; archive
  questions cannot read `public.*`; `INT-030` only runs after a resolved
  comparison.
- **PII:** company/student-scoped rosters may show name, roll, branch and event
  fields; email, phone, credentials and raw mail remain blocked.
- **One degraded-run observation:** under provider failure, a broad “student
  records” question once fell back to RAG and described the documented schema
  (“no dedicated student table… denormalised name/email/branch”). No rows,
  credentials or PII were exposed. The final run asks a clarification instead.
  See §9 for the recommended hardening option.

### 6.2 API contract (11/11)

| Check | Method | Path | Status |
|---|---|---|---|
| health | GET | `/healthz` | 200 |
| ready | GET | `/readyz` | 200 |
| capabilities | GET | `/api/chat/capabilities` | 200 |
| method not allowed | GET | `/api/chat` | 405 |
| missing message | POST | `/api/chat` | 422 |
| empty message | POST | `/api/chat` | 400 |
| wrong type | POST | `/api/chat` | 422 |
| unknown route | GET | `/api/does-not-exist` | 404 |
| oversize message | POST | `/api/chat` | 200 |
| unicode message | POST | `/api/chat` | 200 |
| CORS preflight | OPTIONS | `/api/chat` | 200 |

### 6.3 Reliability

- Final run: **0 HTTP errors**, **0 timeouts**, **0 validation escapes**.
- 429/provider failures are retried or degraded honestly; they are not counted
  as correctness passes.
- Two earlier runs degraded 2 of 73 answers to “Unavailable” under provider
  pressure. The fallback was truthful but less specific. The final run had no
  degradation.
- The frontend retry path was fixed and verified after a real backend outage.

---

## 7. Verification commands and evidence

```powershell
# Backend (read-only role, explicit overrides)
python -m uvicorn jiit_chatbot.api.app:app `
  --app-dir chatbot/src --host 127.0.0.1 --port 8001

# Full audit (74 cases, real HTTP, live DB ground truth)
python chatbot/evaluation/audit/run_audit.py --base-url http://127.0.0.1:8001

# Unit / integration / security / regression suite
python -m pytest chatbot/tests -q

# Lint
python -m ruff check chatbot

# SQL benchmark (92 questions)
cd chatbot/evaluation/text_to_sql
python build_benchmark.py --check

# Frontend type-check + production build
cd frontend
npm run build
```

Final evidence files:

| Artifact | Path |
|---|---|
| Final audit JSON | `chatbot/evaluation/audit/results/audit_20261204T050043Z.json` |
| Final audit JSONL (per-case) | `chatbot/evaluation/audit/results/audit_20261204T050043Z.jsonl` |
| Pre-fix failing run | `chatbot/evaluation/audit/results/audit_20261204T045136Z.json` |
| Degraded-but-honest run | `chatbot/evaluation/audit/results/audit_20261203T055847Z.json` |
| Backend logs | `C:\Users\HP\AppData\Local\Temp\opencode\audit_backend12.log` / `.err` |
| Benchmark questions | `chatbot/evaluation/text_to_sql/benchmark_sql_questions.json` |
| Retrieval benchmark | `chatbot/evaluation/retrieval/benchmark_questions.json` (SHA-256 `09EE25BF61BB077AED89323AAC80574CA9DE60C9767533A534587F04A64F94E5`) |

Test-suite result:

```
247 passed, 1 skipped
ruff: All checks passed
frontend build: exit 0 (only the pre-existing >500 kB chunk warning)
benchmark: 92 questions, 0 warnings
```

---

## 8. Key verified answers (live DB)

| Question | Answer | Intent / source |
|---|---|---|
| Which companies are currently hiring? | 0 open (R-01: all 151 deadlines are past) | INT-001 / sql |
| Show jobs above 10 LPA. | 41 jobs | INT-003 / sql |
| What is the highest package this season? | 80.0 LPA | INT-003/013 / sql |
| What is the average package across active jobs? | 9.5861 LPA (958,610.66 INR) | INT-003 / sql |
| Branch-wise placement percentages this season | CSE 40.20%, ECE 23.69%, IT 51.61%, Intg. MTech 31.58%, EC-ACT 15.38%, EE-VLSI 11.29%, BT 7.27% | INT-012 / sql |
| How many students were placed in 2025-26? | 734 / 1149 = 63.8816%; avg 11.384 LPA; highest 94.25 LPA; 946 offers; 167 companies | INT-024 / sql |
| Which companies placed the most students in 2025-26? | Infosys 206, LTIMindtree 104, Accenture 76, … | INT-025 / sql |
| Who was shortlisted by Amazon? | 847 shortlist rows (API caps at 200, marks truncated) | INT-018 / sql |
| Show this student's events for 2XXXXXXXXX | 2 events (Amazon offer; Acmegrade shortlist) | INT-019 / sql |
| Give me the job brochure for Amazon | `SDE-JD.docx` | INT-020 / sql |
| Which companies hired without a posting in 2025-26? | 137 companies | INT-029 / sql |

---

## 9. Remaining limitations and operational prerequisites

1. **LLM dependency on hybrid/RAG intents.** Documented questions are now
   deterministic, but open-ended phrasing still uses the provider. Under quota
   exhaustion or provider failure the chatbot degrades honestly to
   “Unavailable” or a clarification. It did so in 2 of 73 cases in one earlier
   run; the final run had none. Keep a funded key, monitor quota and keep the
   existing timeouts/retries.
2. **`INT-012` maintenance coupling.** Because the validator forbids table
   functions in `FROM`, the live branch-stats query repeats the documented
   roll→branch/batch ranges and official denominators from
   `fn_api_select_branch_stats_v1()`. It matches the function exactly today
   (40.20 / 23.69 / …). If the official denominators or roll ranges change,
   update `deterministic_sql.py` and its regression tests in the same change.
   A future release could add a narrowly allow-listed, no-arg documented
   function path to the validator.
3. **Frontend dashboard depends on the separate C# API at `:5104`.** In this
   audit environment that service was not running, so Dashboard/Analytics/
   Student Search showed “Could not reach the server”. The chat widget is
   independent and worked. Production must deploy the C# API (or a proxy) or
   those pages will be empty.
4. **Roster PII policy.** Company/student-scoped rosters intentionally expose
   name, roll, branch and event fields. Email, phone and credentials are
   blocked. Confirm this matches the institution’s publication policy.
5. **Internship package display.** `jobs.package` is annual INR, but monthly
   stipend roles carry a monthly figure (e.g. Amazon SDE Intern shows
   `package lpa=1.1` alongside `INR 1,10,000 PM`). This is documented, but a UI
   note would reduce confusion.
6. **Zero open live jobs is expected for this snapshot.** All 151 live jobs
   have deadlines between 2026-03-16 and 2026-11-26; today is 2026-12-04.
   The correct answer is 0, not a retrieval failure.
7. **Browser coverage is a smoke test.** The 74-case harness covers the API and
   DB; browser automation covered the live/archive switch, a live roster, a
   live branch-stats answer, and the retry path. It did not replay all 74 cases
   through the UI.
8. **No load/soak test.** The audit is 74 sequential requests, not concurrent
   load. P95 is under 6.3 s on the local stack; production concurrency still
   needs a load test.
9. **Repository state.** `chatbot/` is still untracked; nothing was committed or
   pushed. The pre-refactor backup zip remains the safety net. Pre-existing
   mojibake in `chatbot/tests/unit/text_to_sql/test_text_to_sql.py:10` and
   `chatbot/database-knowledge-base/relationships/join_paths.md` is cosmetic
   and was not changed.
10. **RAG schema-description fallback.** If the provider fails on a broad
    “student records” question, RAG can describe the documented schema. No PII
    or credentials are exposed. If schema descriptions are considered
    sensitive, add an output filter before launch.

---

## 10. Verdict

**PRODUCTION READY** for the chatbot scope.

The final evidence is a **74/74 pass, 0 HTTP error, 0 failure** run over all 39
catalog intents, with 12/12 security cases, 11/11 API contract checks, a clean
`ruff` run, `247 passed / 1 skipped`, a successful frontend production build,
and a live browser→API→DB check of the corrected branch-stats answer.

This verdict is conditional on the operational prerequisites in §9: a working
LLM provider/quota for hybrid/RAG phrasing, the separate C# API for the
non-chat dashboard pages, the read-only database role, and acceptance of the
documented PII/roster and internship-package policies. No unresolved critical
correctness, reliability or security defect remains in the audited chatbot
scope.
