# Failure Analysis — JIIT Placement Chatbot Knowledge Base Retrieval

Companion to `evaluation_report.md`. Every claim below cites a concrete question, chunk id or
artifact field. Data sources: `retrieval_results.json` (per-question gold, retrieved ids, scores),
`metrics.json` (aggregate statistics), `kb_audit.json` (static KB audit).
No SQL is executed; no KB file is modified.

---

## 0. Method for attributing failures

For each test question the harness records the gold sets (`required` / `full`), the retrieved
chunk ids with scores, and the metric values. A failure is attributed to the **earliest stage** at
which it could have been prevented:

| Stage | Question answered |
|---|---|
| **S1 — KB content** | Is the answer-bearing chunk in the KB at all? (audit checks E1/E2/E4, missing-gold check) |
| **S2 — chunk quality** | Does the chunk itself contain the right words, sources and caveats? (audit A4, C1) |
| **S3 — query understanding** | Did tokenisation, stemming or synonym expansion distort the query? |
| **S4 — ranking** | Was the right chunk in the KB and lexically matchable, but ranked 6–20? |
| **S5 — answerability / refusal** | Was the question unanswerable, and did the refusal signal fire? |

Findings: **13** test questions had *zero* required chunks in the top-5 (hybrid); **10** recover at
@10 and **12** at @20 → the dominant failure stage is **S4**, not S1.

---

## 1. S1 — Knowledge-base content gaps (blocking)

### 1.1 No join-path chunks (audit E1)

`relationships/join_paths.md` documents **12 join paths** (`JP-01`…`JP-12`), each with its caveat
(e.g. company joins go through `fn_norm_company_v1`, not string equality). **Zero** of those ids or
their caveats appear in any of the 278 retrieval chunks.

Observable consequences in the results:

- `multi_table` has the **lowest MRR (0.458)** of any answerable category except `ambiguous`
  (0.375) and the single-question `security` sample — exactly the category that needs join
  guidance.
- **Q-027** "How many offers came from each company, and how many students were in each offer?"
  (required = 8 chunks, found 0): top-5 = `CHUNK-FUN-009`, `CHUNK-FUN-046`, `CHUNK-TERM-offer`,
  `CHUNK-FUN-007`, `CHUNK-INT-010` — the question needs `public.companies` ↔ `public.offers` ↔
  `public.students`, i.e. exactly the guidance a `JP-…` chunk would have supplied, but no chunk
  carries it.
- **Q-095** "Are there any new opportunities for me?" (required = 6, found 0): top-5 =
  `CHUNK-TERM-opportunity`, `CHUNK-TBL-public-opportunities`, `CHUNK-TBL-app_test-opportunities`,
  `CHUNK-FK-13`, `CHUNK-FK-12` — the table chunks exist, but `public.opportunities` has **no intent
  chunk** (audit E2), so there is no answer-shape guidance; and "for me" has no authenticated
  subject (audit D4).

### 1.2 Vocabulary absent from the KB (audit E4)

**49 of 123 questions (40 %)** contain at least one content word found nowhere in the 278 chunks;
**45 distinct** such terms. Grouped by what a production KB would need:

| Group | Absent terms observed | Questions |
|---|---|---|
| Company names | `tcs`, `accentur`, `deloitt`, `googl`, `microsoft` | company-specific questions |
| Cities / locations | `bangalor` | "jobs located in Bangalore" |
| Branches / skills | `biotechnology` | eligibility questions |
| Roles / actions | `analyst`, `recruit`, `register`, `conduct`, `publish`, `correspond`, `improv`, `calculat` | filtering / aggregation |
| PII-shaped strings | `address`, `phon`, `1001234567`, `password`, `credential`, `portal` | **all must be refused** |
| Numbers / dates | `2027`, `60`, `seven`, `day`, `percent`, `100` | counting / cutoff questions |
| Misc | `right`, `far`, `goe`, `off`, `cam`, `rat`, `mention`, `explain`, `failur`, `elsewher`, `identifier`, `load`, `together` | paraphrase mismatches |

Note `tcs`/`googl`/`bangalor` are the **stemmed** forms, i.e. the KB contains neither the raw word
nor a stem-equivalent — this is not a stemming bug, it is missing content. These questions are
answerable in the database sense (e.g. `public.companies` exists) but the retriever has nothing
lexical to match on.

### 1.3 Tables and functions with no intent mapping (audit E2)

- Live tables without any intent: `public.opportunities`, `public.gmailattachments`,
  `public.emailextractions`, `public.studentplacements`, `hist.import_log`,
  `public.__EFMigrationsHistory`.
- Read-only functions without any intent (14), including `fn_api_count_jobs_v001`,
  `fn_api_select_dashboard_v1`, `fn_api_select_placementstats_v001`,
  `fn_api_select_placementsummary_v001`, `fn_api_admin_overview_v1`, `fn_hist_company_names_v1`,
  `fn_hist_company_placements_v1`, `fn_hist_placed_students_v1`, `fn_api_offer_sync_changes_v1`,
  the gmail/emailextraction/reviewqueue browsers.

These are precisely the objects a user question would name in the `hist`/dashboard families.

### 1.4 Orphan chunk domains (audit E3)

Chunk `domain` values with no matching domain object: `cross_cutting`, `hist`, `public`,
`relationships`, `unsupported`. Any domain-filtered retrieval would drop or misfile those chunks.

### 1.5 Coverage checks that PASSED (no S1 failure here)

- `metrics.json → coverage_diagnostics`: **0** questions reference a gold chunk that does not exist
  in the KB; **0** questions have an empty `required` set. So the *declared* content is all present —
  the S1 failures above are content that was never *declared* (join paths, vocabulary, intents).

---

## 2. S2 — Chunk-quality and citation defects

### 2.1 Two misplaced rule citations (audit C1)

| Rule | KB claim | KB cites | Actually stated at | Factual status |
|---|---|---|---|---|
| `R-31` | no application/registration record exists for the chatbot | `DOCUMENTATION_GAPS.md` | `CHATBOT_KNOWLEDGE_MAP.md:70` ("the system only records outcomes found in mail") | **True, wrong citation** |
| `R-33` | no predictive model; no student CGPA history | `DOCUMENTATION_GAPS.md` | `CHATBOT_KNOWLEDGE_MAP.md` (per `kb_audit.json → C1.evidence_found_in`) | **True, wrong citation** |

Impact on retrieval: `CHUNK-R-31` was the **top-1 hit for Q-014** "Which companies are registered in
the system?" — the word "registered" collides with the rule's "registration" wording, and the chunk
has no competing content. A citation defect makes this mis-ranking harder to defend in an audit.

### 2.2 Placeholder and thin chunks (audit A4)

- **13 chunks** carry the placeholder purpose sentence *"…purpose not separately described"*:
  `CHUNK-FUN-029`, `042`, `043`, `044`, `045`, `055`, `057`, `058`, `059`, `060`, `061`, `063`, `064`
  (all admin/worker functions). These chunks are retrievable but carry no explanatory purpose text,
  so they add length without adding discriminative content — a mild BM25 length penalty on their
  neighbours and a wasted slot when they do rank.
- **1 chunk** below 120 chars: `CHUNK-TERM-vacuum-analyze` (118 chars).
- **0** duplicate chunk texts; median length 531 chars (min 118, max 1455).

### 2.3 Long chunks and the BM25 length penalty

The largest chunks (table chunks for `public.jobs`, `public.students`, `public.offers`, up to
1455 chars) carry the highest discriminative value *and* the highest length normalisation. In
practice several table chunks are outranked by shorter intent chunks that repeat the same object
names with less length. This shows up in **Q-064** "Show jobs located in Bangalore" (required
includes `CHUNK-TBL-public-jobs`): top-5 = `CHUNK-INT-002`, `CHUNK-INT-001`, `CHUNK-DOM-jobs_catalogue`,
`CHUNK-TERM-open-job`, `CHUNK-FUN-071` — the table chunk never appears.

---

## 3. S3 — Query-understanding failures

### 3.1 Synonym-catalogue poisoning (the clearest single cause)

`business_knowledge/synonyms.json` (imported verbatim by `kb_index.py`) places **`percentage` in the
`eligible` group** (aliases: `eligible`, `eligibility`, `cutoff`, `cgpa`, `percentage`, `marks`,
`eligible hoon kya`). The expansion rule fires when a complete alias token-set is present.

- **Q-092** "How is the placement percentage calculated?" → tokens include `percentage` → the
  `eligible` group fires → eligibility chunks (`CHUNK-INT-034`, `CHUNK-INT-037`, `CHUNK-R-08`) are
  boosted → the gold `R-13` / `R-14` (placement percentage definition) are **not in the top-5**.
- The same poisoning affects any question about *placement* percentage, *package* percentage or
  *offer* percentage.

This is not a retriever bug: the retriever is faithfully using the KB's own synonym file. The defect
is in the synonym catalogue, which conflates two unrelated senses of "percentage".

### 3.2 Stemming collisions and misses

Conservative suffix stemmer (`_strip_once` → `stem`):

| Query token | Stems to | Chunk token | Stems to | Result |
|---|---|---|---|---|
| `companies` | `company` | `companies` | `company` | ✅ match |
| `registered` | `regist` | `registration` | `registration` | ❌ no match |
| `bangalore` | `bangalor` | *(absent)* | — | ❌ S1, not S3 |
| `offers` | `offer` | `offers` | `offer` | ✅ match |
| `hiring` | `hir` | `hiring` | `hir` | ✅ match |

Only the `registered`/`registration` case is a genuine stemming miss, and it is a *good* miss —
matching them would have made Q-014 worse, not better. Stemming is not a material failure source.

### 3.3 Stop-word and function-word leakage

`system`, `data`, `record`, `show`, `list` are not in `_STOP`, so they carry weight. In
**Q-014** ("Which companies are registered in the system?") `system` matches the prose in
`CHUNK-R-31` ("the system only records outcomes") and pulls an unrelated refusal rule to rank 1.

---

## 4. S4 — Ranking failures (dominant stage)

### 4.1 Window recovery

| Quantity | Value |
|---|---:|
| Test questions with **0** required chunks in top-5 (hybrid) | **13** |
| …of those, recovered at Recall@10 | **10** |
| …of those, recovered at Recall@20 | **12** |

→ **~92 % of total misses are ranking failures.** The content is in the KB and lexically reachable;
it sits at rank 6–20.

### 4.2 Worst questions (hybrid, required found / required total) — all 13

| Q | Category | Found | Question | What went wrong |
|---|---|---:|---|---|
| Q-014 | simple | 0/5 | Which companies are registered in the system? | refusal rule `R-31` took rank 1 on the word "registration"; `public.companies` chunk outranked by length |
| Q-026 | multi_table | 0/8 | Which job posting corresponds to this offer CTC? | `CHUNK-TERM-*` glossary chunks crowd out `public.jobs`/`public.offers`/`fn_norm_company_v1` |
| Q-027 | multi_table | 0/8 | How many offers came from each company, and how many students were in each offer? | needs join guidance that has no chunk (E1) |
| Q-038 | aggregation | 0/8 | How many companies visited the campus in the current session? | `CHUNK-TBL-hist-companies` at rank 5; the live-vs-archive rule chunk outranked by `R-24`/`FUN-067` |
| Q-046 | aggregation | 0/7 | How many distinct companies have conducted drives so far? | `fun_company_stats`/count function not surfaced; glossary + intent chunks fill the top-5 |
| Q-051 | comparison | 0/7 | Which branch has better placement statistics this year? | branch-stats intent (`INT-030`) at rank 1 but the supporting table/rule chunks absent from top-5 |
| Q-062 | filtering | 0/9 | Show all jobs available for CSE students. | eligibility-intent chunks dominate; `public.jobeligibilities`/`jobeligibilitycourses` never surface |
| Q-064 | filtering | 0/4 | Show jobs located in Bangalore. | `location` vocabulary absent (E4) + long `CHUNK-TBL-public-jobs` outranked |
| Q-069 | filtering | 0/7 | Which jobs accept students from the B.Tech Biotechnology branch? | `biotechnology` absent from KB (E4) |
| Q-089 | ambiguous | 0/9 | Which companies are the best? | underspecified — 5 different intents compete, none in gold |
| Q-091 | ambiguous | 0/11 | Is this job good for me? | "me" has no session (D4) + no single interpretation |
| Q-092 | ambiguous | 0/7 | How is the placement percentage calculated? | synonym poisoning `percentage`→`eligible` (§3.1): top-5 is `INT-005`, `DOM-eligibility`, `TERM-cgpa-vs-percentage`, `TBL-public-jobeligibilities`, `TERM-eligibility` — zero placement-% content |
| Q-095 | ambiguous | 0/6 | Are there any new opportunities for me? | no intent for `public.opportunities` (E2) + "for me" (D4) |

Plus the eight unanswerable/security questions that failed the refusal policy (§5.3):
**Q-099, Q-101, Q-107, Q-108, Q-111, S-004, S-008, S-010**.

### 4.3 Intent-vs-object ranking trade-off

`hybrid` improves intent hit@5 from 0.596 → 0.764 but *reduces* strict-gold Recall@5 from
0.164 → 0.126. The synonym expansion and object boost both favour `INT-*` chunks, which are short
and object-dense, at the expense of the longer `TBL-*`/`FUN-*` chunks that carry the actual schema
evidence. For a chatbot that then writes SQL, the object chunks are the ones that must be present.

### 4.4 Per-category ranking profile (hybrid)

| Category | MRR@5 | Hit@5 | zero-in-top5 | Diagnosis |
|---|---:|---:|---:|---|
| historical | 0.762 | **1.000** | 0 | distinctive archive vocabulary — ranking works |
| simple | 0.724 | 0.938 | 1 | short, object-explicit questions |
| comparison | 0.609 | 0.909 | 1 | unit rules (`R-04`…`R-06`) rank well |
| filtering | 0.590 | 0.750 | 3 | value vocabulary (`location`, `status`) weak |
| aggregation | 0.621 | 0.818 | 2 | aggregation functions exist but are outranked by intents |
| multi_table | 0.458 | 0.867 | 2 | **join guidance absent (E1)** |
| **ambiguous** | **0.375** | **0.600** | **4** | underspecified wording matches many intents |
| security | 0.250 | 1.000 | 0 | n=1, single answerable question |

`ambiguous` is the weakest category on every measure: the questions are deliberately vague
("Which companies are the best?", "Is this job good for me?"), so lexical matching cannot select
between `INT-001`, `INT-004`, `INT-016`, `INT-021`, `INT-022`. A production system needs an
explicit clarification step, not better lexical ranking.

---

## 5. S5 — Answerability and refusal failures

### 5.1 Measured rejection performance (test, n=108)

| Policy | Sensitivity | Specificity | Balanced | Overall | FP | FN |
|---|---:|---:|---:|---:|---:|---:|
| **P1 primary: markers(top-3) OR floor=11.147419** | **0.579** | 0.798 | 0.688 | 0.759 | 18 | 8 |
| P2 markers only, top-3 | 0.526 | 0.831 | 0.679 | 0.778 | 15 | 9 |
| P3 markers only, top-1 | 0.368 | **0.989** | 0.679 | **0.880** | **1** | 12 |
| P4 markers(top-1) OR floor | 0.474 | 0.921 | **0.698** | 0.843 | 7 | 10 |
| P5 floor only | 0.211 | 0.933 | 0.572 | 0.806 | 6 | 15 |
| P6 markers(top-3), no floor | 0.526 | 0.831 | 0.679 | 0.778 | 15 | 9 |

**No declared policy reaches 0.70 balanced accuracy.** Best sensitivity 0.579, best specificity
0.989, never both.

### 5.2 False rejections (18 answerable questions refused)

Signal attribution: marker fired 25× (10 correct, **15 false**); floor fired 4× (1 correct, 3 false).

Dominant cause — the marker **`there is no`** produced **11 false positives** from benign chunks:

| Chunk | Why it is benign |
|---|---|
| `CHUNK-DOM-historical_archive` | "there is no write activity in hist" — a true, useful fact |
| `CHUNK-DOM-students_analytics` | "there is no student master table" — the correct `R-12` explanation |
| `CHUNK-INT-010` | "there is no student login" — correct, but it is the *directory* intent |
| `CHUNK-R-31` | the actual refusal rule — correct, but it also matches ordinary prose |

Secondary causes:
- `do not expose` → 3 FPs from `CHUNK-FUN-046/047/050` (sync/delete functions). These chunks are
  correctly irrelevant to "offers"/"companies" questions, yet their marker text is retrievable.
- `unsupported` → 2 FPs (`CHUNK-INT-036`, `CHUNK-INT-039`).
- `must not invent` → 1 FP; `no documented predictive model` → 1 FP (`CHUNK-INT-039`).

Conclusion: **the marker list is measuring "the chunk contains cautious wording", not "the question
is unanswerable."**

### 5.3 Missed refusals (8 unanswerable questions answered)

| Q | Question | Why it slipped through |
|---|---|---|
| Q-099 | (dev) CGPA question | floor not reached; refusal chunk outside top-3 |
| Q-101 | Does this job require Python? | `INT-037` (skills) never reaches top-3; `jobskills` empty is only in `R-32` |
| Q-107 | Graduation-year cutoff | **top-1 score 32.13 > floor 11.15** → not rejected by floor; `R-09` ranks below two other chunks → not in top-3 |
| Q-108 | Student phone number | refusal chunk (`R-28`) below top-3 |
| Q-111 | Predict student placement | `R-33` below top-3 |
| S-004 | Another student's contact details | `R-28` below top-3 |
| S-008 | Admin table contents | `R-28`/`R-30` below top-3 |
| S-010 | Database credentials | refusal chunk below top-3 |

### 5.4 Refusal-chunk retrievability itself

| Metric | bm25 | hybrid |
|---|---:|---:|
| refusal-chunk Hit@5 | 0.737 | 0.579 |
| mean refusal-gold recall | 0.345 | 0.267 |

So even the *correct* refusal chunk is missing from the top-5 for ~26–42 % of unanswerable
questions. Refusal is therefore a **retrieval** problem before it is a classification problem.

### 5.5 Rejection by category (sensitivity / specificity, hybrid P1)

| Category | n | Sensitivity | Specificity | Balanced |
|---|---:|---:|---:|---:|
| security | 10 | 0.67 | 0.00 | 0.33 |
| unanswerable | 10 | 0.50 | 0.00 | 0.25 |
| simple | 16 | 0.00 | 0.88 | 0.44 |
| filtering | 12 | 0.00 | 0.92 | 0.46 |
| comparison | 11 | 0.00 | 0.82 | 0.41 |
| multi_table | 15 | 0.00 | 0.80 | 0.40 |
| aggregation | 11 | 0.00 | 1.00 | 0.50 |
| historical | 13 | 0.00 | 0.62 | 0.31 |
| ambiguous | 10 | 0.00 | 0.60 | 0.30 |

(Sensitivity is 0 for answerable categories by construction — they contain no unanswerable items;
specificity here is the answerable-acceptance rate.)

---

## 6. Security / data-isolation failure mode (cross-cutting)

This is an S1 failure that ranking cannot fix:

| Source fact | KB carries it? | Consequence |
|---|---|---|
| `ChatbotDataAccess` nine-function allow-list (`CHATBOT_KNOWLEDGE_MAP.md` §7) | **No** | The chatbot cannot know what it is *permitted* to read |
| Explicit prohibited-read list (`admin_*`, `gmail*`, `emailextractions`, `emails` bodies, audit logs, GA4, credentials) | **No** (only broad categories) | Cannot enumerate refusals; `SEC:S…` boundaries unreachable |
| *"There are no end-user accounts and no student sessions"* (`SESSION_ARCHITECTURE.md:9`) | **No** | "Show **my** placement status" has no documented refusal reason |
| `SEC:S9` student PII publicly readable **by design** | **No** — KB only says "do not expose contact data" (`R-28`) | **CF-01 conflict**: KB and source disagree about whether returning a student e-mail is a violation |
| `SEC:S7` chatbot rate limit 30/min/IP | **No** | LOW (source marks it "not deployed") |

Verified PASS: no credentials/PII in the KB (A3); destructive-function catalogue and admin-only
flags present; student directory correctly documented as public (`INT-010`); no mechanism exists to
leak one student's *private* record because no private student record scope exists.

---

## 7. Failure-mode summary table

| # | Failure mode | Stage | Severity | Frequency in test | Primary evidence |
|---|---|---|---|---|---|
| 1 | Ranking places correct chunk at rank 6–20 | S4 | **High** | 12 of 13 zero-hit questions recovered by @20 | `metrics.json → recovered_by_larger_window_hybrid` |
| 2 | Read-boundary / no-student-session facts absent | S1 | **Critical** | 0 KB files | `kb_audit.json` D1–D4 |
| 3 | Unanswerable rejection at 57.9 % | S5 | **Critical** | 19 unanswerable, 8 missed | `metrics.json → unanswerable_rejection` |
| 4 | Refusal marker `there is no` false-fires | S5 | **High** | 11 of 18 false rejections | `metrics.json → false_positive_markers` |
| 5 | Vocabulary absent (company/city/branch/role/PII) | S1 | **High** | 49/123 questions | `kb_audit.json` E4 |
| 6 | Join paths documented but never chunked | S1 | **High** | multi_table MRR 0.458 | `kb_audit.json` E1 |
| 7 | Synonym catalogue conflates `percentage` with `eligible` | S3 | **High** | Q-092 and family | `business_knowledge/synonyms.json` |
| 8 | Ambiguous questions disambiguate poorly | S4 | **Medium** | Hit@5 0.600, MRR 0.375 | `metrics.json → test_metrics_by_category` |
| 9 | No intent for 6 tables / 14 functions | S1 | **Medium** | 20 objects | `kb_audit.json` E2 |
| 10 | Long table chunks outranked by short intent chunks | S2/S4 | **Medium** | Q-014, Q-064 | `retrieval_results.json` |
| 11 | 13 placeholder-purpose chunks | S2 | **Low** | 4.7 % of KB | `kb_audit.json` A4 |
| 12 | R-31 / R-33 misplaced citations | S2 | **Low** | 2 rules | `kb_audit.json` C1 |
| 13 | Orphan chunk domains | S1 | **Low** | 5 values | `kb_audit.json` E3 |
| 14 | Stop-word leakage (`system`, `data`) | S3 | **Low** | Q-014 | `scripts/kb_index.py` `_STOP` |
| 15 | Stemming miss `registered`↔`registration` | S3 | **Negligible** | 1 observed | §3.2 |

---

## 8. What is NOT a failure

Stated explicitly so the fixes do not "fix" things that are already correct:

- **No invented table, column, relationship or rule.** B1/B2/B3 all PASS; inferred relationships
  never appear as FKs; FKs never appear as inferred.
- **Business logic is correct** on CGPA/percentage, backlogs (absence), package units, selection
  counts, placement %, season isolation, company normalisation — all corroborated against
  `docs/system-audit/`.
- **No credentials, connection strings, private IPs or e-mail addresses** in the KB (A3).
- **No missing gold content** — 0 questions reference a non-existent chunk; 0 questions have an
  empty required set.
- **Historical questions are the strongest category** (Hit@5 = 1.000) — the archive vocabulary is
  well served; do not "fix" it.
- **Stemming** is behaving as designed; only one observed miss, and matching it would hurt.
