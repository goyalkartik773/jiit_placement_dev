# JIIT Placement Database Knowledge Base

**Purpose:** a source-grounded, retrieval-optimised description of the `jiit_placement` PostgreSQL database for natural-language question answering and Text-to-SQL. It documents the live public schema, the 2025-26 archive, the test/backup artifacts and all application functions.

**Source snapshot:** `docs/system-audit/` was captured **2026-11-12** from live PostgreSQL **18.6**. The authoritative sources are `COMPLETE_TABLE_CATALOG.md`, `POSTGRES_FUNCTION_CATALOG.md`, `TABLE_RELATIONSHIPS.md`, `BUSINESS_LOGIC.md`, `CHATBOT_KNOWLEDGE_MAP.md`, `API_DOCUMENTATION.md`, `DATA_FLOW_ARCHITECTURE.md`, `SECURITY_AND_DATA_QUALITY.md`, `SESSION_ARCHITECTURE.md`, `COMPLETENESS_VERIFICATION.md` and `DOCUMENTATION_GAPS.md`.

> The old chatbot implementation referenced in the audit was later removed from this repository. This KB is independent of that implementation and describes **data and database-function contracts**, not the removed chatbot code.

## Status legend

| Status | Meaning |
|---|---|
| **VERIFIED** | Technical fact directly captured from the live catalog/function definition (name, type, nullability, default, key, index, signature, body behaviour). It does **not** imply that an example query was executed. |
| **DOCUMENTED** | Business meaning or rule explicitly stated in the audit docs, but not independently re-validated against live rows. |
| **INFERRED** | A reasoned interpretation from names/context. It is labelled and must not be presented as an enforced relationship or a business guarantee. |
| **UNKNOWN** | The source does not provide enough information. This is an honest gap, not a value to guess. |

**Execution status is separate.** No SQL in this KB was executed against production. Every example is labelled `NOT_EXECUTED`; the few function calls use documented signatures only. Never upgrade an example to "verified" without executing it and recording the result.

## What is covered

- **55 tables**: 34 in `public` (including 5 backup tables), 11 in `hist`, 10 in `app_test`.
- **635 columns**: **497 individually typed** public+hist columns (398 + 99) and **138 app_test mirror columns** accounted for by verified name/count parity. app_test types were not separately captured.
- **72 functions** (71 distinct names; `fn_api_script_run_begin_v1` has 3- and 4-argument overloads).
- **18 enforced foreign keys**, all in `public`; `hist` has **0** FKs.
- **40 primary keys**, **2 unique constraints**, **3 CHECK constraints**, **110 indexes** (99 public + 11 hist), of which 10 are non-PK unique indexes (1 catalogued index is a duplicate of a primary-key index and is counted once).
- **10 business domains**, **39 intents**, **33 rules**, **28 glossary terms**, **31 synonym groups**, **25 query examples**.
- **23 inferred relationships** and **12 canonical join paths**, explicitly separated from enforced FKs.
- **278 self-contained retrieval chunks** in `retrieval_chunks.jsonl`.

## Directory map

```
database-knowledge-base/
├── README.md
├── database_overview.md
├── knowledge_index.json
├── retrieval_chunks.jsonl
├── business_domains/
│   ├── domain_catalog.md
│   └── individual_domain_files/
├── tables/
│   ├── table_catalog.json
│   └── individual_table_files/
├── columns/
│   └── column_dictionary.json
├── relationships/
│   ├── relationship_catalog.json
│   ├── verified_relationships.md
│   ├── inferred_relationships.md
│   └── join_paths.md
├── functions/
│   ├── function_catalog.json
│   └── individual_function_files/
├── business_knowledge/
│   ├── business_glossary.md
│   ├── synonyms.json
│   ├── business_rules.md
│   └── intent_catalog.json
├── query_knowledge/
│   ├── intent_to_tables.json
│   ├── query_examples.json
│   └── query_capabilities.md
└── quality_assurance/
    ├── source_traceability.json
    ├── documentation_gaps.md
    ├── conflicting_information.md
    ├── verification_status.json
    └── coverage_audit.md
```

## Retrieval guidance

Use `retrieval_chunks.jsonl` as the primary index. Each chunk has a stable `id`, `object_type`, `domain`, related objects, concepts, synonyms, source references and verification status, plus a self-contained `text` field. Table chunks describe purpose/columns/relationships/caveats; function chunks describe signatures/safety/reads/writes; intent chunks carry the question→tables→filters→SQL mapping.

Recommended retrieval order:
1. Match the user question to an **intent chunk** (`object_type=intent`).
2. Load the referenced **table/column** chunks and the relevant **rule** chunks.
3. If an API function is the documented source, use its function chunk before writing raw SQL.
4. State the grain (mappings vs unique students), the season, the package unit and the as-of date.
5. Refuse or qualify unsupported questions (applications, rejection reasons, skills, predictions).

## Hard boundaries

- **Seasons:** live = `public` (202627); archive = `hist` (202526). No union, no shared ids, no cross-season FK. Never mix them in one result without explicit separate labels.
- **Public vs admin:** `gmailmessages`, `gmailattachments`, `emailextractions`, `admin_*`, `studentplacements` and all write/delete functions are **not** anonymous-chatbot scope. They can contain PII, credentials-adjacent metadata or destructive power.
- **No PII exposure:** do not return raw email bodies, student emails/phones or admin usernames in public answers. Aggregate or minimise.
- **No destructive actions:** `fn_api_delete_all_*` and `fn_api_worker_log_prune_v1` require explicit human approval and a backup. The chatbot must never call them autonomously.
- **No invented facts:** if the source documents a column but not its vocabulary or business rule, the KB says UNKNOWN. Do not fill gaps with plausible assumptions.
- **Freshness:** row counts/sizes are 2026-11-12 snapshots. Counts drift; use “as of the documented snapshot” or query live with authorization.

## Coverage summary (details in `quality_assurance/coverage_audit.md`)

| Dimension | Covered | Total | Note |
|---|---:|---:|---|
| Tables | 55 | 55 | 45 individually documented + 10 app_test mirrors |
| Columns individually typed | 497 | 497 | public 398 + hist 99 |
| app_test mirror columns | 138 | 138 | names/counts verified; types not captured |
| Functions | 72 | 72 | including overloads |
| Enforced FKs | 18 | 18 | all public |
| Domains | 10 | 10 | curated |
| Intents | 39 | 39 | 4 explicitly unsupported |
| Rules | 33 | 33 | source-grounded |
| Query examples | 25 | 25 | **none executed** |

Column semantic confidence: **487 DOCUMENTED**, **39 INFERRED**, **109 UNKNOWN**. Schema existence is VERIFIED for every non-app_test column; app_test is DOCUMENTED by parity.

## Maintenance

When the live database changes:
1. Re-capture `COMPLETE_TABLE_CATALOG.md` and `POSTGRES_FUNCTION_CATALOG.md` from `pg_catalog`.
2. Diff table/column/function sets and update `parsed.json`-equivalent input.
3. Re-run the generator or manually update the affected individual file, catalog JSON, intent mapping and chunks.
4. Re-run the coverage audit; never claim 100% without re-verification.
5. Keep this KB local until the team explicitly approves commit/push/deployment.
