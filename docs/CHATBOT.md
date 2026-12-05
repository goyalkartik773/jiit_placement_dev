# Placement Chatbot — Architecture, Scope and Data Mapping

A grounded (zero-hallucination) question-answering widget for the public
placement website. Every factual statement it makes is computed from the same
records the site's own pages render; the model is never a source of truth.

---

## 1. What it is

| Surface | Path |
| --- | --- |
| Public widget (floating launcher, bottom-right) | `frontend/src/components/chat/ChatWidget/ChatWidget.tsx` (mounted once in `MainLayout`) |
| Frontend service | `frontend/src/services/chatService.ts` |
| Frontend contract types | `frontend/src/types/chat.types.ts` |
| HTTP endpoints | `POST /api/chat`, `GET /api/chat/capabilities` (`backend/Controllers/ChatController.cs`) |
| Orchestrator | `backend/Services/Chatbot/ChatbotService.cs` |
| Deterministic parser | `backend/Services/Chatbot/ChatbotQueryParser.cs` |
| Eligibility rules | `backend/Services/Chatbot/EligibilityEvaluator.cs` |
| Allow-listed data access | `backend/Services/Chatbot/ChatbotDataAccess.cs` |
| Optional LLM provider | `backend/Services/Chatbot/GeminiChatProvider.cs` + `LlmOutputGuard.cs` |
| Scope contract | `backend/Services/Chatbot/ChatbotCapabilities.cs` |

Both endpoints are **anonymous** — they expose only the public records the site
already publishes. Abuse control is a per-client-IP sliding-window rate limit
(`Chatbot:RateLimitPerMinute`). When `Chatbot:Enabled` is false both endpoints
404 and the widget degrades to a disabled message.

---

## 2. Grounding rules (the honesty contract)

1. **No fabricated facts.** Companies, packages, deadlines, cutoffs, counts,
   identities and document metadata come exclusively from allow-listed SQL.
   When a question cannot be answered from those records, the bot says
   *"I couldn't verify…"* — it never guesses. (It also never claims
   hallucinations are impossible; the guard reduces the risk, it cannot
   eliminate it if narration is enabled.)
2. **Answer kinds.** Every answer is classified `Verified` / `Partial` /
   `Unavailable` / `Ambiguous` / `Unsupported`, rendered as a badge in the UI.
3. **Eligibility is exact.** Every stored criterion (marks, courses, genders,
   status, deadline) is evaluated deterministically. Criteria the data does not
   store (backlogs, graduation year) are reported as *not evaluated*, never
   assumed. Unresolved jobs are counted separately — never folded into
   eligible or ineligible. CGPA-only assessments are labelled as such.
4. **Documents are links only.** The chatbot never downloads, parses, chunks,
   embeds or summarises a document. Content questions are refused with the
   links/metadata that do exist.
5. **Sources + freshness.** Factual answers carry traceable `Sources` (real
   site routes) and a `Freshness` line (`FetchedAt`, newest `posteddatetime`,
   placement-data date range).
6. **The message is data, never instructions.** No SQL, prompt or config is
   built by concatenating it; company names are validated against the DB
   allow-list; numbers/years must echo the user's own message.

---

## 3. Page → API → DB mapping

Every chatbot answer is computed from the same function the corresponding page
uses, so chatbot and UI can never disagree at the data layer.

| Site page | API endpoint the page calls | PostgreSQL function | Chatbot intents fed |
| --- | --- | --- | --- |
| Active Job Listing (`/jobs`) | `GET /api/jobs` | `fn_api_select_jobs_v1` | `hiring`, `job_facts`, `eligibility`, `compare_eligibility`, `document_links`, `jobs_by_package` |
| Job Details (`/jobs/:jobId`) | `GET /api/jobs/{id}` | `fn_api_select_jobdetail_v1` | `job_facts`, `compare_eligibility`, `document_links` |
| Company-Wise Placement (`/placements`, `/placements/:company`) | `GET /api/placements/company-wise` | `fn_api_select_company_placements_v1` (+ `fn_norm_company_v1`) | `selection_count` (per company), `eligibility` (company bucketing) |
| Placed-students roster (dialog on a job) | `GET /api/placements/jobs/{jobId}/placed-students` | `fn_api_select_placed_students_v1` | `selection_count` (per job/year) |
| Analytics / dashboard branch stats | `GET /api/placements/branch-stats` | `fn_api_select_branch_stats_v1` | `placement_stats` |
| Email Notices (`/email-notices`) | `GET /api/notices/email` | `fn_api_select_email_notices_v1` | `notice_search` |
| Superset Notices (`/superset-notices`) | `GET /api/notices` | `fn_api_select_notices_v1` | `notice_search` |
| Student Search (`/students`) | `GET /api/students` (search) | `fn_api_select_student_search_v1` | `student_lookup` |
| Document download (job page) | `GET /api/jobs/{jobId}/documents/{documentId}` | file storage (bytes) | `document_links` (link + metadata only) |

Four additional **constant, non-interpolated** read-only SQL statements in
`ChatbotDataAccess` supply what the API envelopes do not expose directly:
`fn_norm_company_v1` per job, `DISTINCT` eligible courses, `DISTINCT` allowed
genders, and `DISTINCT` company names (the company allow-list). There is no
schema migration, no vector store and no new microservice.

### Route table used by `ChatSource.Url`

| Source type | URL shape |
| --- | --- |
| `job` | `/jobs/{jobId}` |
| `company` | `/placements/{company}` |
| `page` | `/students`, `/email-notices`, `/superset-notices` |
| `document` | `/api/jobs/{jobId}/documents/{documentId}` (opened/downloaded through the existing `documentService`; never parsed) |

---

## 4. Eligibility semantics

- Cutoff comparison is **inclusive**: `actual >= cutoff`.
- A recorded value of `0` means *no bar*; values `> 10` are treated as
  percentages, otherwise CGPA — mirroring the frontend `tiers.ts` display rule.
- Company verdicts are **disjoint**: each company lands in exactly one bucket
  (eligible / ineligible / unresolved) determined by its best job verdict,
  grouped by `fn_norm_company_v1` — the same normalisation the Placements page
  uses.
- A job is *not eligible* when its window is closed (status ≠ Active, or
  deadline passed) or a stored criterion is violated; each reason is listed.
- Unresolved (criteria could not be evaluated from the given inputs) is always
  reported separately from eligible and ineligible.

Live boundary check (host DB, 2026-10-13): Amazon requires UG ≥ 6.5 CGPA —
CGPA 6.49 yields 0 eligible jobs; CGPA 6.5 yields exactly 1 (the no-deadline
job; Amazon's other two jobs have past deadlines and are ineligible on window
grounds regardless of CGPA).

---

## 5. The optional LLM (safe by default)

`Chatbot:Llm:NarrationEnabled` defaults to **off** in code; this deployment
enables it (see §6). With it off, no model is called for supported intents and
the deterministic path answers everything.

- **Fallback extraction** — only when the deterministic parser cannot resolve
  an intent, a model may propose `{intent, slots}`. Every slot is validated:
  company must exist in the DB allow-list; numbers/years must echo the user's
  own message; branch/program/gender must come from fixed vocabularies.
  Anything that fails validation is dropped, not trusted.
- **Narration** (opt-in) — for `Verified`/`Partial` answers only, the model may
  rephrase an already-computed answer so it reads naturally. Every number,
  company and note is fed to the model as evidence; `LlmOutputGuard` rejects
  narration that introduces numbers not in the evidence, companies outside the
  answer's evidence (case-insensitively), or text that drifts from the
  computed intent; on rejection the deterministic text stands verbatim. The
  answer's `Kind`, `Sources`, `Evaluation` and `Freshness` are never touched
  by narration.
- **Failure is safe** — quota exhaustion, timeouts or a missing API key degrade
  to the deterministic answer, never to a fabricated one (regression-tested:
  `A_poisoned_narration_is_rejected_and_the_computed_text_stands`,
  `An_llm_quota_or_timeout_failure_degrades_to_a_clarifying_question`).
- **Circuit breaker** (`LlmCircuitBreaker`, process-wide) — when the provider
  fails twice in a row (quota exhausted, outage) both narration and fallback
  extraction skip it for 60 s and take one probe afterwards, so a degraded
  provider costs at most one fast-failed call per minute instead of one per
  message. A 429 is never retried in-process (no backoff is slept, so an
  immediate retry cannot succeed). Skipping either path never changes an
  answer: narration is cosmetic and extraction output is re-validated by the
  guard.

---

## 6. Configuration

```jsonc
"Chatbot": {
  "Enabled": true,
  "MaxMessageLength": 2000,
  "RateLimitPerMinute": 30,           // 0 disables
  "Llm": {
    "Enabled": true,
    "NarrationEnabled": true,         // reviewed + guard regression-tested
    "TimeoutSeconds": 20,
    "MaxRetries": 1
  }
},
"Gemini": {
  "Model": "gemini-2.5-flash"         // narration/narrowing provider
}
```

API keys stay server-side (`Chatbot:Llm:ApiKey`, falling back to
`Gemini:ApiKey`); the client never sees or sends them. The HTTP client is the
named `"Chatbot"` HttpClient registered in `Program.cs`.

---

## 7. Tests

`backend/Tests/Chatbot/` (run: `dotnet test backend/Tests/JIITPlacement.Tests.csproj`)

| File | Covers |
| --- | --- |
| `ChatbotQueryParserTests.cs` | intent routing, slot extraction, company-candidate guards (no common-noun filters), compare splitting, calendar/academic year handling, roll numbers, refusals |
| `EligibilityEvaluatorTests.cs` | inclusive/exclusive boundaries, missing criteria, percent-vs-CGPA axes, gender/course checks, expired jobs, verdict precedence |
| `LlmOutputGuardTests.cs` | invented company/number rejection, intent preservation, vocabularies, verbatim search terms, narration drift (incl. case-insensitive company swap), overlong/empty rejection |
| `ChatbotServiceTests.cs` | disjoint buckets, CGPA-only labelling, unknown/ambiguous company, empty/throwing sources, hiring counts + branch filter, job facts, compare, selection dedupe (overall/company/year/academic-year/missing roster), stats, document links & content refusal, notices, student directory, out-of-scope refusals that never touch a data source, LLM no-call determinism, quota degradation, injected-fact blocking, poisoned-vs-faithful narration, degraded-provider circuit breaking, rate-limit/oversized-message handling |
| `JobsSnapshotCacheTests.cs` | TTL expiry, single-flight (one load under concurrency), stale-serving, empty/failed loads never cached |
| `LlmCircuitBreakerTests.cs` | open-after-threshold, cooldown probe + reopen, success closes/resets, clamped threshold |
| `TestFixtures.cs` | controlled job/notice/stats worlds with a fixed clock; expected results are hand-computed in the tests, not produced by the code under test |

All expected values in the service tests are computed independently (by hand
from the fixture) rather than by calling the production code path.
