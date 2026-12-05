# Conflicting or Ambiguous Information

| ID | Conflict / ambiguity | Resolution used in this KB | Impact |
|---|---|---|---|
| C-01 | `admin_workers` schema column is `heartbeat_at`, but `SESSION_ARCHITECTURE.md` prose says `last_heartbeat_at`. | Use **`heartbeat_at`** (live schema); note the prose alias. | SQL using `last_heartbeat_at` fails. |
| C-02 | `fn_api_worker_heartbeat_v1` logic says it writes `last_heartbeat_at`; schema says `heartbeat_at`. | Treat the function body description as a naming slip; schema wins. | Verify body before relying on the write. |
| C-03 | `jobs.package` is documented as LPA; `offers.ctc_total` is rupees; archive uses both `package_lpa` and `package_rupees`. | State the unit and never compare directly. | Wrong 100x answers if mixed. |
| C-04 | `jobs.status='Active'` has no CHECK; “open” also needs a future deadline. | Apply both conditions; NULL deadline is not classifiable without a decision. | Status-only filters overcount. |
| C-05 | `companies.name` has a UNIQUE index, but `fn_norm_company_v1(name)` is not unique. | Treat raw name and canonical key as different identities; disclose merges. | Company totals can differ by method. |
| C-06 | `emails.is_canonical` is a flag, not a unique constraint; one cluster could have zero/multiple canonicals. | Filter `is_canonical=true` for display; do not claim exactly one per cluster. | Dedup counts may drift. |
| C-07 | `funnel_counts` field meanings are inferred from names; the writer was not read line-by-line. | Mark semantics INFERRED; avoid definitive round-total claims. | Round counts may be misinterpreted. |
| C-08 | `hist.offers.matched_job_id` looks like a job FK but no FK/relationship is documented. | Mark LOW-confidence INFERRED; require validation. | Archive job attribution may be wrong. |
| C-09 | `admin_worker_logs.run_id` looks like `admin_script_runs.id`, but no FK/join contract exists. | Do not claim a reliable join. | Run↔log correlation is not guaranteed. |
| C-10 | `emails.received_at` is nullable, but year-of-selection logic uses offer-mail arrival. | Handle NULL; do not silently drop or guess the year. | Year counts can miss rows. |
| C-11 | `offers` has no unique key; re-extraction can duplicate. | Count/aggregate with awareness; prefer documented sync outputs where possible. | Offer counts can inflate. |
| C-12 | `shortlist_events`/`student_placement_events` vocabularies are not exhaustive. | Filter known values; surface unknown values rather than guessing. | Rejection/selection counts may be incomplete. |
| C-13 | `studentplacements` is documented as legacy and empty, but legacy read functions still exist. | Do not use it as a source of truth; mark legacy reads empty. | Legacy endpoints return empty aggregates. |
| C-14 | `jobskills` exists but is empty; Superset supplies no skills. | Skill questions are unsupported; do not infer from JD. | Skill answers would be fabricated. |
| C-15 | Archive `documents` are always empty; live `jobdocuments` has files. | Do not promise archive brochures. | User expectation mismatch. |
| C-16 | `app_test` column names/counts match public, but types were not captured. | Mark type `not captured`; do not claim type identity. | Test-only; low production impact. |
| C-17 | The audit snapshot is 2026-11-12; live counts/sizes drift. | Quote snapshot/as-of; re-query for current. | Stale numeric answers. |
| C-18 | The old chatbot implementation was removed after the audit; its docs still describe it. | Treat chatbot-specific docs as historical; this KB is data/function-focused. | Don't rebuild from stale code docs. |
| C-19 | `hist` has 0 FKs, but many prose “joins” are described. | Classify all hist links as logical/inferred. | Referential integrity is not guaranteed. |
| C-20 | `admin_script_runs.status` has no CHECK; worker states do. | Do not validate script status against a guessed enum. | Status filters may miss values. |
| C-21 | `DATABASE_OVERVIEW.md` reports **110** indexes (99 public + 11 hist), but `COMPLETE_TABLE_CATALOG.md` itemises 40 primary keys + 2 unique constraints + 69 *Additional indexes* = **111** entries. `alembic_version_pkc` is listed both as the primary key of `public.alembic_version` and again under its *Additional indexes*. | Count `alembic_version_pkc` **once**, as a primary-key index. Reconciled total = **110** (99 public + 11 hist), matching the overview. | A naive sum of the catalog's index bullets over-counts by one. |

## How conflicts were resolved

1. **Live schema wins over prose** for names/types/nullability/constraints.
2. **Function body/catalog wins over narrative** for reads/writes, but body-level names that contradict schema are flagged.
3. **The more conservative grain** wins for counts (unique heads vs mappings; canonical vs raw).
4. **Unknown stays unknown.** No conflict was resolved by inventing a value.
