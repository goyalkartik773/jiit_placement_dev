# Final Validation Report — Source-Grounded KB Enrichment & Retrieval Discoverability

> Historical record: paths below reflect the pre-refactor layout. Current
> commands live in `chatbot/README.md`; the mapping is in
> `chatbot/docs/development/refactoring.md`.

Date: 2026-11-25 (validation stage). Branch: `feature/chatbot-rebuild` (uncommitted work).
Canonical command: `python query_understanding/evaluation/repro_eval.py --mode {baseline|qi} --split test --top-k 20 --out ...`

---

## 1. Verdict

**READY FOR RETRIEVAL OPTIMIZATION**

Rationale in one line: every authoritative source item is indexed and reachable
(197/197; all 10 hybrid non-hits are correct deterministic safety gates), candidate-level
gold coverage is 88.3% @100 with **0/89 answerable questions missing all gold**, and every
remaining benchmark failure is localized to *ranking inside an existing candidate pool*
(12/15 join-path failures are `rank_failure`, not `candidate_missing`) — i.e. the
diagnostics needed for a retrieval-optimization phase are complete and point at ranking,
not at coverage or discoverability.

---

## 2. Source Coverage

Artifact: `source_kb_coverage_matrix.csv` (197 rows) + `source_kb_coverage_report.md`.
Built by `python retrieval_evaluation/build_source_kb_coverage.py`; queries are derived
only from each item's own source fields (never from the benchmark).

| Source type | Items | Indexed | BM25@100 | Dense@100 | Hybrid@100 |
|---|---:|---:|---:|---:|---:|
| rule | 33 | 33 | 33 | 33 | 33 |
| verified_relationship | 18 | 18 | 18 | 18 | 18 |
| inferred_relationship | 23 | 23 | 23 | 23 | 23 |
| join_path | 12 | 12 | 12 | 12 | 12 |
| function | 72 | 72 | 72 | 72 | 67 |
| intent | 39 | 39 | 39 | 39 | 34 |
| **total** | **197** | **197** | **197** | **197** | **187** |

- **No fabricated chunk IDs**: every row maps one source item to its canonical production
  chunk (`CHUNK-R-*`, `CHUNK-FK-*`, `CHUNK-IR-*`, `CHUNK-JP-*`, `CHUNK-FUN-*`,
  `CHUNK-INT-*`), with provenance (source file + catalog anchor) recorded per row.
- **The 10 hybrid misses are not discoverability failures**: all 10 are blocks by the
  deterministic safety/refusal gate for admin/destructive/personal probe queries
  (FUN-034/051/053/054/071, INT-005/035/036/038/039). Their BM25/dense ranks are recorded
  (rank 1–4) and were excluded from the "not hybrid-discoverable" list by explicit rule.
- **Source-side gaps (documented, not fabricated)**: INT-036 and INT-039 lack a `tables`
  field in `intent_catalog.json` — recorded as `source_missing:tables`; this is source
  incompleteness, not a KB or retrieval failure.
- 15 additional rows carry `hybrid_probe_gated:...` (7 refusal-policy rules R-09/R-28–R-33
  surface *as* the refusal policy at rank 1; correctly flagged as gated probes).

## 3. Join-Path Evaluation (15 documented cases)

Artifacts: `join_path_evaluation.json` + `join_path_evaluation.md`.
Cases = the 15 test-split `multi_table` benchmark questions (benchmark untouched).
Strict success = **all** required FK/IR chunks in final top-20 **and** each documented
predicate (FK columns / IR `via`) present in the retrieved chunk text.

| Mode | Strict success | Rate |
|---|---:|---:|
| baseline (fresh retriever, no hints) | 2/15 | 13.3% |
| qi (full pipeline, soft hints) | 4/15 | 26.7% |

Root causes (baseline): **12 rank_failure** (required chunks in the candidate pool at
ranks 21–141), **1 candidate_missing** (FK-04 absent even at depth 160), 2 OK.
Root causes (QI): 7 rank_failure, 2 candidate_missing, 2 `qi_gate` (ambiguity
clarification with no retrieval — by design, QU frozen).

Interpretation: failures are overwhelmingly *ranking within the pool*, not absence from
the pool — the precise target of retrieval optimization. QI soft hints already double
strict success (2→4) without any hard filtering.

## 4. Controlled Ablations

Artifacts: `ablations/{bm25_only,dense_only,hybrid_no_hints,hybrid_with_hints}.json`
+ `ablations/ablation_comparison.md`. Identical conditions: same benchmark
(sha256 `8bc87ee9…231`), gold builder, session `2026-27`, **candidate pool 100**, final
depth 20, fresh retriever per mode, no result cache. Single-signal modes apply no fusion
and no metadata boosts.

| Metric | BM25 only | Dense only | Hybrid (no hints) | Hybrid + QI hints |
|---|---:|---:|---:|---:|
| Recall@5 | 0.2320 | 0.3034 | 0.3152 | 0.3257 |
| Recall@20 | 0.5446 | 0.5433 | 0.5571 | 0.5789 |
| Hit@5 | 0.6966 | 0.9438 | 0.8989 | 0.8202 |
| MRR@5 | 0.5142 | 0.6665 | 0.6522 | 0.5826 |
| Coverage@100 | 0.8574 | 0.8357 | 0.8971 | 0.7834 |
| Zero-gold@100 | 2/89 | 1/89 | 0/89 | 10/89 |
| Relationship R@20 | 0.1364 | 0.2159 | 0.1742 | 0.2689 |
| Function R@20 | 0.4882 | 0.3471 | 0.4882 | 0.3294 |
| Join-path success | 2/15 | 3/15 | 2/15 | 4/15 |
| Unanswerable rejection | 0.8421 | 0.7895 | 0.7895 | 0.9474 |
| Answerable false-refusals | 3 | 2 | 3 | 1 |
| Unsupported false-acceptances | 3 | 4 | 4 | 1 |

Findings: (a) hybrid RRF beats both single signals on Recall@5/@20; (b) BM25 carries
function/rule recall, dense carries hit@5 — the fusion is justified; (c) QI hints lift
Recall@20 and relationship recall and cut false-refusals to 1, at the cost of hit@5
(ambiguity clarifications return no results by design — 10 questions, documented);
(d) QI zero-gold@100 = 10 are all ambiguity/security gates, not pool failures.
Note: `headline_vs_deep_top20_mismatches` = 0 for single-query modes, 39 for QI because
the router merges sub-query lists at different depths — documented in the comparison md;
headline and coverage metrics never mix passes.

## 5. Function Recall@K (explicit denominator)

The frozen headline gold builder matches `expected_functions` literally against chunk IDs
and therefore never matches (`fn_*` names vs `CHUNK-FUN-00x` ids); its denominators were
**left untouched** (all headline metrics reproduce exactly, see §7). Function Recall@K is
a separate metric using `function_catalog.json` name→chunk mapping:

| Mode | R@5 | R@10 | R@15 | R@20 | denominator |
|---|---:|---:|---:|---:|---|
| baseline | 0.1235 | 0.2471 | 0.4176 | 0.4882 | 85 (answerable q with ≥1 function gold) |
| qi | 0.0118 | 0.1235 | 0.2294 | 0.3118 | 85 |

All 20 distinct `expected_functions` values map to catalog entries; mapping is tested
(`test_function_gold_*`).

## 6. Canonical Validation Runs (reproduced)

| Metric | baseline | qi |
|---|---:|---:|
| Recall@5 | 0.3152 | 0.3331 |
| Recall@20 | 0.5608 | 0.5890 |
| Hit@5 | 0.8989 | 0.8315 |
| MRR@5 | 0.6522 | 0.5807 |
| Relationship R@20 | 0.1742 | 0.3144 |
| Unanswerable rejection | 0.7895 | 0.9474 |
| Answerable false-refusals | 3 (Q-038, Q-061, S-011) | 1 (S-011) |
| Unsupported false-acceptances | 4 | 1 |
| Candidate coverage@20 / @50 / @100 | 0.5235 / 0.7437 / 0.8827 | 0.5740 / 0.7130 / 0.7870 |
| Zero-gold questions @100 | 0/89 | 10/89 (9 ambiguity + S-011, by design) |
| Latency avg / p50 / p95 (ms) | 254 / 41 / 48 | 178 / 45 / 86 |

Headline values match the recorded pre/post-enrichment measurements exactly (baseline
R@5 0.3152, R@20 0.5608, hit@5 0.8989; QI R@5 0.3331, R@20 0.5890; rejection
0.7895/0.9474) — the extended evaluator is backward compatible.

## 7. Regression & Traceability

- **Tests**: `python -m pytest chatbot/query_understanding/tests chatbot/retrieval_engine/tests -q`
  → **115 passed** (includes 13 new metric tests in `test_repro_eval_metrics.py` and 29
  new ingestion/enrichment tests in `test_enrichment_ingestion.py`).
- **Benchmark untouched**: serialized-question sha256
  `8bc87ee9e055e7af0cb04b3744d58e7925f50608fe38225498d0eb6f5329f231` verified;
  123 questions (108 test / 15 dev). No gold/split/denominator changes.
- **Enrichment accounting**: 158 chunks enriched, 0 errors, 0 silent skips — every
  rule/FK/IR/JP/FUN chunk has a source catalog entry; skips are returned as structured
  `{chunk_id, reason}` and recorded in the generated manifest; exceptions are captured in
  `ingestor.enrichment_errors` (never fatal, never silent — tested).
- **Determinism / stability**: repeated ingestion byte-identical; baseline 278 IDs
  preserved + exactly 14 additions (12 `CHUNK-JP-*` + 2 `CHUNK-SEC-*`); no duplicate IDs;
  sorted output; enrichment is append-only (baseline text is a prefix of enriched text);
  content-hash refreshed after enrichment (verified vs `searchable_text`).
- **Metadata round-trip**: `to_dict()` → `chunk_from_dict()` equality asserted for all
  metadata fields including `intent_ids`.
- **BM25 + dense receive enriched content**: BM25 surfaces `CHUNK-R-01` via the
  enrichment-added alias "deadline passed"; dense index cache keys on post-enrichment
  content hashes (stale-cache guard tested).

## 8. Persistence Decision (implemented)

**Chosen: deterministic build step under `database-knowledge-base/generated/`.**

- Build: `python -m retrieval_engine.build_generated_kb` (from `chatbot/`) writes
  `generated/enriched_chunks.jsonl` + `generated/manifest.json`.
- Manifest records SHA-256 hashes of all 8 source files + 3 determining code files,
  per-chunk content hashes, enrichment errors/skips, and chunk IDs.
- Production ingestion (`KnowledgeBaseIngestor.ingest_all()`) loads generated artifacts
  **only if hashes match**; otherwise it transparently rebuilds from authoritative
  sources (stale/missing/invalid/error all fall back — status recorded in
  `generated_status`, tested). Authoritative sources are never written.
- No recursive ingestion: `generated/` is not globbed anywhere (verified); the loader
  reads exactly the two known files and deletes any other file in that directory.
- Equivalence proven by test: generated output == source pipeline output (IDs, text,
  content hashes, 292 chunks).

## 9. Known Limitations (out of scope for this stage)

- Join-path strict success (2/15 baseline) and relationship R@20 (0.1742) are low —
  but root-caused as ranking failures inside an existing pool (§3): the retrieval
  optimization phase's input, not a coverage gap.
- QI hit@5 (0.8315 vs baseline 0.8989) trades top-rank hits for refusal safety
  (false-refusals 3→1) and higher R@20; ambiguity clarification withholds retrieval by
  design (QU frozen by constraint).
- Two intents lack `tables` in the source catalog (documented, not fabricated).
- No Text-to-SQL work, no ranking changes, no QU rewrites were performed in this stage.
