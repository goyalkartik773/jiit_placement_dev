# JIIT Placement Chatbot — Refactoring Final Report

**Branch:** `feature/chatbot-refactor` (from `feature/chatbot-rebuild`)
**Date:** 2026-11-29
**Scope:** structural and code-quality refactor of `chatbot/` only — **no chatbot behaviour change**.

---

## A. Summary

The chatbot Python codebase (71 files, 12.2 MB) has been reorganised from a
flat set of sibling packages (`backend/`, `query_understanding/`, `retrieval_engine/`,
`text_to_sql/`, `retrieval_evaluation/`) into an industry-standard `src/` layout
with a single installable package `jiit_chatbot`, separate `evaluation/` and
`tests/` trees, and a consolidated `pyproject.toml`. Every protected component
(QueryRouter, StructuredQueryContext, SessionResolver, HybridRetriever, the SQL
lifecycle and validator, `ChatbotDataAccess`, `fn_norm_company_v1()`, the
public(2026-27)/hist(2025-26) split, session isolation, placement calculations,
LLM provider fallback, the API contract and the frontend integration) is byte-for-byte
equivalent in behaviour.

Audit → baseline → plan were completed before any file moved; a full backup was
taken first (`C:\Users\HP\AppData\Local\Temp\opencode\chatbot_backup_before_refactor.zip`,
2.4 MB) because `chatbot/` is entirely untracked in git. All pre-existing
modified files in `frontend/`, `services/placement_pipeline/` and the rest of the
tree were left untouched.

## B. Structure (before / after)

Before:
```
chatbot/
├── backend/                 (app, config, contracts, orchestrator, answer_generation)
├── query_understanding/     (router, session, intent, entity, ambiguity, planner, …)
├── retrieval_engine/        (BM25 + dense + RRF, ingestion, enrichment)
├── retrieval_evaluation/    (retrieval benchmark + gold dataset)
├── text_to_sql/             (grounding, generation, validation, execution, result
│   └── evaluation/          (SQL benchmark + metrics + provider)
├── database-knowledge-base/ (data — not moved, see §E)
├── requirements.txt
└── (tests lived inside */tests/)
```

After:
```
chatbot/
├── src/jiit_chatbot/        installable package (api, core, orchestration,
│                            query_understanding, retrieval, text_to_sql)
├── evaluation/              retrieval / text_to_sql / query_understanding
├── tests/                   unit / integration / security / regression
├── docs/                    architecture / development (incl. refactoring.md)
├── database-knowledge-base/ (unchanged location — see §E)
└── pyproject.toml           (replaces requirements.txt)
```

Module map:

| Before | After |
|---|---|
| `backend/app.py`, `config.py`, `contracts.py` | `src/jiit_chatbot/api/app.py`, `core/config.py`, `core/contracts.py` |
| `backend/orchestrator.py`, `answer_generation.py` | `src/jiit_chatbot/orchestration/` |
| `query_understanding/` | `src/jiit_chatbot/query_understanding/` |
| `retrieval_engine/` | `src/jiit_chatbot/retrieval/` |
| `text_to_sql/` | `src/jiit_chatbot/text_to_sql/` |
| `retrieval_evaluation/` | `evaluation/retrieval/` |
| `*/evaluation/`, `*/tests/` | `evaluation/<domain>/`, `tests/<kind>/` |

Deliberately **not** created: `providers/`, `shared/`, `api/routes/`,
`knowledge_base/`, `scripts/`, `deployment/` (no need), and `database-knowledge-base/`
is not moved (§E).

## C. Changes made

1. **Audit (Stage 1)** — 71 Python files, 174 Markdown, 55 JSON; import graph
   mapped (single path `app → orchestrator → router → retrieval|text_to_sql →
   answer_generation`); 21 CLI entry points; path-sensitivity table; classification
   table (KEEP/MOVE/MERGE/DELETE/INVESTIGATE). INVESTIGATE items resolved
   (`access_boundary.py` is used; `retriever.py` is used; `gen_dev.py` moved, not
   deleted; `router.py` `sys.path` fallback deleted).
2. **Baseline (Stage 2)** — recorded before any change (§D).
3. **Moves (Stage 3)** — all four packages, evaluation suites, tests, and docs
   relocated; 9 `__init__.py` markers created; 4 obsolete ones deleted.
4. **Imports (Stage 4)** — 122 import lines rewritten across 32 files via a
   single-pass ordered regex; cross-package `backend` split handled in a second
   pass (`api/app.py`, `orchestration/chat_orchestrator.py`).
5. **Paths (Stage 4b)** — `core/paths.py` added as the single source of repo/KB/
   cache resolution; every `parents[N]` guess in library code replaced;
   `router.py` `try/except ImportError` fallback deleted; test/eval `sys.path`
   bootstraps corrected; CWD literals repointed.
6. **Lint (Stage 5)** — 3-file BOM strip; `ruff --fix` removed 55 unused imports;
   33 hand edits (16 F841 dead locals, 1 F811 shadowed property, 11 E701/E702
   one-liners, 4 E741 ambiguous names, 2 B023, 2 B007); 1 mid-file import hoisted;
   29 legitimate E402 cases handled via per-file ignores. Final: `All checks passed!`.
7. **Docs (Stage 6)** — `requirements.txt` deleted; `README.md`, `END_TO_END_SETUP.md`,
   `BACKEND_REPORT.md`, `docs/architecture/query-understanding.md`, the two
   evaluation READMEs updated; historical reports annotated.

## D. Verification (baseline vs. post-refactor)

| Check | Baseline | Post-refactor | Status |
|---|---|---|---|
| Backend regression | 237 passed, 1 skipped (171.29s) | **237 passed, 1 skipped** | PASS |
| `ruff check chatbot` | (not configured) | **All checks passed!** | PASS |
| Frontend build | exit 0, 310 modules, 18.68s | exit 0, 310 modules, 7.94s | PASS |
| Retrieval benchmark sha256 | `09ee25bf…94e5` | `09ee25bf…94e5` | PASS (unchanged) |
| SQL benchmark `--check` | 92 questions, 0 warnings | 92 questions, 0 warnings | PASS |
| `/healthz` | role `jiit_chatbot_ro`, execution enabled | role `jiit_chatbot_ro`, execution enabled | PASS |
| Circular import | n/a | `import jiit_chatbot.api.app` succeeds | PASS |
| Empty directories | n/a | none | PASS |

10-question smoke test against the running backend (port 8001, new structure):
`Verified` (hybrid, SQL executed) for "companies visited 2025-26", "active jobs",
"average package"; `Ambiguous` for "Tell me about placements."; `Unsupported` for
out-of-domain and PII questions; clarification routing works.

## E. Behaviour preservation evidence

- **Provenance keys preserved byte-for-byte where they affect answers.**
  `retrieval_engine/ingestion.py` → `src/jiit_chatbot/retrieval/ingestion.py`
  embeds literal `chatbot/database-knowledge-base/…` strings into `source_refs`
  that are rendered in the answer *Sources* disclosure, so `database-knowledge-base/`
  is deliberately **not** moved. The three *code* provenance keys in
  `SOURCE_FILES` and the manifest's `generator` label were repointed to the new
  paths, and the manifest's `ingestion.py` hash was recomputed (its bytes changed
  during the refactor); the other two hashes and all `chunk_content_hashes` are
  untouched.
- **Gold datasets untouched.** Retrieval benchmark sha256 and SQL benchmark
  `--check` both match baseline exactly.
- **No SQL validation weakening.** `sql_validator`, `access_boundary`,
  `ChatbotDataAccess` boundary, `fn_norm_company_v1()`, the read-only role
  `jiit_chatbot_ro`, and the execution gate are unchanged. `test_security.py`
  (12 cases) and the validator tests still pass.
- **Session isolation, placement calculations, LLM provider fallback, API contract
  and frontend integration** are untouched (no edits to those modules beyond
  import-path updates).
- **`mock.patch` target** updated from `retrieval_engine.ingestion.SourceEnricher`
  to `jiit_chatbot.retrieval.ingestion.SourceEnricher` (the only change to a test
  assertion; behaviour identical).
- **No benchmark/gold/KB edits**, no weakening of security tests, no unrelated
  file changes (`frontend/src/services/documentService.ts`,
  `services/placement_pipeline/*` left alone).

## F. Remaining / known limits

- Gemini free tier (~20 req/day per model) still limits live evals (carried over,
  non-blocking).
- `chatbot/` remains untracked in git by design (it was untracked at the start);
  the safety net is the pre-refactor backup zip, not git history. Nothing has been
  committed or pushed; approval is required before any commit.
- The two pre-existing mojibake entries (`tests/unit/text_to_sql/test_text_to_sql.py:10`
  `?"`) were noted in the audit and not introduced by this refactor.
- `docs/ARCHITECTURE.md` (root-level) still references `services/placement_pipeline`;
  that is a different subsystem and is out of scope.

## G. Verdict

**REFACTORING COMPLETE — ALL REGRESSIONS PASSED**

All 237 tests pass (1 skipped, matching baseline exactly); `ruff check chatbot`
is clean; the frontend builds; both benchmarks are byte-identical; `/healthz`
reports the verified read-only role with execution enabled; the backend runs
from the new `src/jiit_chatbot` structure; and a live 10-question smoke test
exercises every answer `Kind`. No behaviour change was introduced.
