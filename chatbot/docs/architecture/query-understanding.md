# Query Understanding and Intent Routing — Architecture

## Purpose

`chatbot/src/jiit_chatbot/query_understanding/` converts a natural-language placement question into a
validated `StructuredQueryContext`. It never generates or executes SQL; retrieval is
delegated to `chatbot/src/jiit_chatbot/retrieval/`. The database knowledge base
(`chatbot/database-knowledge-base/`) is the single source of truth for intents, tables,
relationships, functions and rules.

## Pipeline (fixed order)

1. **Normalization** (`normalizer.py`) — whitespace, casing, contraction expansion, dash
   normalization (en/em/Unicode hyphens), conversational-prefix stripping. Identifiers,
   session codes and technical tokens are preserved.
2. **Entity extraction** (`entity_extractor.py`) — company names (KB-grounded corporate
   suffix handling + alias table), branch, session, roll number, CGPA vs percentage
   (rule R-08), package amount, campus, location, deadline, job/placement status.
   Multiple companies are extracted via span overlap.
3. **Session / temporal resolution** (`session_resolver.py`) — explicit session labels,
   relative language (this season / last season / archive), cross-session comparison
   detection, frontend-session injection, unsupported future sessions, and an explicit
   `unresolved` representation when no session can be established.
4. **Intent classification** (`intent_classifier.py`) — BM25 over the KB intent catalog
   (name, aliases, example questions), token folding, phrase boosts, hard
   unsupported/security guards, and live→archive projection. Optional LLM assist.
5. **Ambiguity detection** (`ambiguity_detector.py`) — subjective ranking without a
   metric, count grain (mappings vs unique heads, R-02), broad requests, comparison
   without targets, personal advice without a profile, deictic references.
6. **Query decomposition** (`decomposer.py`) — conservative clause splitting with
   per-clause classification, shared-constraint propagation, KB-derived knowledge
   areas and dependency links.
7. **Retrieval-plan construction** (`retrieval_planner.py`) — KB-grounded tables,
   functions, rules, relationships, join paths, columns and filters. Schema routing
   (live / archive / multi / unresolved / unsupported) is enforced here.
8. **Hybrid retrieval** — the existing `HybridRetriever` is called once per sub-query
   (or once for a simple question). No second retriever is created.
9. **Structured output** (`models.py`) — `StructuredQueryContext` with
   `validation_errors` produced by `validate_structured_output`.

## Output contract

`StructuredQueryContext` (JSON-serialisable via `to_dict()` / `to_json()`):

- `original_question`, `normalized_question`
- `primary_intent` (IntentCategory), `secondary_intents`, `intent_id` (KB INT-xxx)
- `entities` (list of ExtractedEntity)
- `session_context` (requested_sessions, is_comparison, is_resolved, target_schema, source)
- `ambiguity` (is_ambiguous, ambiguity_reason, missing_information, clarification_question)
- `is_multi_part`, `sub_queries` (id, text, primary_intent, intent_id, entities,
  required_knowledge_areas, dependencies)
- `retrieval_plan` (knowledge_areas, expected_tables, expected_relationships,
  expected_functions, expected_rules, expected_columns, retrieval_passes,
  query_expansion_useful, filters, notes)
- `confidence`, `is_refusal`, `refusal_reason`
- `retrieval_context_summary`, `retrieved_chunk_ids`, `processing_time_ms`
- `validation_errors`

## Session isolation

- `public` = live 2026-27 session; `hist` = archived 2025-26 session.
- The two schemas are never merged; a cross-session question is a `multi` comparison
  (two result sets, never a SQL union).
- The frontend supplies the active session. An explicit session in the question wins.
- When no session can be established the resolver returns `target_schema="unresolved"`,
  `requested_sessions=[]`, `is_resolved=False`. The router then asks for clarification
  instead of guessing. Unsupported future sessions (e.g. 2027-28) return
  `target_schema="unsupported"`.

## Security and refusal

- Safety analysis is shared with the retrieval engine (`jiit_chatbot.retrieval.entities.analyze_query`).
- Admin/destructive, PII, personal-scope, prediction, skills, rejection-reason,
  backlog and application-status topics are refused deterministically.
- The LLM (when enabled) can only refine an answerable classification; it can never
  create a refusal, change the session, alter entities or influence permissions.
- Hard personal-scope detection fires on possessives and first-person verb phrases
  only; a bare "me/I/for me" never triggers refusal (so advisory questions route to
  ambiguity).

## KB grounding

`kb_grounding.py` is the single read-only loader for:

- intent catalog (`business_knowledge/intent_catalog.json`)
- intent→tables (`query_knowledge/intent_to_tables.json`)
- table catalog (`tables/table_catalog.json`)
- relationship catalog (`relationships/relationship_catalog.json`)
- function catalog (`functions/function_catalog.json`)
- business rules (`business_knowledge/business_rules.md`)
- session mapping (`SESSION_SCHEMA`, `normalize_session_label`, etc.)

`plan_is_grounded()` validates that every table, function, rule and relationship
named by a plan actually exists in the KB.

## LLM classifier (optional)

`LLMClassifier` is provider-configurable (Gemini REST or OpenAI-compatible) via
environment variables `QU_LLM_PROVIDER`, `QU_LLM_MODEL`, `QU_LLM_API_KEY` /
`GEMINI_API_KEY` / `OPENAI_API_KEY`, `QU_LLM_BASE_URL`. It returns `None` on any
failure; `_validate_llm_output` rejects unknown intent ids, unknown categories,
out-of-range confidence and non-boolean flags, and corrects a category that
disagrees with the KB intent id.

## Evaluation

Run from `chatbot/evaluation/query_understanding/`:

    python evaluate_query_understanding.py --split dev
    python evaluate_query_understanding.py --split test
    python evaluate_query_understanding.py --split all

Reports intent accuracy, entity P/R/F1, session accuracy, ambiguity accuracy,
decomposition accuracy, retrieval-plan coverage, invalid-output rate and
avg/p50/p95 latency. Hand-labelled gold lives in `entity_gold.json` and
`decomposition_gold.json`. The retrieval benchmark and gold are never modified.

## Tests

    python -m pytest chatbot/tests -q

The retrieval-engine tests must continue to pass (no regression).

## Limitations

- Intent accuracy on the test split is below production grade (see evaluation report).
- The retrieval engine itself is verdict NOT READY; query understanding does not
  change that.
- Decomposition is conservative and only splits genuine multi-clause data requests.
- Entity extraction is rule-based; rare phrasings may be missed.
- No SQL is generated or executed by this module.
""", "path":"D:\\jiit_placement_alerts\\chatbot\\query_understanding\\ARCHITECTURE.md"}