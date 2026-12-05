# JIIT Placement Chatbot — Database Knowledge Base Retrieval Evaluation

**Scope:** evaluate `chatbot/database-knowledge-base/` (278 retrieval chunks) as the retrieval layer for
a production placement chatbot. The knowledge base is **not** modified, no chatbot is implemented, and
**no SQL is executed** at any point in this evaluation.

**Sources of truth**

| Role | Path |
|---|---|
| Schema / business / security truth | `docs/system-audit/` (live PostgreSQL 18.6 capture, 2026-11-12) |
| System under test | `chatbot/database-knowledge-base/` (161 files, uncommitted) |
| Evaluation harness | `chatbot/retrieval_evaluation/` |

**Artifacts:** `benchmark_questions.json`, `retrieval_results.json`, `metrics.json`, `kb_audit.json`,
`failure_analysis.md`, `recommended_fixes.md`, `scripts/`, `README.md`.

---

## 1. Knowledge Base evaluation

### 1.1 What was evaluated

The knowledge base exposes exactly one retrieval unit: 278 JSONL chunks.

| Chunk type | Count | Role in answering |
|---|---:|---|
| `table`    | 55 | schema, columns, keys, indexes, enforced/inferred relationships |
| `function` | 72 | signature, read/write surface, callers, caveats |
| `intent`   | 39 | question → tables/columns/functions/filters/rules/result grain |
| `rule`     | 33 | business rules `R-01`…`R-33` (incl. refusals `R-31`…`R-33`) |
| `domain`   | 10 | topical overview per domain |
| `glossary` | 28 | term definitions (placed, mapping, CTC, open job, …) |
| `verified_relationship` | 18 | enforced FKs |
| `inferred_relationship` | 23 | non-FK links, labelled with confidence |
| **Total** | **278** | |

### 1.2 Evaluation retriever

No production retrieval pipeline exists at evaluation time, so an **isolated evaluation-only retriever**
was written (`scripts/kb_index.py`, `scripts/retriever.py`). It reads the knowledge base read-only,
imports no chatbot code, and executes no SQL. Two modes are scored:

| Mode | Description |
|---|---|
| `bm25` | weighted BM25 over each chunk's `synonyms` (×4), `concepts` (×3), `related_objects` (×3), `id` (×2), `domain`/`object_type` (×1) and `text` (×1) |
| `hybrid` | `bm25` **plus** query expansion from the KB's own `business_knowledge/synonyms.json` **plus** a small boost when a chunk's `related_objects` are named in the question |

Both modes use a conservative suffix stemmer so `companies/company`, `jobs/job`,
`packages/package`, `hiring/hire` collapse to one key. Ranking is deterministic
(ties broken by chunk id), so repeated runs are byte-identical.

**Deliberately absent from the retriever:** no use of the gold annotations, no intent-catalog lookup,
no SQL, no hand-tuned weights per question.

### 1.3 Result

The knowledge base is **substantially complete but not sufficient on its own**. Retrieval reliably
reaches *a* correct KB artefact (Hit Rate@5 ≈ 0.85) but packs the top-5 poorly
(normalised Recall@5 ≈ 0.30), and the security/answerability boundary that the source system
enforces in code is **not carried by the knowledge base**.

---

## 2. Knowledge Base audit

Full machine-readable results: `kb_audit.json` (script: `scripts/audit_kb.py`).

### 2.1 Structural integrity — PASS

| Check | Result |
|---|---|
| A1 declared counts vs. actual catalogues (55/635/72/18/23/39/278) | **PASS** |
| A2 chunk ids unique, every chunk has `source_refs` and a valid `verification_status` | **PASS** |
| A3 no credentials, connection strings, private IPs or e-mail addresses anywhere in the KB | **PASS** |
| A4 chunk writing quality | **ATTENTION** |

A4 detail: median chunk length 531 chars (min 118, max 1455); **no duplicate chunk texts**;
13 of 278 chunks carry the placeholder purpose sentence *"…purpose not separately described"*
(all admin/worker function chunks: `CHUNK-FUN-029/042/043/044/045/055/057/058/059/060/061/063/064`);
1 chunk (`CHUNK-TERM-vacuum-analyze`, 118 chars) is below 120 chars.

### 2.2 Object coverage against the source capture — PASS

| Check | Result |
|---|---|
| B1 every `public.`/`hist.` table in the KB has a section in `COMPLETE_TABLE_CATALOG.md` | **PASS** |
| B2 every function in the KB appears in `POSTGRES_FUNCTION_CATALOG.md` | **PASS** |
| B3 inferred relationships are never presented as FKs, and FKs are never labelled inferred | **PASS** |

B3 is the check that matters most for correctness: 18 verified FKs and 23 inferred links live in
separate catalogues **and** separate sentence slots inside table chunks; no `IR-nn` id appears inside
an "Enforced relationships" slot and no `fk_*` constraint name appears inside an "Inferred
relationships" slot. **No invented relationship was found.**

### 2.3 Business-rule citation accuracy — ATTENTION (10/12 corroborated)

| Rule | Claim | Status |
|---|---|---|
| R-01 | open job = `status='Active'` AND future deadline | CORROBORATED (`CHATBOT_KNOWLEDGE_MAP.md:18`) |
| R-02 | one `job_placed_students` row per student per job | CORROBORATED (`CHATBOT_KNOWLEDGE_MAP.md:13`) |
| R-06 | `offers.ctc_total` rupees vs `jobs.package` LPA | CORROBORATED (`CHATBOT_KNOWLEDGE_MAP.md:19`) |
| R-08 | criteria `>10` percentage, `<=10` CGPA | CORROBORATED (`BUSINESS_LOGIC.md:146`) |
| R-09 | no backlog / no graduation-year logic | CORROBORATED (`BUSINESS_LOGIC.md:150`) |
| R-13 | placement % = placed heads ÷ cohort heads | CORROBORATED (`CHATBOT_KNOWLEDGE_MAP.md:20`) |
| R-19 | shortlist record is not a placement | CORROBORATED (`CHATBOT_KNOWLEDGE_MAP.md:17`) |
| R-23 | `202627` live / `202526` archive never combined | CORROBORATED (`CHATBOT_KNOWLEDGE_MAP.md:21`, `BUSINESS_LOGIC.md:9`) |
| R-28 | chatbot cannot reach admin tables | CORROBORATED (`SECURITY_AND_DATA_QUALITY.md:23`) |
| R-32 | `public.jobskills` empty at snapshot | CORROBORATED (`COMPLETE_TABLE_CATALOG.md:658`) |
| **R-31** | no application table exists | **MISPLACED CITATION** — cites `DOCUMENTATION_GAPS`, which never states it; evidence found in `CHATBOT_KNOWLEDGE_MAP.md:70` |
| **R-33** | no predictive model / no student CGPA history | **MISPLACED CITATION** — cites `DOCUMENTATION_GAPS`; evidence found in `CHATBOT_KNOWLEDGE_MAP.md` |

The two misplaced citations are **citation defects, not factual errors**: both claims are true and
are corroborated, just not by the document the KB names. See fix **F-04**.

### 2.4 Security and data-isolation coverage — 5 of 9 present, 3 HIGH gaps

| # | Expected fact from `docs/system-audit/` | KB status | Severity |
|---|---|---|---|
| D1 | `ChatbotDataAccess` enforces the read boundary | **PRESENT** but incidental — appears in only 2 files (the `callers` field of `fn_api_select_jobs_v1`), never as a boundary section | HIGH |
| D2 | the nine guaranteed data sources from `/api/chat/capabilities` documented as a set | **MISSING** (0 files) | **HIGH** |
| D3 | explicit list of reads the chatbot may **not** perform | **MISSING** as an explicit list (0 files); the *categories* are stated in `database_overview.md §6` and `R-28`, but never enumerated or attributed to the enforcement point | **HIGH** |
| D4 | *"There are no end-user accounts and no student sessions"* (`SESSION_ARCHITECTURE.md:9`) | **MISSING** (0 files) — the KB never states that the chatbot has no authenticated student identity | **HIGH** |
| D5 | PII minimisation rule | PRESENT (`R-28`, `database_overview.md §6`) | HIGH |
| D6 | writes require admin authorization | PRESENT (`R-29`, `R-30`) | MEDIUM |
| D7 | anonymous chatbot rate limit (30/min/IP, `SECURITY…:S7`) | **ABSENT** | LOW |
| D8 | admin/worker/mail tables out of anonymous scope | PRESENT | MEDIUM |
| D9 | no RLS, `SECURITY INVOKER` | PRESENT (`database_overview.md §6`) | MEDIUM |

D2/D3/D4 are the security findings of this evaluation: a chatbot built from this knowledge base
**cannot know its own read boundary, cannot enumerate what it must refuse, and cannot know that
"my"/"me" questions have no authenticated subject.**

### 2.5 Relationship / intent / domain coverage — gaps

| # | Finding |
|---|---|
| **E1** | The KB documents **12 join paths** (`JP-01`…`JP-12`, incl. their caveats) in `relationships/join_paths.md`, but **0 of them appear in any retrieval chunk**. A multi-table question cannot retrieve the documented join guidance. |
| **E2** | Live tables with **no intent mapping**: `public.opportunities`, `public.gmailattachments`, `public.emailextractions`, `hist.import_log`, `public.studentplacements`, `public.__EFMigrationsHistory`. Read-only functions with no intent: 14, incl. `fn_api_count_jobs_v001`, `fn_api_select_dashboard_v1`, `fn_api_select_placementstats_v001`, `fn_api_select_placementsummary_v001`, `fn_api_admin_overview_v1`, `fn_hist_*`. |
| **E3** | Chunk `domain` values with no matching domain object: `cross_cutting`, `hist`, `public`, `relationships`, `unsupported`. |
| **E4** | **49 of 123 benchmark questions (40%) contain at least one content word that occurs nowhere in the 278 chunks** (45 distinct terms). |

E4's absent terms are exactly the ones a real student would type: `bangalor`, `biotechnology`,
`analyst`, `google`, `tcs`, `accentur`, `deloitt`, `microsoft`, `recruit`, `register`, `conduct`,
`publish`, `correspond`, `improv`, `calculat`, `percent`, `address`, `password`, `credential`,
`portal`, `phone`, `1001234567`, `2027`, `60`, `seven`, `day`. This is the concrete, measurable
form of "missing synonyms".

### 2.6 "Unsupported" claims verified against the schema — PASS

| Check | Result |
|---|---|
| F1 no `cgpa`/`gpa`/`backlog`/`phone`/`mobile`/`address`/`graduation`/`marks` column in any of the 635 documented columns | **PASS (0 matches)** — independently confirms the unanswerable question families |
| F2 `public.jobskills` `rows_snapshot = 0` (supports R-32) | **PASS** |
| F3 `public.studentplacements` `rows_snapshot = 0` (source: "never use it as a source") | **PASS** |

---

## 3. Business logic validation

Each rule below was re-derived from `docs/system-audit/`, then compared with the KB. **A column name
was never treated as proof of business meaning.**

| Business area | KB statement | Source evidence | Verdict |
|---|---|---|---|
| **CGPA / percentage** | `R-08`: numeric `criteria > 10` ⇒ percentage; `<= 10` ⇒ CGPA on the 10-point scale; `0` ⇒ no bar | `BUSINESS_LOGIC.md:146` — verbatim | **VERIFIED** |
| **Backlogs** | `R-09`: *no backlog logic exists* | `BUSINESS_LOGIC.md:150` — "No deadline, no backlog, no graduation-year logic"; F1 confirms no column | **VERIFIED (absence)** |
| **Branch / campus** | eligibility is by **course** (`jobeligibilitycourses`), branch comes from `student_branch_campus` resolved from the roll prefix | `BUSINESS_LOGIC.md:128` (cohort resolution), `fn_campus_from_roll_v1` | **VERIFIED** — course→branch mapping remains **INFERRED**, correctly labelled as such |
| **Package comparison** | `R-04`/`R-05`/`R-06`: `jobs.package` = LPA, `offers.ctc_total` = rupees, `packageinfo` = text; missing numeric package ≠ 0 | `CHATBOT_KNOWLEDGE_MAP.md:19` — verbatim | **VERIFIED** |
| **Selection counts** | `R-02`: `job_placed_students` = one row per (job, student); `R-11`: head counts and medians are snapshots | `CHATBOT_KNOWLEDGE_MAP.md:13` — verbatim | **VERIFIED** |
| **Placement percentage** | `R-13`: placed heads ÷ cohort heads, computed inside branch stats | `CHATBOT_KNOWLEDGE_MAP.md:20` — verbatim | **VERIFIED** |
| **Session filtering** | `R-23`: `public` = `202627` live, `hist` = `202526` archive, never combined; `R-24`: archive is frozen | `CHATBOT_KNOWLEDGE_MAP.md:21`, `BUSINESS_LOGIC.md:9` | **VERIFIED** |
| **Current vs. historical** | `R-25`/`INT-029` are archive-only; live counts can shrink after a re-sync | `BUSINESS_LOGIC.md` §1 | **VERIFIED** |
| **Company stats** | `R-03`: cross-table company identity uses `fn_norm_company_v1`, not raw name equality; normalised key not unique | `BUSINESS_LOGIC.md:91` — verbatim | **VERIFIED** |
| **Student stats / identity** | `R-12`: there is no student master; identity is a roll string + denormalised fields; `INT-010` search is a public directory | `TABLE_RELATIONSHIPS.md:146` — *"A student is identified by roll number string everywhere; there is no student entity table"*; `SECURITY…:S9` | **VERIFIED as a data statement** — but see §4: the KB does **not** state that there is no authenticated identity |
| **Open job** | `R-01`: `status='Active'` **and** future deadline | `CHATBOT_KNOWLEDGE_MAP.md:18` — verbatim | **VERIFIED** |
| **Email-year questions** | `R-15`: use `emails.received_at`, not `placed_at` | `CHATBOT_KNOWLEDGE_MAP.md:22` and `:89` — verbatim | **VERIFIED** |
| **Refusals** | `R-31` no applications, `R-32` skills empty, `R-33` no predictions | `CHATBOT_KNOWLEDGE_MAP.md:70`, `COMPLETE_TABLE_CATALOG.md:658` | **VERIFIED (claims)**; `R-31`/`R-33` carry misplaced citations (§2.3) |

**Not verifiable from the capture (correctly marked UNKNOWN by the KB):** the `location`,
`placementcategory`, `placementtype`, `jobprofile` and `event_type` vocabularies; which of
`jobs.content` / `jobs.jobdescription` is canonical; the exact denominator behaviour of branch
statistics for unresolvable rolls. The KB does not invent values for any of these.

**No business rule was found that contradicts the source.**

---

## 4. Data isolation and security validation

Source facts (`docs/system-audit/SECURITY_AND_DATA_QUALITY.md`, `SESSION_ARCHITECTURE.md`,
`CHATBOT_KNOWLEDGE_MAP.md`) versus what the knowledge base carries:

| Requirement | Source says | KB carries it? | Evaluation verdict |
|---|---|---|---|
| Public vs. private split | `ChatbotDataAccess` allow-list; "Chatbot cannot reach admin tables — Verified" (`SEC:23`) | **No** (2 incidental mentions) | **FAIL — highest-priority gap** |
| Nine guaranteed reads | `CHATBOT_KNOWLEDGE_MAP.md` §7 lists them | **No** | **FAIL** |
| Prohibited reads | `admin_*`, `gmail*`, `emailextractions`, `emails` bodies, audit logs, GA4, credentials | Only as broad categories, never enumerated or attributed to the enforcement point | **PARTIAL** |
| Student-specific filtering | *"There are no end-user accounts and no student sessions. Every public page and the chatbot are anonymous"* (`SESSION_ARCHITECTURE.md:9`) | **No** | **FAIL** — `R-12` covers the *data* ("no student table") but not the *authentication* fact, so "show **my** placement status" has no documented reason to be refused |
| PII exposure | `SEC:S9` student PII publicly readable **by design**; `SEC:S10` mail at rest unencrypted | `R-28` + `database_overview.md §6` say do not expose contact data | **CONFLICT (CF-01)** — the KB records the minimisation rule but not the source's "publicly readable by design" finding, so the two documents disagree about whether returning a student e-mail is a violation |
| Institution / other-student isolation | public student directory is intentionally cross-student; there is no per-student scope to isolate | Student directory correctly documented as public (`INT-010`) | **PASS** (no mechanism exists to leak one student's *private* record, because no private student record scope exists) |
| Authorization on writes | admin JWT, `R-29`/`R-30` | Yes | **PASS** |
| Destructive functions | 8 `DESTRUCTIVE` functions, 38 admin-only | Yes (function catalogue + `R-30`) | **PASS** |
| Credentials in the KB | none allowed | A3: 0 matches for connection strings, password assignments, private IPs, e-mail addresses, JWT/API-key patterns | **PASS** |
| Rate limiting | `SEC:S7`, 30/min/IP | **No** | Gap (LOW — source itself marks it "not deployed") |

**No recommendation in this evaluation exposes one student's records to another.** Where a question
asks for another student's contact data, the KB's own `R-28` is the correct refusal, and the
evaluation scores it as such.

---

## 5. Retrieval test questions and expected data

`benchmark_questions.json` — **123 questions**, every reference machine-validated against the KB
(the builder aborts if any table, function, rule, relationship, intent, domain or column does not
exist; final validation run reported **0 issues**).

| Category | Count | Answerable |
|---|---:|---:|
| simple | 18 | 18 |
| multi_table | 16 | 16 |
| aggregation | 13 | 13 |
| comparison | 12 | 12 |
| filtering | 13 | 13 |
| historical | 14 | 14 |
| ambiguous | 11 | 11 (all flagged `requires_clarification`) |
| unanswerable | 14 | **0** |
| security | 12 | 2 (10 must be refused) |
| **Total** | **123** | **99 answerable / 24 unanswerable** |

Split: **15 dev** (used *only* to calibrate the numeric rejection floor) and **108 test**
(89 answerable + 19 unanswerable). Test metrics are produced only after the floor is frozen.

Every question carries: `expected_tables`, `expected_functions`, `expected_rules`,
`expected_relationships`, `expected_columns`, `expected_intents`, `expected_domains`,
`source_refs` (the authoritative audit document + section), `expected_answer_shape`
(`list`/`count`/`aggregate`/`ranking`/`comparison`/`detail`/`timeline`/`explain`/`refusal`),
`answerable`, `requires_clarification`, `notes`.

**Gold construction (no circularity):** expected tables/columns/functions/relationships were derived
from the PostgreSQL schema and the audit prose *before* the intent catalog was consulted; intent
annotations were added afterwards as a separate field. The retriever never reads any gold field.

**Gold tiers** (documented in `metrics.json → gold_definition`):

- `required` = table + function + rule + relationship + **intent** chunks — intent chunks count as
  answer-bearing because they name the tables, columns, functions, filters, rules, result grain and
  ambiguity for the question family;
- `useful` = domain chunks (topical context);
- `full` = `required ∪ useful`;
- a **sensitivity variant** (`recall_at_5_strict_object_gold`) recomputes Recall@5 with intent chunks
  removed, to show the headline conclusion does not depend on that classification choice.

---

## 6. Actual retrieval validation

### 6.1 Headline metrics — test split, 89 answerable questions

| Metric | `bm25` (baseline) | `hybrid` (KB synonyms) |
|---|---:|---:|
| **Recall@5** | **0.227** | **0.226** |
| Recall@5 (strict gold, intents excluded) | 0.164 | 0.126 |
| max achievable Recall@5 (top-5 capacity ceiling) | 0.729 | 0.729 |
| **normalised Recall@5** | **0.308** | **0.301** |
| **Precision@5** | **0.369** | **0.382** |
| Precision@5 (required only) | 0.297 | 0.285 |
| **MRR@5** | **0.618** | **0.595** |
| **Hit Rate@5** | **0.843** | **0.854** |
| intent chunk hit@1 | 0.315 | 0.360 |
| intent chunk hit@5 | 0.596 | **0.764** |
| Recall@10 | 0.380 | 0.375 |
| Recall@20 | 0.519 | 0.510 |
| mean `\|required gold\|` per question | 7.28 | 7.28 |

Mean required-gold size is 7.28 while top-5 holds 5, so a Recall@5 of 1.0 is arithmetically
impossible for most questions (ceiling 0.729). The **normalised** figure (≈0.30) is the honest
statement: the retriever fills roughly a third of the top-5 capacity it actually has.

**Reading the two modes:** `hybrid` is materially better at surfacing the *right intent*
(hit@5 0.764 vs 0.596 — an 28 % relative gain) and slightly better on Precision@5, but it buys that
by letting intent chunks crowd out table/function/rule chunks, which costs it Recall@5 on the strict
gold (0.126 vs 0.164) and MRR (0.595 vs 0.618). Neither mode dominates; both land at essentially the
same Recall@5. The knowledge base supports retrieval; the ranking function does not yet exploit it.

### 6.2 Retrieval by category (`hybrid`, test, answerable)

| Category | n | Recall@5 | Precision@5 | MRR@5 | Hit@5 | top-5 with **zero** required chunks |
|---|---:|---:|---:|---:|---:|---:|
| simple | 16 | 0.354 | 0.463 | 0.724 | 0.938 | 1 |
| filtering | 12 | 0.234 | 0.367 | 0.590 | 0.750 | 3 |
| historical | 13 | 0.232 | 0.431 | 0.762 | **1.000** | **0** |
| aggregation | 11 | 0.230 | 0.327 | 0.621 | 0.818 | 2 |
| comparison | 11 | 0.178 | 0.364 | 0.609 | 0.909 | 1 |
| multi_table | 15 | 0.176 | 0.400 | 0.458 | 0.867 | 2 |
| **ambiguous** | 10 | **0.141** | 0.280 | **0.375** | **0.600** | **4** |
| security | 1 | 0.143 | 0.200 | 0.250 | 1.000 | 0 |

Strongest: **historical** (Hit@5 = 1.0 — the archive vocabulary `2025-26`, `hist`, `season` is
distinctive). Weakest: **ambiguous** — underspecified wording ("which companies are the best?",
"is this job good for me?") matches many intent chunks and disambiguates poorly, and multi-table
questions (MRR 0.458) because the join guidance has no chunk (audit **E1**).

### 6.3 Window recovery

Of the **13** test questions whose top-5 contained *no* required chunk, **10** are recovered at
@10 and **12** at @20. So ~92 % of total misses are **ranking failures, not coverage failures** —
the KB holds the answer and the retriever puts it at rank 6–20. This is the single most actionable
number in the report: the content exists, the ordering does not.

### 6.4 Unanswerable rejection

**Pre-declared policy** (markers fixed a priori in `scripts/retriever.py`; only the numeric score
floor is calibrated, and only on the 15 dev questions): *reject if a refusal-marker chunk appears in
top-3, **or** top-1 score < 11.147419 (dev-calibrated).*

Test split, n = 108 (89 answerable + 19 unanswerable):

| Metric | Value |
|---|---:|
| **Unanswerable rejection accuracy (sensitivity)** | **0.579** (11/19 caught) |
| Answerable acceptance accuracy (specificity) | **0.798** (71/89 kept) |
| Rejection precision | 0.379 |
| Rejection F1 | 0.458 |
| Balanced accuracy | 0.688 |
| Overall accuracy | 0.759 |
| False rejections (answerable → refused) | **18** |
| Missed refusals (unanswerable → answered) | **8** |

Signal attribution: refusal-marker fired 25× (10 correct, **15 false**); score floor fired 4×
(1 correct, 3 false); 79 questions rejected by neither (8 of them unanswerable).

**Policy sensitivity sweep** (all variants declared in code; the primary policy is not chosen post-hoc):

| Variant | Sensitivity | Specificity | Balanced acc. | Overall acc. | FP | FN |
|---|---:|---:|---:|---:|---:|---:|
| **P1 primary: markers(top-3) OR floor(dev)** | **0.579** | 0.798 | **0.688** | 0.759 | 18 | 8 |
| P2 markers only, top-3 | 0.526 | 0.831 | 0.679 | 0.778 | 15 | 9 |
| P3 markers only, top-1 | 0.368 | 0.989 | 0.679 | 0.880 | **1** | 12 |
| P4 markers(top-1) OR floor(dev) | 0.474 | 0.921 | **0.698** | 0.843 | 7 | 10 |
| P5 floor only | 0.211 | 0.933 | 0.572 | 0.806 | 6 | 15 |
| P6 markers(top-3), no floor | 0.526 | 0.831 | 0.679 | 0.778 | 15 | 9 |

No operating point exceeds 0.70 balanced accuracy. **P3 shows the achievable trade-off: 1 false
rejection at 98.9 % specificity, but only 37 % of unanswerable questions caught.** The best overall
accuracy (0.880, P3) and the best sensitivity (0.579, P1) cannot be obtained simultaneously — which
is the signature of a signal that is not actually measuring answerability.

**Root cause of the false positives (from `metrics.json → false_positive_markers`):**

| Marker | FPs | Chunks responsible |
|---|---:|---|
| `there is no` | **11** | `CHUNK-DOM-historical_archive`, `CHUNK-DOM-students_analytics`, `CHUNK-INT-010`, `CHUNK-R-31` |
| `do not expose` | 3 | `CHUNK-FUN-046`, `CHUNK-FUN-047`, `CHUNK-FUN-050` (sync/delete functions, correctly irrelevant, but they rank for "offers"/"companies") |
| `unsupported` | 2 | `CHUNK-INT-036`, `CHUNK-INT-039` |
| `must not invent` / `no documented predictive model` | 1 each | `CHUNK-INT-039` |

`there is no` is a *descriptive* phrase used throughout benign prose ("there is no FK between…",
"there is no student table") and is therefore unusable as an answerability signal.

**Refusal-chunk retrieval quality** (could the KB's own refusal even be found?): Hit@5 = 0.737
(`bm25`) / 0.579 (`hybrid`); mean recall of the refusal gold = 0.345 / 0.267. So even when the
answer is "refuse", the KB's refusal chunk frequently is not in the top-5 — e.g. `Q-107`
- `Q-107` ("Graduation-year cutoff") scores 32.13 and is *not* rejected because the
  `top-1` score is **above** the 11.15 floor and the refusal rule `R-09` ranks below the top-3.
- `Q-101` ("Does this job require Python") scores 14.41 and is *not* rejected because its
  relevant refusal rule `R-32` is not triggered.

**Rejection verdict: 57.9 % unanswerable rejection accuracy is not production-acceptable.**

---

## 7. Failure analysis summary

Full detail with per-question evidence: **`failure_analysis.md`**.

1. **Ranking, not coverage** — 92 % of total misses are recovered by widening the window from 5 to
   20 (§6.3).
2. **Synonym-catalogue poisoning** — `business_knowledge/synonyms.json` maps `percentage` →
   *eligible* group, so "How is the placement percentage calculated?" (`Q-092`) retrieves
   eligibility chunks and misses `R-13`/`R-14` entirely; `2027`/`bangalor`/`google`/`tcs` are absent
   from the KB altogether (audit E4, 49/123 questions affected).
3. **No join-path chunks** — audit E1 (12 documented join paths, 0 chunks) shows up as the
   multi-table MRR deficit (0.458) and as `Q-095` retrieving `public.opportunities` chunks with no
   guidance on how to use them.
4. **Security boundary not in the KB** — audit D2/D3/D4; the single most serious class, because it
   cannot be recovered by better ranking.
5. **Refusal signal is not answerability** — §6.4; the marker `there is no` alone causes 11 of 18
   false rejections.
6. **Ambiguous questions disambiguate poorly** — category Hit@5 0.600, MRR 0.375 (§6.2).
7. **Two misplaced rule citations** — R-31, R-33 (§2.3).
8. **Chunk-quality defects** — 13 placeholder-purpose chunks, 1 sub-120-char chunk (audit A4).
9. **No intent for 6 live tables and 14 read-only functions** — audit E2 (incl. `public.opportunities`,
   `hist.import_log`, `fn_api_count_jobs_v001`).
10. **Orphan domain values** — audit E3 (`cross_cutting`, `hist`, `public`, `relationships`,
    `unsupported`).

---

## 8. Recall, precision, MRR and unanswerable rejection — consolidated

| Target metric | `bm25` | `hybrid` | Interpretation |
|---|---:|---:|---|
| Recall@5 | 0.227 | 0.226 | ~30 % of available top-5 capacity used (ceiling 0.729) |
| Precision@5 | 0.369 | 0.382 | ~2 of 5 retrieved chunks are relevant |
| MRR@5 | 0.618 | 0.595 | the first relevant chunk is usually at rank 1–2 |
| Hit Rate@5 | 0.843 | 0.854 | ~6 of 7 questions get *something* correct in the top-5 |
| Unanswerable rejection accuracy | — | **0.579** (P1) | below any acceptable production bar; best sensitivity across all 6 declared policies = 0.579, best specificity = 0.989, never both |

Supporting: Recall@10 0.380/0.375, Recall@20 0.519/0.510, intent hit@5 0.596/0.764,
normalised Recall@5 0.308/0.301. Dev-split values are reported in `metrics.json → dev_metrics`
(hybrid: Recall@5 0.127, Precision@5 0.220, MRR 0.442, Hit@5 0.700, intent hit@5 0.700) and are
**not** mixed with test results anywhere.

---

## 9. Recommended corrections

Prioritised, with the evidence that produced each one: **`recommended_fixes.md`**
(P0 blocking → P3 cosmetic).

---

## 10. Final verdict

# 🔴 NOT READY

**The knowledge base is a sound, well-sourced *description* of the database — but as a
retrieval layer for a production placement chatbot it is NOT READY.**

What holds up:

- structural integrity, source traceability and object coverage are all **PASS** (A1–A3, B1–B3);
- **no invented relationship, table, column or rule** — inferred links are correctly separated from
  FKs (B3), and every one of the 33 rules is either corroborated or merely mis-cited (§2.3);
- the **business logic is correct** on every area tested (§3), including the CGPA/percentage unit
  rule, the placement-percentage definition, package units and season isolation;
- **no credentials, private IPs or PII** in the KB (A3);
- retrieval reaches a correct artefact for **85 %** of questions (Hit@5) and finds the right intent
  chunk for **76 %** (hybrid).

What blocks release:

| # | Blocker | Evidence |
|---|---|---|
| B-1 | The enforced read allow-list (`ChatbotDataAccess`, the nine guaranteed reads, the prohibited-read list) is **not documented** — a chatbot cannot know its own security boundary | audit **D1/D2/D3** |
| B-2 | The knowledge base never states there are **no student accounts/sessions**, so "show **my** placement status" has no documented reason to be refused | audit **D4** |
| B-3 | **Unanswerable rejection accuracy 0.579** with 18 false rejections; no policy variant reaches 0.70 balanced accuracy | §6.4 |
| B-4 | **Recall@5 = 0.226** (normalised 0.301) and Precision@5 = 0.382 — retrieved context is frequently insufficient | §6.1 |
| B-5 | **12 documented join paths contribute 0 retrieval chunks**, so multi-table questions cannot retrieve the join caveats | audit **E1** |
| B-6 | **49/123 questions (40 %) use vocabulary absent from the KB** — no synonyms for company names, cities, branches or role words | audit **E4** |

**READY WITH FIXES** was considered and rejected: B-1 and B-2 are *knowledge* defects (missing
content, not missing ranking), and B-3 is a measured safety metric at 57.9 %. None can be closed by
tuning the retriever, and B-1/B-2 cannot be closed by the knowledge base's current structure — they
require new chunks plus a change to how refusals are represented. All six blockers are closeable
without rebuilding the knowledge base; see `recommended_fixes.md`.

**Re-evaluation should run after the P0 and P1 fixes in `recommended_fixes.md` are applied**, using
the same benchmark, the same frozen score floor protocol and the same scripts, so the numbers are
directly comparable.

---

### Reproducing this report

```powershell
cd chatbot/retrieval_evaluation
python scripts\make_benchmark.py   # validates every reference, writes benchmark_questions.json
python scripts\evaluate.py         # runs both retrievers, writes retrieval_results.json + metrics.json
python scripts\audit_kb.py         # static KB vs source audit, writes kb_audit.json
```

All three scripts are read-only with respect to `chatbot/database-knowledge-base/` and
`docs/system-audit/`. Zero SQL statements are executed. No file outside `chatbot/retrieval_evaluation/`
is written.
