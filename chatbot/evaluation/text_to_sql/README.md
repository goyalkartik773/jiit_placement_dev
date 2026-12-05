# Text-to-SQL evaluation framework

This directory contains the reproducible evaluation for the Text-to-SQL
prototype. **No SQL is ever executed**: the runner only drives the existing
production pipeline (`QueryRouter` -> schema grounding -> generation ->
validation) and records the validated preview. Nothing here opens a database
connection.

## Files

| File | Purpose |
|---|---|
| `benchmark_sql_questions.json` | Manually reviewable benchmark (~92 questions). |
| `build_benchmark.py` | Builds the benchmark from KB documentation; `--check` validates only. |
| `provider.py` | Evaluation LLM provider: caching, key rotation, retry, failure attribution. |
| `sql_analysis.py` | Read-only SQL structure extraction (sqlglot parse only). |
| `instrumentation.py` | Runtime capture of production pipeline intermediates. |
| `run_evaluation.py` | Per-question runner -> `<tag>_results.jsonl` + `<tag>_run_meta.json`. |
| `compute_metrics.py` | Metrics + failure categories -> `<tag>_metrics.{json,md}` + `<tag>_failures.md`. |
| `llm_cache_<model>.json` | On-disk response cache (reproducibility; no secrets). |
| `results/` | Run outputs (baseline / improved). |

## Benchmark design

- ~92 questions across 9 categories: `basic_count`, `aggregation`, `filter_sort`,
  `join`, `eligibility_rules`, `current_session`, `historical_session`,
  `ambiguous`, `unsupported`.
- Behaviors: `answerable` (70), `clarification_required` (8), `unsupported` (14).
- Each record carries: stable id, question, academic session, expected intent,
  expected schema/tables/columns, expected relationships/join paths, expected
  rules, reference SQL (KB-documented, execution `NOT_EXECUTED`), expected
  result contract, expected behavior, expected aggregate/filter hints, manual
  verification status, provenance.
- Reference SQL is taken verbatim from `business_knowledge/intent_catalog.json`
  (status `DOCUMENTED`, execution `NOT_EXECUTED`) and never hand-written. Where
  a question cannot be verified against the KB docs, `manual_verification_status`
  is `pending_manual_verification` rather than a fabricated answer.

## Provenance

Every expectation is resolved against `chatbot/database-knowledge-base/`:
intent -> `business_knowledge/intent_catalog.json` + `query_knowledge/intent_to_tables.json`;
tables/columns -> `columns/column_dictionary.json`; relationships/joins ->
`relationships/relationship_catalog.json`; rules -> `business_knowledge/business_rules.md`.
`build_benchmark.py --check` fails (non-zero) if any expectation is not
documented or authorised by the read boundary.

## Running

```bash
cd chatbot/evaluation/text_to_sql

# 1. Validate / regenerate the benchmark
python build_benchmark.py --check
python build_benchmark.py

# 2. Baseline run (real provider, ~30-60 minutes; cached on re-run)
python run_evaluation.py --tag baseline --model gemini-3.1-flash-lite

# 3. Metrics + failure analysis
python compute_metrics.py --results results/baseline_results.jsonl --tag baseline

# 4. After a narrowly scoped, evidence-supported fix, re-run as "improved"
python run_evaluation.py --tag improved --model gemini-3.1-flash-lite
python compute_metrics.py --results results/improved_results.jsonl --tag improved
```

Useful flags: `--limit N`, `--ids SQL-001,SQL-002`, `--split dev|test`,
`--category join`, `--no-retrieval`, `--no-cache`.

## Metrics reported

Generation success rate, validation pass rate, correct table rate (exact +
recall/precision), correct column rate (exact + recall/precision), join-path
correctness, session resolution accuracy, cross-session rejection accuracy,
clarification accuracy, unsupported-question rejection accuracy, business-rule
grounding coverage, avg/P50/P95 latency. No execution-accuracy claim is made.

## Failure categories

wrong_intent, wrong_session, missing_tables, missing_columns,
incorrect_relationships, incorrect_join_predicates, incorrect_aggregation,
incorrect_filters, missing_business_rules, validator_false_rejection,
llm_provider_failure, ambiguous_mishandled, plus diagnostic extras
(false_clarification, false_refusal, unexpected_tables, unexpected_columns,
join_grounding_gap, refusal_mishandled).

## Exclusions honoured

No SQL execution, no DB connections, no execution enabling, no permission
changes, no new LLM providers, no placement-calculation or session-mapping
changes, no retrieval gold-label changes, no benchmark-specific hardcoding in
production, no weakening of SQL validation. The retrieval benchmark
`chatbot/evaluation/retrieval/benchmark_questions.json` is never modified.
Controlled read-only execution remains a separate phase.
