# Coverage Audit

**Audit basis:** `docs/system-audit/` snapshot **2026-11-12**. No live SQL was executed. Percentages below are coverage of the **documented** source set, not a claim that the live database is unchanged.

## 1. Object coverage

| Object class | Documented | Represented | Coverage | Notes |
|---|---:|---:|---:|---|
| Tables (all schemas) | 55 | 55 | 100% | 34 public + 11 hist + 10 app_test |
| Tables individually documented | 45 | 45 | 100% | public+hist |
| Columns individually typed | 497 | 497 | 100% | 398 public + 99 hist |
| app_test mirror columns | 138 | 138 | 100% by parity | types not captured |
| Functions | 72 | 72 | 100% | 71 names + 1 overload |
| Enforced FKs | 18 | 18 | 100% | all public |
| Primary keys | 40 | 40 | 100% | 29 public + 11 hist |
| Unique constraints | 2 | 2 | 100% | both in `public` |
| Non-PK unique indexes | 10 | 10 | 100% | 8 unique secondary + 2 unique constraints |
| CHECK constraints | 3 | 3 | 100% | all public |
| Indexes (reconciled) | 110 | 110 | 100% | 99 public + 11 hist; see §1.1 |
| Inferred relationships | 23 | 23 | 100% of curated set | not a closed-world count |
| Join paths | 12 | 12 | 100% of curated set | canonical paths only |
| Domains | 10 | 10 | 100% | curated |
| Intents | 39 | 39 | 100% | 35 supported + 4 unsupported |
| Rules | 33 | 33 | 100% | source-grounded |
| Glossary terms | 28 | 28 | 100% of curated set | not exhaustive language |
| Query examples | 25 | 25 | 100% | **0 executed** |

### 1.1 Index reconciliation

The source does not publish one flat index list, so the total is derived and cross-checked:

| Component | public | hist | total |
|---|---:|---:|---:|
| Primary-key indexes | 29 | 11 | 40 |
| Unique-constraint indexes | 2 | 0 | 2 |
| Entries under *Additional indexes* | 69 | 0 | 69 |
| less: entries that repeat a primary-key index | −1 | 0 | −1 |
| **Reconciled total** | **99** | **11** | **110** |

This matches `DATABASE_OVERVIEW.md` (99 public + 11 hist = 110). The single duplicate is `alembic_version_pkc`, listed both as the primary key of `public.alembic_version` and again under its *Additional indexes* (conflict **C-21**). `app_test` has no indexes.

## 2. Column semantic coverage

| Semantic status | Columns | Share |
|---|---:|---:|
| DOCUMENTED | 487 | 76.7% |
| INFERRED | 39 | 6.1% |
| UNKNOWN | 109 | 17.2% |
| **Total** | **635** | **100%** |

This is the most important honesty metric: **schema coverage is 100%, but business-semantic coverage is not.** UNKNOWN columns are represented with their technical metadata and an explicit “not described” note; they are not filled with invented meanings.

## 3. Function coverage by group

| Group | Count | Safety mix |
|---|---:|---|
| Live read APIs | 20 | read-only |
| Historical APIs | 12 | read-only |
| Ingestion writes | 13 | write |
| Derivation/sync | 4 | write/destructive |
| Admin/worker/deletes | 15 | write/destructive |
| Pure helpers | 8 | pure |
| **Total** | **72** | — |

All 72 signatures and documented bodies are represented. Exact SQL argument types for elided legacy signatures remain UNKNOWN.

## 4. Intent coverage

- **Supported with documented tables/functions:** 35 / 39.
- **Explicitly unsupported:** 4 / 39 (applications, skills, rejection reasons, predictions). The KB returns a refusal/qualification instead of fabricating an answer.
- **Every supported intent** maps to at least one table/function, a grain, filters, rules, caveats and a SQL example. **No example was executed.**

## 5. Relationship coverage

- 18/18 enforced FKs represented with child/parent/ON DELETE.
- 23 inferred links represented with evidence, confidence and caveats.
- 12 join paths documented, including grain warnings.
- No inferred link is presented as a FK. `hist` is explicitly 0-FK.

## 6. Unresolved issues (must remain visible)

1. app_test column types are not captured.
2. Some legacy function argument lists are elided.
3. Value vocabularies are not exhaustive.
4. `funnel_counts` semantics are INFERRED.
5. Archive normalisation / `matched_job_id` link is LOW-confidence.
6. `admin_worker_logs.run_id` has no documented FK/join.
7. No SQL was executed; execution status is NOT_EXECUTED.
8. Live row counts drift from the 2026-11-12 snapshot.
9. The four largest analytics functions were summarised, not transcribed; exact filters/tie-breakers may differ.
10. The old chatbot docs are historical and were not used as current implementation truth.

## 7. Verdict

- **Schema/function object coverage:** 100% of the documented source set.
- **Business-semantic coverage:** partial; see the DOCUMENTED/INFERRED/UNKNOWN table. Do not claim 100%.
- **Execution validation:** none. Do not claim any SQL is production-verified.
- **Safe to use for:** retrieval, intent routing, query drafting, caveat-aware answers, and human review.
- **Not safe for:** autonomous writes/deletes, PII exposure, unqualified numeric claims, or cross-season unions.
