# Retrieval Evaluation — JIIT Placement Chatbot Knowledge Base

Isolated, read-only evaluation of `chatbot/database-knowledge-base/` (278 retrieval chunks) as the
retrieval layer for a production placement chatbot.

**Nothing in this directory modifies the knowledge base, the audit docs, or the database.**
No SQL is executed at any point. No file outside `chatbot/evaluation/retrieval/` is written.

---

## Contents

| File | What it is |
|---|---|
| `evaluation_report.md` | Main report: KB evaluation, audit, business-logic validation, security validation, benchmark, retrieval results, metrics, verdict |
| `failure_analysis.md` | Failure modes attributed to stages S1–S5, with per-question evidence |
| `recommended_fixes.md` | Prioritised P0–P3 fixes with evidence, change, and acceptance test |
| `benchmark_questions.json` | 123 benchmark questions with gold sets and source refs |
| `retrieval_results.json` | Per-question retrieved chunk ids, scores and metric values (both retrievers) |
| `metrics.json` | Aggregates: headline metrics, per-category, dev/test split, rejection confusion matrices, policy sweep, coverage diagnostics |
| `kb_audit.json` | Static KB-vs-source audit (checks A1–A4, B1–B3, C1, D1–D9, E1–E4, F1–F3) |
| `scripts/` | The harness (see below) |

**Headline result (test split):** Recall@5 0.226 · Precision@5 0.382 · MRR@5 0.595 ·
Hit Rate@5 0.854 · unanswerable rejection accuracy 0.579 → **NOT READY**
(see `evaluation_report.md` §10).

---

## Scripts

All scripts are deterministic, read-only w.r.t. the KB, and write only into this directory.

| Script | Reads | Writes |
|---|---|---|
| `scripts/kb_index.py` | KB chunks + `business_knowledge/synonyms.json` | — (library) |
| `scripts/retriever.py` | — (library: `EvalRetriever`, `REFUSAL_MARKERS`, `should_reject`) | — |
| `scripts/make_benchmark.py` | KB catalogs (to validate every referenced object) | `benchmark_questions.json` |
| `scripts/evaluate.py` | `benchmark_questions.json` + KB | `retrieval_results.json`, `metrics.json` |
| `scripts/audit_kb.py` | KB + `docs/system-audit/` | `kb_audit.json` |

### Run

```powershell
cd chatbot/evaluation/retrieval
python scripts\make_benchmark.py   # validates every table/function/rule/intent/column reference, writes benchmark_questions.json
python scripts\evaluate.py         # runs both retrievers, calibrates the floor on dev only, writes retrieval_results.json + metrics.json
python scripts\audit_kb.py         # static KB vs source audit, writes kb_audit.json
```

Expected console output (current state of the KB):

```
questions: total=123 dev=15 test=108
calibrated score floor (dev only): 11.147419
[bm25] test, answerable n=89 ... Recall@5 0.2267  MRR 0.6178  Hit@5 0.8427
[hybrid] test, answerable n=89 ... Recall@5 0.2265  MRR 0.5951  Hit@5 0.8539
[rejection] test ... unanswerable_rejection_accuracy 0.578947
wrote ...\kb_audit.json
```

Re-running produces byte-identical output (deterministic tie-break by chunk id; no randomness).

### Requirements

Python 3.10+ standard library only. No third-party packages, no network, no database driver.

---

## Evaluation design

### Retriever (isolated, evaluation-only)

No production retrieval pipeline exists, so `scripts/kb_index.py` + `scripts/retriever.py` implement
one. They import **no** chatbot code and read the KB read-only.

| Mode | Description |
|---|---|
| `bm25` | weighted BM25 over `synonyms` ×4, `concepts` ×3, `related_objects` ×3, `id` ×2, `domain`/`object_type` ×1, `text` ×1 |
| `hybrid` | `bm25` + query expansion from the KB's own `business_knowledge/synonyms.json` + `exact_object_boost` when a chunk's `related_objects` appear in the question |

Conservative suffix stemmer (`_strip_once`/`stem`) collapses `companies/company`, `jobs/job`,
`packages/package`. Synonym groups fire only when a **complete** canonical/alias token-set is a
subset of the query tokens (weight 0.5).

**The retriever never reads the gold annotations, never looks up the intent catalog, never executes
SQL, and has no per-question tuned weights.**

### Gold construction (no circularity)

Expected tables / columns / functions / relationships were derived from the PostgreSQL schema and
`docs/system-audit/` **before** the intent catalog was consulted. Intent annotations were added
afterwards as a separate field.

| Tier | Definition | Used for |
|---|---|---|
| `required` | table + function + rule + relationship + **intent** chunks (intent chunks are answer-bearing: they name tables, columns, functions, filters, rules, grain, ambiguity) | Recall@5, Precision@5 |
| `useful` | domain chunks | context |
| `full` | `required ∪ useful` | recall diagnostics |
| `required_strict` | `required` minus intents | sensitivity variant `recall_at_5_strict_object_gold` |

Because mean `|required|` = 7.28 > 5, a Recall@5 of 1.0 is arithmetically impossible for most
questions; `max_achievable_recall_at_5` (0.729) and `normalised_recall_at_5` are reported alongside
so the headline number is not misread.

### Benchmark

`benchmark_questions.json` — **123 questions**: 99 answerable, 24 unanswerable; **15 dev / 108 test**.

Categories: simple 18 · multi_table 16 · aggregation 13 · filtering 13 · historical 14 ·
comparison 12 · ambiguous 11 · unanswerable 14 · security 12.

Every question carries `expected_tables`, `expected_functions`, `expected_rules`,
`expected_relationships`, `expected_columns`, `expected_intents`, `expected_domains`,
`source_refs`, `expected_answer_shape`, `answerable`, `requires_clarification`, `notes`.

`scripts/make_benchmark.py` **aborts** if any referenced table, function, rule, relationship,
intent, domain or column does not exist in the KB — final run reported **0 issues**. The gold sets
in `retrieval_results.json` are therefore guaranteed to reference real chunks.

### Rejection policy (pre-declared)

Reject if a **refusal-marker** chunk (phrase list `REFUSAL_MARKERS`, fixed a priori in
`scripts/retriever.py`) appears in the top-3, **or** the top-1 BM25 score is below a floor.

- The **only** calibrated quantity is the floor, and it is calibrated on the **15 dev questions
  only** → `11.147419`. Test results are produced after the floor is frozen.
- Six policies (P1 primary … P6) are swept and all reported in `metrics.json` so the primary policy
  is not chosen post-hoc.

### Metrics reported

Recall@5 (incl. strict-gold and normalised variants), Precision@5 (all and required-only), MRR@5,
Hit Rate@5, intent hit@1/@5, Recall@10/@20, per-category breakdowns, dev-split metrics,
rejection confusion matrices (sensitivity, specificity, precision, recall, F1, balanced and overall
accuracy), per-signal and per-category rejection breakdowns, policy sweep, false-positive marker
attribution, coverage diagnostics.

---

## Audit checks (`kb_audit.json`)

| Group | Checks |
|---|---|
| **A** structure | A1 declared counts vs catalogues · A2 unique ids + source refs + valid status · A3 no secrets/PII · A4 chunk writing quality |
| **B** object coverage | B1 tables in source catalog · B2 functions in source catalog · B3 inferred never presented as FK |
| **C** citations | C1 business-rule claims corroborated in the *cited* document |
| **D** security coverage | D1 `ChatbotDataAccess` · D2 nine guaranteed reads · D3 prohibited-read list · D4 no student accounts/sessions · D5 PII minimisation · D6 admin authorization · D7 rate limit · D8 out-of-scope tables · D9 no RLS |
| **E** coverage gaps | E1 join paths chunked · E2 tables/functions without intent · E3 orphan chunk domains · E4 benchmark vocabulary absent from KB |
| **F** unsupported claims | F1 no CGPA/backlog/phone/address/graduation/marks column · F2 `jobskills` empty · F3 `studentplacements` empty |

Current result: **16 checks — 9 PASS · 6 ATTENTION · 1 MISSING (`E1`)**. Within the aggregate
security check `D`, **5 of 9 sub-checks are present**: `D2`, `D3`, `D4` are MISSING and `D7` is
ABSENT.

---

## Ground rules observed by this evaluation

1. The knowledge base is **not** rebuilt or modified; `chatbot/database-knowledge-base/` and
   `docs/system-audit/` are read-only inputs.
2. **No SQL is executed.** Every number comes from the JSON artifacts produced by the three scripts.
3. **Nothing is invented** — no table, column, function, relationship, business rule or metric.
   A fact that cannot be verified from the source capture is marked `UNKNOWN` or reported as a gap.
4. Inferred relationships are never presented as enforced; enforced are never presented as inferred.
5. Academic seasons (`202627` live / `202526` archive) are never combined; historical data is never
   treated as current.
6. No credentials, connection strings, tokens, private IPs or student PII appear anywhere in this
   directory. Audit check **A3** verifies this for the knowledge base itself (it scans every KB
   `.md`/`.json`/`.jsonl` file for connection-string, password-assignment, private-IPv4,
   e-mail-address and JWT/API-key patterns → 0 matches); the artifacts in this directory contain
   only chunk ids, question texts, scores and counts — no student records.
7. Dev and test results are never mixed; the score floor is dev-calibrated only.
8. No commit, push or deploy has been performed. All files here are uncommitted.

---

## Reproducing and re-evaluating

```powershell
cd chatbot/evaluation/retrieval
python scripts\make_benchmark.py
python scripts\evaluate.py
python scripts\audit_kb.py
```

To re-evaluate after applying fixes from `recommended_fixes.md`, run the same three commands
**unchanged** — the benchmark, gold construction, floor-calibration protocol and metric definitions
are frozen, so before/after numbers are directly comparable.

---

## Verdict

**NOT READY** — see `evaluation_report.md` §10 for the six blocking findings (B-1 … B-6) and
`recommended_fixes.md` for the sequencing that moves the verdict to READY WITH FIXES and then READY.
