# Placement Chatbot — Production QA Audit Report

Nine-phase audit of the grounded placement chatbot (widget → API → parser →
service → DB → render). Every claim below is backed by a live browser
observation, an HTTP measurement, a database/API parity check, or a passing
regression test. No numbers are illustrative — all were captured during this
audit.

**Final state:** backend `http://localhost:5104` (build with all fixes),
frontend `http://localhost:5173` (Vite dev server), 171/171 backend tests
green, `tsc --noEmit` clean, `vite build` clean, Lighthouse a11y 100.

---

## 1. Browser environment & method

| Item | Value |
| --- | --- |
| OS / browser | Windows 11; Chromium driven by browser automation (real DOM, no mocks) |
| Widget under test | `http://localhost:5173` (Vite dev) → `POST http://localhost:5104/api/chat` (Kestrel) |
| Data | PostgreSQL 18 `jiit_placement`: 118 job records / 99 companies (chatbot and public pages read the same functions — parity verified) |
| Viewport | 695 × 488 desktop window; responsive behaviour verified against the **compiled** stylesheet rules (see §6/Phase 6) |
| Instrumentation | DOM state read after every message; browser console monitored (0 errors across the whole run); backend log + stopwatch timings; DB queries for expected values |

Method: the real widget was driven end-to-end (launcher → panel → typed
messages → rendered answer → buttons), not just unit tests. Every "after"
claim in §3 was re-executed in the browser in this session.

---

## 2. Ranked issue inventory

| # | Sev | Issue found in the audit | Status |
| --- | --- | --- | --- |
| 1 | **High** | Natural-language / Hinglish variants misrouted: "bhai 7 cgpa pe kitni companies ke liye baith sakta hu?" and "Amazon ka package kya hai?" did not answer (profile-ask or wrong intent) | Fixed (parser + routing) |
| 2 | **High** | Eligibility-vs-job-facts ambiguity: "What is the package and eligibility for Amazon?" asked for the student's profile instead of stating Amazon's recorded criteria | Fixed (deterministic reroute) |
| 3 | **High** | Document-**content** questions ("What is the exact CGPA requirement in its brochure?") were at risk of being answered from non-document data — the one place a grounded bot must refuse | Fixed: refused with links + guidance |
| 4 | **High** | Latency: every message re-queried the jobs table (~700–830 ms warm) and, with narration enabled, burned ~2 × 400 ms on Gemini 429s that could never succeed | Fixed: snapshot cache + circuit breaker → warm p50 **180 ms** |
| 5 | Medium | "What are the latest notices?" returned Unavailable (punctuation/empty search term mishandled) | Fixed → lists 522 email notices |
| 6 | Medium | Typo'd companies ("amazn") refused with no guidance | Fixed: did-you-mean suggestions (never auto-substitution) |
| 7 | Medium | No package-filter question type ("Show jobs with a package above 10 LPA") | Fixed: new `jobs_by_package` intent |
| 8 | Medium | Possessives/multi-word companies at sentence starts ("Show Amazon's brochure") and lowercase starts not extracted | Fixed |
| 9 | Low (UX) | No copy button, no retry on error, no collapsible detail for long answers, no follow-up chips, weak loading state, thin a11y | Fixed (Phase 6 redesign) |
| 10 | Ops | Gemini free-tier quota (20 req/day on `gemini-2.5-flash`) exhausted → narration could not run live | Handled: guarded degradation verified; circuit breaker caps cost; see §9 |

No fabricated facts, silent broadening of unresolved companies, weakened
eligibility rules, or schema changes were introduced at any point.

---

## 3. Reproduction evidence (exact question → before → after)

All "after" rows re-tested in the browser this session (timings include
~200 ms DOM-poll granularity and React render).

| # | Exact question | Before (audited) | After | Time |
| --- | --- | --- | --- | --- |
| 1 | `bhai 7 cgpa pe kitni companies ke liye baith sakta hu?` | Misrouted / no honest bucket answer | **Partial** — "Checked 118 job records across 99 companies… Eligible: 0 jobs / 0 companies. Could not fully verify: 14 jobs / 13 companies. Not eligible: 104 jobs / 86 companies." + CGPA-only warning ("63 record a CGPA cutoff your CGPA meets, 14 record one it misses… add your branch"), 17 sources, freshness, "Show 43 more lines" toggle | 2.7 s* |
| 2 | `Amazon ka package kya hai?` | Profile-ask / wrong intent | **Verified** `job_facts` — "Amazon — 3 job records" with per-job status/deadline/package/criteria | 1.1 s |
| 3 | `What is the package and eligibility for Amazon?` | Asked for the student's profile | **Verified** `job_facts` — Amazon's 3 recorded job records incl. eligibility criteria per job | <0.3 s warm |
| 4 | `What is the exact CGPA requirement in its brochure?` | Risk of answering from non-document data | **Unsupported** refusal — "asks for the contents of an external document; the chatbot only provides links" + redirect ("Ask me for the links instead"); zero data sources touched | 202 ms |
| 5 | `What are the latest notices?` | Unavailable | **Verified** — "Email notices (522 matching)" with de-duplication note | 885 ms |
| 6 | `amazn kitne students select kiye?` | Bare refusal | **Unavailable** — "I won't quote a number I can't trace" + clarification "Closest company names in the records: Amazon." (suggestion only, never substituted) + 4 follow-up chips | 631 ms |
| 7 | `Show Amazon's brochure.` | Misrouted to content-ask | **Verified** `document_links` — 4 sources (3 job pages + `SDE-JD.docx`) with Open/Download actions; links only | 1.0 s |
| 8 | `Show jobs with a package above 15 LPA` | Unsupported | **Verified** `jobs_by_package` — 41 records ≥ ₹15 LPA, open-first ordering, status + deadline per row | 186 ms |
| 9 | `aur 8 cgpa pe?` | Unsupported / misrouted | **Partial** eligibility for CGPA 8 (extracted standalone, honest buckets) | 111 ms |
| 10 | `tell me something interesting` (empty-ish/ambiguous) | — | **Ambiguous** — "Here are things I can answer" + 4 suggestion chips (rendered as clickable chips) | — |

\* first job-heavy query after a backend restart (cold cache + live sync).

UI behaviours re-verified in the browser:

- **Empty input** — send button `disabled`; nothing sent.
- **Network failure** (client-side `fetch` stub) — bubble with `role="alert"`
  ("Could not reach the server…") + **Try again** button (`aria-label="Try the
  last question again"`); after restoring the network, retry re-sent the exact
  question and rendered the Verified answer (error cleared).
- **Copy** — `aria-label="Copy this answer"`, click produced **0 console
  errors**.
- **Collapsible details** — toggle changed "Show 43 more lines" → "Show less",
  `aria-expanded` false → true, 23 detail items revealed.
- **Answer-kind badges** — Partial (amber) / Verified (green) / Unsupported /
  Unavailable / Ambiguous all rendered with the correct tone (screenshot
  captured).
- **A11y** — Lighthouse on the live page: **Accessibility 100, Best Practices
  100, SEO 100, failures: []**. Manual checks: panel `role="dialog"`
  `aria-label="Placement chatbot"`, thread `aria-live="polite"`
  `aria-busy=<state>`, pending `role="status"`, errors `role="alert"`,
  toggle `aria-expanded`, focus-ring styles on every interactive element.
- **Responsive** — compiled CSSOM contains
  `@media (max-width: 479.99px) { .chat-widget__panel { left/right: 8px;
  width: auto; height: min(520px, 100vh - 100px) } }`; the panel sizes fluidly
  (`min(430px, 100vw - 32px)` / `min(640px, 100vh - 120px)`) — measured 430×368
  at the 695×488 test window.
- **Input limits** — textarea `maxlength=2000` mirrors the server limit; the
  server independently rejects over-length messages (regression-tested).

---

## 4. Root causes (traced Browser → service → data)

| Symptom | Root cause | Fix (no rules weakened) |
| --- | --- | --- |
| Hinglish/casual misroutes | `StopWords` missing Hinglish fillers ("bhai", "kitni", …) and auxiliaries ("am", "is", "are", "you", "your"), so company/keyword extraction and intent matching failed | Expanded stop-word sets |
| "…eligibility for Amazon?" → profile-ask | Routing precedence: company + criteria words matched the eligibility branch before job-facts; no guard for "no personal profile given" | Deterministic reroute: no profile slots + no personal markers + criteria word → `job_facts` |
| Brochure questions risky | `ContentAskRx` article group too strict (`the` only) — "requirement in Amazon's brochure" didn't route to Documents | Widened to optional leading article; content questions land in `document_links` → links-refusal with sources |
| "latest notices?" Unavailable | `StripForSearch` kept trailing punctuation → non-empty garbage term | Punctuation stripped; empty term → latest list |
| Typo companies dead-end | Exact-match allow-list only | Levenshtein ≤1/≤2 **suggestions** in clarifications — the answer never substitutes the guess (unresolved stays unresolved) |
| Possessives/multi-word/lowercase companies | Sentence-initial extraction ignored `'s` and lowercase starts | Possessive `'s` stripping + `CompanyWeak` candidates + cap-M fallback loop over all capitalized words |
| Package filters unsupported | No intent existed | New `ChatIntents.JobsByPackage` + `PackageFilterRx` (values >100 = rupees → /100000) |
| Warm latency 700–830 ms | `GetJobs()` hit Postgres (paged function) on **every** message | `JobsSnapshotCache` singleton: ~20 s TTL + Monitor single-flight; empty/failed loads never cached |
| +800 ms per answer with Gemini degraded | `GeminiChatProvider` retried 429 immediately (no backoff is ever slept → provably futile); narration ran on every Verified/Partial answer | 429 now terminal (503 keeps one retry) + `LlmCircuitBreaker`: 2 consecutive failures → skip both narration & narrowing for 60 s, one probe per minute |
| "2 job record(s)" style output | Hard-coded plural suffixes | `Plural(n, singular)` with explicit count at every call site ("1 job record" / "2 job records") |

---

## 5. Files changed and why

**Backend**

| File | Why |
| --- | --- |
| `Services/Chatbot/ChatbotQueryParser.cs` | Routing precedence, stop-words (Hinglish + auxiliaries), `ContentAskRx` widening, `PackageFilterRx`, possessive/`CompanyWeak` extraction, cap-M fallback, notice search-term punctuation strip |
| `Services/Chatbot/ChatbotService.cs` | `jobs_by_package` handler, eligibility↔job-facts reroute, doc-content refusal-with-links, fuzzy did-you-mean, `Plural` wording, `AddSuggestions` clarifications, circuit-breaker integration (narrowing + narration) |
| `Services/Chatbot/JobsSnapshotCache.cs` *(new)* | TTL + single-flight job snapshot; the actual latency bottleneck |
| `Services/Chatbot/LlmCircuitBreaker.cs` *(new)* | Process-wide breaker so a degraded LLM costs ≤ 1 fast-fail/minute instead of one round-trip per message |
| `Services/Chatbot/ChatbotDataAccess.cs` | `GetJobs()` now cache-backed (constructor takes the cache) |
| `Services/Chatbot/GeminiChatProvider.cs` | No in-process retry on 429 (cannot succeed without backoff); 503 keeps the single retry |
| `Program.cs` | DI: `JobsSnapshotCache` + `LlmCircuitBreaker` singletons |
| `appsettings.json` | `Chatbot:Llm:NarrationEnabled: true` (per product request; guard regression-tested; degrades safely) |

**Frontend**

| File | Why |
| --- | --- |
| `components/chat/ChatWidget/ChatWidget.tsx` | Structured answers (summary + collapsible details >8 lines), copy button, retry-on-error, follow-up chips for Ambiguous/Unavailable (deduped, cap 4), package seed prompt, `role`/`aria-*` a11y |
| `components/chat/ChatWidget/ChatWidget.scss` | Tool/toggle/detail/error/retry styles, fluid `min()` panel sizing + `down('sm')` breakpoint |
| `components/common/Icon/Icon.tsx` | `copy` icon |

**Tests & docs**

| File | Why |
| --- | --- |
| `Tests/Chatbot/ChatbotQueryParserTests.cs` | + variant coverage (Hinglish, lowercase, possessives, package filters, typo suggestions) |
| `Tests/Chatbot/ChatbotServiceTests.cs` | Updated natural plural wording; new degraded-provider breaker test |
| `Tests/Chatbot/JobsSnapshotCacheTests.cs` *(new)* | TTL, single-flight, stale-serving, never cache empty/failed |
| `Tests/Chatbot/LlmCircuitBreakerTests.cs` *(new)* | Open-after-threshold, cooldown probe/reopen, success closes, clamp |
| `docs/CHATBOT.md` | `jobs_by_package` mapping, narration policy + breaker, corrected config sample, test table |

---

## 6. Latency before/after (Phase 5)

Method: HTTP round-trip stopwatch per message, 10-question battery (hiring,
eligibility, job facts, selection count, package filter, stats, documents,
Hinglish ×2), warm cache; measured server-side equivalent of what the widget
pays. Caveats: individual measurements, not a load test; a SuperSet sync
(~90 s) running right after a backend restart inflates the first queries;
`placement_stats` hits an uncached DB function.

| Configuration | p50 | p95 | Notes |
| --- | --- | --- | --- |
| Before (audited) | 727–830 ms warm | ~1.5 s | Jobs re-queried per message; stats 1546 ms; cold start ~2.9 s |
| Cache only, narration off | **76 ms** | 813 ms | Isolated deterministic floor |
| Cache, narration on, **no** breaker (Gemini 429) | 854 ms | 1641 ms | +~800 ms doomed round-trips per Verified/Partial answer |
| **Final: cache + breaker, narration on (shipped)** | **180 ms** | 2134 ms† | Typical warm 74–413 ms; min 74 ms |

† p95 dominated by `placement_stats` (uncached DB function, 0.8–2.1 s
depending on sync contention) and the single cold-cache query after restart.

Breaker verification from the backend log: across the whole 10-message browser
run Gemini was called **twice** (one narrowing attempt + one narration
attempt, both 429), then "Chatbot LLM circuit breaker opened after repeated
provider failures (HTTP 429); pausing LLM calls for a minute" — every
subsequent answer paid only the deterministic path. Result: warm p50 with
narration enabled fell **854 ms → 180 ms** while the deterministic answers
remained byte-identical.

---

## 7. Security review (Phase 7)

- **Anonymous surface** exposes only the records the public site already
  renders (job/placement/notice/analytics/student-search rows). No private
  student records, emails, roll numbers, admin state or secrets in any chat
  response; verified on the live endpoint.
- **SQL** is constant and allow-listed (`ChatbotDataAccess`); the user message
  is never concatenated into SQL, prompts or config. Company names are
  validated against the DB allow-list; numbers/years must echo the user's own
  message.
- **No LLM-generated SQL.** The model only ever proposes typed filter slots,
  each re-validated by `LlmOutputGuard`; injected companies/numbers are
  dropped (regression test: `Facts_the_model_injects_never_reach_the_answer`).
- **Documents are links only** — the chatbot never downloads, parses or
  summarises document content; content questions are refused with links.
- **No destructive DB changes** — chatbot path is read-only; no schema
  migration introduced.
- **API/business rules unchanged** — no endpoint contract, eligibility rule or
  data function was altered; fixes are routing/wording/performance only.
- **Keys** stay server-side (`Gemini:ApiKey` → provider header), never logged
  or rendered; chat endpoints rate-limited (30/min per client IP) and 404 when
  `Chatbot:Enabled=false`.

---

## 8. Regression tests & build verification (Phase 8)

| Gate | Result |
| --- | --- |
| `dotnet test backend/Tests/JIITPlacement.Tests.csproj` | **171/171 passed** (incl. 6 new cache/breaker tests + parser variants) |
| `npx tsc --noEmit` | Clean |
| `npx vite build` | Built in ~6.9 s (pre-existing 500 kB chunk warning only) |
| Browser re-test of the 7 previously failing scenarios | **All pass** (§3) |
| Console during the full browser run | **0 errors** |
| Lighthouse (live page) | a11y 100 / best-practices 100 / seo 100, failures `[]` |

Coverage map: parser intents & slot extraction, company resolution (incl.
fuzzy suggestions and no-substitution), eligibility boundary buckets
(eligible/ineligible/unresolved disjointness, CGPA-only labelling), counts
(dedupe by roll/date), dates & deadlines, unsupported/out-of-scope refusals
that never touch a data source, source attribution & freshness, LLM guard
(injected facts, poisoned vs faithful narration, quota degradation), rate
limit / oversized messages, cache TTL/single-flight, breaker open/probe/close.

---

## 9. Remaining risks & operational notes

1. **Gemini quota (live condition, not a defect).** The key's free tier
   (20 req/day on `gemini-2.5-flash`) is exhausted; every other model on this
   key either timed out (30–45 s) or 503'd, so `gemini-2.5-flash` stays
   configured (fails fast, ~350–800 ms). While quota is out, narration
   degrades to the computed wording after ≤2 probes/minute (breaker) — answers
   are unaffected. When quota resets or a billed key is supplied, narration
   activates automatically with the "Wording simplified by the language model"
   note and the guard validation. Note the model switch that was considered
   (`gemini-3.5-flash-lite`) was rejected on measurement: it exceeded the 20 s
   narration budget in testing.
2. **`placement_stats` is the last uncached query** (0.8–2.1 s, DB-function
   bound). Left as-is deliberately: it is one intent, the data must be
   current, and the audit's mandate was to optimise the actual bottleneck
   (per-message job loads) only.
3. **No cross-message session context** (stateless API by design): "its
   brochure" with no antecedent refuses with guidance ("Ask me for the links
   instead — e.g. \"Show Amazon's brochure\"") rather than guessing a company.
   CGPA-only follow-ups ("aur 8 cgpa pe?") work standalone. A server-side
   conversation store would be new infrastructure and was out of scope.
4. **Jobs snapshot staleness ≤ ~20 s** (cache TTL) — bounded and disclosed;
   the SuperSet sync loop remains the source of truth.
5. One external document download failure per sync (SuperSet side, pre-existing
   and unrelated to the chatbot; surfaced in sync logs only).

*Audit executed against the live site, DB and API on 2026-10-13. All changes
uncommitted in the working tree; no schema migrations.*
