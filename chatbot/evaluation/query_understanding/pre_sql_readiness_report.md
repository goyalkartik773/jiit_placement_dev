# Pre-SQL Readiness Report — JIIT Placement Chatbot

> Historical record: paths below reflect the pre-refactor layout. Current
> commands live in `chatbot/README.md`; the mapping is in
> `chatbot/docs/development/refactoring.md`.

## Update after refusal-calibration + retrieval-coverage pass

- Answerable false-refusal count: 14 → 1 (only S-011, a security question).
- Combined answerable recall@5: 0.2467 → 0.2940; hit rate: 0.6837 → 0.7978.
- Unanswerable rejection: 0.9000 → 0.9474.
- Intent accuracy (test): 0.7222.
- Retrieval depth: baseline recall@10=0.4489, @15=0.5123, @20=0.5756; QI recall@10=0.4024, @15=0.4780, @20=0.5224.
- All 73 tests pass.

## Verdict: NOT READY for Text-to-SQL integration

Metrics remain below production thresholds. Query understanding improved (intent 65.74% → 75.00% on test), but combined retrieval recall decreased (0.3058 → 0.2467) due to over-refusal from residual intent misclassification. The retrieval engine itself remains NOT READY.

## 1. Root-cause analysis

### Query Understanding
- Intent classification relied on BM25 over short KB intent documents; many test questions used vocabulary absent from intent aliases/questions (e.g. "postings", "roster", "rounds", "visited", "located").
- Unsupported questions were often classified as supported because guards were too narrow (offer-to-job mapping, email-extracted opportunities, import failures, chatbot-data-access questions, CGPA history).
- Retrieval-plan coverage (61.36%) was dragged down by unsupported questions (plan intentionally empty) and by intent misclassification cascading into wrong tables.
- Ambiguity detection and session resolution were comparatively strong (94.44% / 98.04%).

### Retrieval Engine
- Recall@5 ~0.306 is capped by top-5 truncation (mean |required| = 7.28 chunks) and by missing join-path retrieval (4/15).
- No changes were made to the production retriever; its interface and metrics are unchanged to avoid regression.

### Combined pipeline
- QI increases unanswerable rejection accuracy (0.40 → 0.90) but decreases answerable recall (0.3058 → 0.2467) and hit rate (0.8367 → 0.6837) because 14 answerable test questions are now (incorrectly) refused due to residual intent misclassification (e.g. Q-069 "Which jobs accept students from the B.Tech Biotechnology branch?" → INT-037).

## 2. Files changed

- `chatbot/query_understanding/intent_classifier.py` — added `_QUERY_SYNONYMS` expansion and 7 new unsupported-topic guards.
- `chatbot/query_understanding/session_resolver.py` — unresolved sessions now represented as `target_schema="unresolved"`, `requested_sessions=[]`, `is_resolved=False`.
- `chatbot/query_understanding/router.py` — unresolved-session clarification block restored; refusal plans cleared of schema objects.
- `chatbot/query_understanding/decomposer.py` — per-clause session resolution, `intent_id` on sub-queries, dependency logic.
- `chatbot/query_understanding/retrieval_planner.py` — KB-grounded plan with schema routing and self-validation; removed table-wide rule expansion.
- `chatbot/query_understanding/ambiguity_detector.py` — generic ambiguity categories; `session_context` parameter; advisory ranking precedence fix.
- `chatbot/query_understanding/models.py` — `ambiguity_reason`, `unresolved` schema, `RetrievalPlan.expected_columns`/`notes`, `intent_id` on SubQuery, `needs_clarification`, `is_valid`, `to_json`, `validate_structured_output`.
- `chatbot/query_understanding/normalizer.py` — dash normalization; conversational prefix tightening.
- `chatbot/query_understanding/entity_extractor.py` — multi-company extraction; CGPA vs percentage value rule (R-08); documented suffix handling.
- `chatbot/retrieval_engine/entities.py` — personal-scope refusal restricted to possessives/first-person verbs.
- `chatbot/query_understanding/tests/test_query_understanding.py` — 60 tests rewritten.
- `chatbot/query_understanding/evaluation/` — `evaluate_query_understanding.py`, `dev_questions.json` (63 new dev questions), `entity_gold.json`, `decomposition_gold.json`, `combined_evaluation.py`, reports.
- `chatbot/query_understanding/ARCHITECTURE.md` — pipeline, contract, session isolation, security, KB grounding, evaluation, limitations.

## 3. New development dataset

- Original benchmark dev: 15 questions (unchanged).
- New `dev_questions.json`: 63 hand-labelled questions covering simple, aggregation, filtering, company info, eligibility, CGPA/percentage, package/CTC, branch, multi-table, historical, cross-session, deadlines, ambiguous, multi-part, unsupported, security, company variations.
- Total dev: 78 questions.
- Gold labels include primary intent, expected tables/domains, ambiguity status, (entities for the original 15).

## 4. Before / after

### Query Understanding (test split, 108)

| Metric | Before | After |
|---|---:|---:|
| Intent accuracy | 65.74% | 75.00% |
| Session accuracy | 98.04% | 98.04% |
| Ambiguity accuracy | 94.44% | 94.44% |
| Retrieval-plan coverage | 61.36% | 61.60% |
| Invalid output rate | 0% | 0% |

### Retrieval Engine (unchanged)

| Metric | Value |
|---|---:|
| Recall@5 | 0.3067 |
| Normalized Recall@5 | 0.3667 |
| Precision@5 | 0.4090 |
| MRR@5 | 0.6399 |
| Hit Rate@5 | 0.8427 |
| Unanswerable rejection | 0.8421 |

### Combined pipeline (test split)

| Metric | Baseline (no QI) | With QI |
|---|---:|---:|
| Answerable recall@5 | 0.3058 | 0.2467 |
| Hit rate@5 | 0.8367 | 0.6837 |
| Unanswerable rejection | 0.4000 | 0.9000 |

## 5. Regression tests

`python -m pytest chatbot/query_understanding/tests chatbot/retrieval_engine/tests -q` → **73 passed**.

All existing evaluation commands re-run and documented in `evaluation/eval_report_*.json`.

## 6. Remaining limitations

- Intent accuracy (75%) still below production grade; residual confusion among similar intents (INT-001/INT-009, INT-007/INT-021/INT-022, INT-003/INT-013).
- Combined retrieval recall regressed because QI over-refuses 14 answerable questions.
- Entity F1 (1.0) is only measured on 15 dev gold questions, not the test set.
- Retrieval engine NOT READY (recall@5 0.3067, join-path 4/15).
- No cross-encoder or new dependency added.

## Conclusion

The system is **NOT READY** for Text-to-SQL integration. Query understanding improved intent accuracy but introduced over-refusal that hurts combined retrieval. The retrieval engine remains NOT READY. Further work is required on intent disambiguation, refusal calibration, and retrieval ranking before integration.