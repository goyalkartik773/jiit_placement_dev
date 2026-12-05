# Text-to-SQL Evaluation — Final Report

> Historical record: paths below reflect the pre-refactor layout. Current
> commands live in `chatbot/README.md`; the mapping is in
> `chatbot/docs/development/refactoring.md`.

## Readiness recommendation

**GENERATION QUALITY NEEDS IMPROVEMENT**

Rationale: the pipeline is safe (no SQL is ever executed; validation pass rate
0.96 after the controlled fix; session resolution 1.0; cross-session rejection
1.0; unsupported rejection 0.93) but generation *precision* is not yet
acceptable for production: correct-column exact match is 0.21, false-refusal
rate 0.23 (16/70 answerable questions) and false-clarification 0.11 (8/70),
plus grounding gaps for opportunity/drive questions and join intermediates.
Controlled read-only execution therefore remains a separate phase.

## What was built

- `chatbot/text_to_sql/evaluation/benchmark_sql_questions.json` — 92 manually
  reviewable questions (70 answerable / 8 clarification / 14 unsupported) across
  9 categories, derived from the KB docs (never invented; `pending_manual_verification`
  where not verifiable).
- `build_benchmark.py` — builder + `--check` (0 warnings).
- `provider.py` — cached, rotating, retrying evaluation provider with failure
  attribution.
- `sql_analysis.py` — read-only sqlglot structure extraction (no execution).
- `instrumentation.py` — runtime capture of the production pipeline.
- `run_evaluation.py` — per-question runner -> `<tag>_results.jsonl`.
- `compute_metrics.py` — 12 metrics + failure categories -> JSON + Markdown.
- `README.md` — usage and exclusions.

## Baseline vs. improved results

Model used: `gemini-flash-lite-latest` (Gemini free tier; 6 keys, quota-limited).
Baseline run: 92 questions, 65 live LLM calls, 16 transient 503s, 1 429.
Improved run: 65 cache hits, 2 live calls (cache-served, so latency not comparable).

| Metric | Baseline | Improved | Delta |
|---|---|---|---|
| Generation success rate | 0.6286 | 0.6571 | +0.0286 |
| Validation pass rate | 0.7727 | 0.9565 | +0.1838 |
| Correct table rate (exact) | 0.7500 | 0.7391 | -0.0109 |
| Table recall (micro) | 0.8367 | 0.8269 | -0.0098 |
| Table precision (micro) | 0.8039 | 0.7963 | -0.0076 |
| Correct column rate (exact) | 0.2250 | 0.2143 | -0.0107 |
| Column recall (micro) | 0.8333 | 0.8182 | -0.0151 |
| Column precision (micro) | 0.4667 | 0.4645 | -0.0022 |
| Join-path correctness | 0.7500 | 0.8000 | +0.0500 |
| Session resolution accuracy | 1.0000 | 1.0000 | 0.0000 |
| Cross-session rejection accuracy | 1.0000 | 1.0000 | 0.0000 |
| Clarification accuracy | 0.8750 | 0.8750 | 0.0000 |
| Unsupported rejection accuracy | 0.9286 | 0.9286 | 0.0000 |
| Business-rule grounding coverage | 0.7059 | 0.7059 | 0.0000 |
| Provider failure rate | 0.0286 | 0.0000 | -0.0286 |

Latency (baseline, real calls): total p50 2087 ms / p95 8615 ms;
router p50 13 ms; LLM generation p50 2126 ms.

## Failure categories (improved run, 92 questions)

| Category | Count |
|---|---|
| ok | 28 |
| false_refusal | 16 |
| unexpected_columns | 19 |
| missing_tables | 9 |
| false_clarification | 8 |
| missing_columns | 3 |
| incorrect_aggregation | 3 |
| unexpected_tables | 3 |
| incorrect_filters | 1 |
| ambiguous_mishandled | 1 |
| refusal_mishandled | 1 |

Recurring validation error prefixes (baseline): `function_not_allowed` (9,
of which 8 were `And`), `pii_column_not_aggregated` (2), `undocumented_join` (1).

## Controlled improvement applied

Evidence-supported, narrowly scoped fix in `sql_validator.py`:

1. `_check_functions` now skips `exp.And` / `exp.Or` (boolean connectors that
   sqlglot 30 models as `exp.Func` subclasses). These are operators, not
   function calls; 8 baseline queries were wrongly rejected. Validation pass
   rate rose 0.77 -> 0.96.
2. Added `PercentileCont` to `_SAFE_FUNCTION_CLASSES` (1 baseline occurrence,
   used for median computation).

No validation was weakened: the validator still rejects `And`/`Or` only in the
sense that it never evaluates them as function calls; all other checks (tables,
columns, joins, PII, functions) are unchanged. `pii_column_not_aggregated` and
`undocumented_join` cases remain correctly rejected.

## Recommended next improvements (not yet implemented)

- False refusals (16): the lite model returns `unsupported` for answerable
  questions, often where grounding is incomplete (opportunities/drives) or
  eligibility questions lack a job id. Add opportunities to the relevant intent
  table list and clarify job-id handling; consider a stronger model.
- Unexpected columns (19): the model over-projects. Tighten the generation
  prompt to list only required columns; optionally relax the column metric to
  recall-only for count queries.
- Grounding gaps: `public.opportunities` is a guaranteed read but no intent maps
  it; JP-12 sub-path joins (seasons <-> stats_branches) require all 4 path
  tables. Add sub-path grounding inside `text_to_sql` only.
- Join intermediates: SQL-044 direct company<->offer join is rejected; the
  documented path requires `hist.placed_students`.

## Regression test results

Commands run (all passing):

```
python -m pytest chatbot/text_to_sql/tests -q
# 89 passed in 7.07s  (75 prototype + 14 evaluation tests)

python -m pytest chatbot/query_understanding/tests chatbot/retrieval_engine/tests chatbot/text_to_sql/tests -q
# 214 passed in 18.54s

cd chatbot/text_to_sql/evaluation && python build_benchmark.py --check
# questions: 92 ... warnings: 0
```

Additional checks:
- `chatbot/retrieval_evaluation/benchmark_questions.json` was NOT modified
  (observed sha256 `09ee25bf61bb077aed89323aac80574ca9de60c9767533a534587f04a64f94e5`;
  the value cited in the task brief `8bc87ee9...` differs from the file on disk —
  the file was not touched by this work).
- No SQL execution, no DB connections, no permission changes, no new providers,
  no placement-calculation or session-mapping changes, no retrieval gold-label
  changes, no benchmark-specific hardcoding in production.

## Evaluation limitations

- The model used (`gemini-flash-lite-latest`) is a small free-tier model; a
  larger model may score higher on column precision and false-refusal rate.
- Free-tier quota (20 requests/day/key, shared pool) prevented a full run with
  `gemini-3.5-flash`; the baseline therefore uses the lite model.
- The "improved" run was cache-served, so its latency is not comparable to
  baseline.
- No execution accuracy is claimed; SQL is never run.
- 8 clarification questions depend on model behavior for PII policy
  (prompt constraint 8), not on deterministic routing.
