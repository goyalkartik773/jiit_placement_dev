# Chatbot Refactoring — Audit, Baseline and Migration Log

This document records the structural refactor of the JIIT Placement Chatbot
Python codebase. It is written in the order the work happened:

1. Stage 1 — Audit (inventory, dependency map, classification)
2. Stage 2 — Baseline (tests, benchmarks, build, health)
3. Stage 3–7 — Migration and code-quality work (log appended per stage)
4. Stage 8–9 — Full regression, smoke test and final audit

No chatbot behaviour (routing, retrieval, SQL generation/validation/execution,
session isolation, API contract, frontend integration) is changed by this work.

---

## 1. Stage 1 — Audit

### 1.1 Repository state at start

| Item | Value |
|---|---|
| Branch | `feature/chatbot-rebuild` (a dedicated refactor branch is created for this work) |
| `chatbot/` git state | **entirely untracked** (`?? chatbot/`) — no git history as a safety net |
| Pre-existing modified files (untouched by this refactor) | `frontend/src/services/documentService.ts`, `services/placement_pipeline/app/gmail/imap_watcher.py`, `services/placement_pipeline/app/schemas/sync.py`, `services/placement_pipeline/app/services/sync_service.py`, `services/placement_pipeline/app/tests/test_imap_watcher.py` |
| Chatbot-related modified files (previous task, uncommitted) | `.env.example`, `frontend/.env.development`, `frontend/src/components/chat/ChatWidget/*`, `frontend/src/components/layout/MainLayout/MainLayout.tsx`, `frontend/src/services/apiClient.ts`, `frontend/src/services/chatService.ts`, `frontend/src/types/chat.types.ts`, `docs/CHATBOT.md`, `docs/CHATBOT_QA_REPORT.md`, `docs/system-audit/` |
| Stashes | none |

Because `chatbot/` is untracked, a full file backup was taken **before** any
file was moved (see §7, Stage 3).

### 1.2 Inventory

71 Python files, 174 Markdown files, 55 JSON files, 7 JSONL, 12.2 MB total.

Top-level entries:

```text
chatbot/
├── backend/                 FastAPI app + config + contracts + orchestrator + RAG answer writer
├── query_understanding/     QueryRouter, session resolver, intent/entity/ambiguity, retrieval planner
├── retrieval_engine/        BM25 + dense + RRF hybrid retriever, ingestion, enrichment
├── retrieval_evaluation/    retrieval benchmark suite + gold dataset
├── text_to_sql/             schema grounding → generation → validation → execution → result processing
│   └── evaluation/          SQL benchmark suite + metrics + LLM provider recording
├── database-knowledge-base/ catalogs, business rules, relationships, functions (data, not code)
├── BACKEND_REPORT.md  END_TO_END_SETUP.md  README.md  requirements.txt
└── caches: __pycache__ ×56, .pytest_cache, .retrieval_cache
```

### 1.3 Entry points

Runtime entry point:

```text
uvicorn backend.app:app --app-dir chatbot --host 127.0.0.1 --port 8001
```

CLI entry points (`if __name__ == "__main__"`) — 21 files, all evaluation /
benchmark / KB-build scripts. They are invoked by hand or by documented
commands and must stay executable after the move.

### 1.4 Dependency map (internal imports)

```text
backend.app ─────────► backend.config, backend.contracts, backend.orchestrator,
 │                      text_to_sql.sql_executor
 │
 └─► backend.orchestrator ─► backend.answer_generation, backend.config,
 backend.contracts,
       │                     query_understanding.router/.models,
       │                     text_to_sql.{schema_grounding,sql_generator,
       │                                   sql_validator,sql_executor,
       │                                   result_processing,models}
       │
       ├─► query_understanding.router ─► (all QU submodules) + retrieval_engine
       ├─► query_understanding.llm_classifier ─► query_understanding.models
       └─► text_to_sql.service ─► schema_grounding, sql_generator, sql_validator

text_to_sql.{access_boundary,schema_grounding,result_processing,sql_validator}
       └─► query_understanding.kb_grounding

retrieval_evaluation.* ─► retrieval_engine, query_understanding
query_understanding.evaluation.* ─► retrieval_evaluation.scripts.*
retrieval_evaluation.run_ablations ─► query_understanding.evaluation.repro_eval
text_to_sql.evaluation.* ─► text_to_sql.service, query_understanding.*
```

Key observations:

* There is a single request path: `app → orchestrator → router → (retrieval |
  text_to_sql) → answer_generation`. No second classifier or parallel router.
* `backend` is a cohesive 5-module package (139 / 140 / 125 / 211 / 587 lines)
  that mixes three responsibilities: HTTP surface, runtime configuration and
  API contracts (core), and the request pipeline (orchestration).
* Evaluation tooling is split across three different homes
  (`retrieval_evaluation/`, `query_understanding/evaluation/`,
  `text_to_sql/evaluation/`) and one stray script at package root
  (`query_understanding/evaluate_understanding.py`).
* Tests live inside the packages they test (`*/tests/`), not in a test tree.

### 1.5 Path-sensitivity (the main migration risk)

The codebase resolves data files with `Path(__file__).resolve().parents[N]`
and with CWD-relative literals such as `Path("chatbot/retrieval_evaluation/…")`.
Every file that moves must have its `parents[N]` recomputed. Sites found:

| File | Current computation | Resolves to |
|---|---|---|
| `backend/config.py` | `parents[2]` | repo root (for `.env`) |
| `retrieval_engine/config.py` | `parents[2]`, `parents[1]` | repo root, `chatbot/` |
| `query_understanding/kb_grounding.py` | `parents[1]` | `chatbot/` (KB root) |
| `query_understanding/router.py` | `parents[1]` | `sys.path` fallback hack |
| `retrieval_engine/evaluate_engine.py` | `parents[2]` | repo root |
| `text_to_sql/evaluation/provider.py` | `parents[3]` | repo root (for `.env`) |
| `text_to_sql/evaluation/{build_benchmark,run_evaluation}.py` | `EVAL_DIR.parents[1]` | `chatbot/` |
| 6 test files | `parents[3]` | repo root |
| 7 evaluation scripts | `parents[2]` / `parents[3]` | repo root |
| `query_understanding/evaluate_understanding.py` | CWD-relative literal | `chatbot/retrieval_evaluation/…` |

`retrieval_engine/enrichment.py` embeds the **literal display strings**
`chatbot/database-knowledge-base/…` into chunk `source_refs`, which are shown
to users in the answer *Sources* disclosure. Those strings are part of the
observable answer payload.

### 1.6 Classification

Legend: **KEEP** correctly placed · **MOVE** useful, wrong home · **MERGE**
duplicate responsibility · **DELETE** confirmed unnecessary · **INVESTIGATE**
purpose unclear.

#### KEEP (no change)

| Path | Reason |
|---|---|
| `query_understanding/*.py` (router, session_resolver, intent_classifier, entity_extractor, ambiguity_detector, retrieval_planner, decomposer, normalizer, models, llm_classifier, kb_grounding) | Protected components; correct responsibility, correct home |
| `retrieval_engine/{bm25,dense,hybrid,entities,ingestion,enrichment,synonyms,models,config}.py` | Protected retrieval stack |
| `text_to_sql/{schema_grounding,sql_generator,sql_validator,sql_executor,access_boundary,result_processing,service,models}.py` | Protected text-to-SQL lifecycle and security boundary |
| `backend/*` (responsibility) | Required — only the *home* changes |
| `database-knowledge-base/**` | Data. **Not moved** — see §5.1 |
| `retrieval_evaluation/benchmark_questions.json` | Gold dataset. Content must stay byte-identical |
| `text_to_sql/evaluation/*.json` (SQL benchmark) | Gold dataset |
| `requirements.txt` | Replaced by `pyproject.toml` — see §5.4 |

#### MOVE

| From | To | Reason |
|---|---|---|
| `backend/app.py` | `src/jiit_chatbot/api/app.py` | HTTP surface only |
| `backend/config.py` | `src/jiit_chatbot/core/config.py` | runtime configuration |
| `backend/contracts.py` | `src/jiit_chatbot/core/contracts.py` | API request/response contracts used by both `api` and `orchestration` |
| `backend/orchestrator.py` | `src/jiit_chatbot/orchestration/chat_orchestrator.py` | request pipeline |
| `backend/answer_generation.py` | `src/jiit_chatbot/orchestration/answer_generation.py` | response generation stage |
| `query_understanding/**` | `src/jiit_chatbot/query_understanding/**` | into the installable package |
| `retrieval_engine/**` | `src/jiit_chatbot/retrieval/**` | name matches responsibility; into the package |
| `text_to_sql/**` (minus `evaluation/`, `tests/`) | `src/jiit_chatbot/text_to_sql/**` | into the installable package |
| `retrieval_evaluation/**` | `evaluation/retrieval/**` | evaluation is not library code |
| `text_to_sql/evaluation/**` | `evaluation/text_to_sql/**` | same |
| `query_understanding/evaluation/**` + `evaluate_understanding.py` | `evaluation/query_understanding/**` | same |
| `retrieval_engine/evaluate_engine.py` | `evaluation/retrieval/evaluate_engine.py` | evaluates the retriever; never imported as a library |
| `*/tests/*` (9 files) | `tests/{unit,integration,security,regression}/` | one test tree |

#### INVESTIGATE → resolved

| Item | Finding | Action |
|---|---|---|
| `text_to_sql/access_boundary.py` "never imported" | False negative of the audit script: it **is** imported relatively (`from . import access_boundary`) by `sql_validator`, `schema_grounding`, `result_processing`, and absolutely by `build_benchmark` and `test_text_to_sql` | **KEEP** — this is the `ChatbotDataAccess` allow-list |
| `retrieval_evaluation/scripts/retriever.py` "never imported" | Imported by `scripts/evaluate.py` via a same-directory `sys.path` hack | **KEEP** |
| `query_understanding/evaluation/gen_dev.py` | Regenerates `dev_questions.json`, which `evaluate_query_understanding.py` reads. One-way generator, output checked in | **MOVE** to `evaluation/query_understanding/` |
| `backend/tests/test_backend.py` | API-level test of the FastAPI app | **MOVE** to `tests/integration/` |
| `query_understanding/router.py:44-52` | `try/except ImportError` that re-inserts `chatbot/` onto `sys.path` to import `retrieval_engine` | **DELETE** the fallback once both live in the same package (import becomes unconditional) |
| `backend/__init__.py` (1 line) | Package marker for a package that is being split | **DELETE**, replaced by three sub-package markers |

#### DELETE (confirmed, after reference search)

| Path | References found | Replacement |
|---|---|---|
| `chatbot/requirements.txt` | only `chatbot/README.md`, `chatbot/END_TO_END_SETUP.md`, `chatbot/BACKEND_REPORT.md` (docs, updated in Stage 7); **no** CI, Docker or workflow reference | `pyproject.toml` `[project.dependencies]` |
| 56 × `__pycache__`, `.pytest_cache`, `.retrieval_cache` | generated | regenerated on demand; git-ignored |

Nothing else is deleted. Benchmark datasets, gold labels, knowledge-base
catalogs, relationship definitions, business rules, security tests and setup
documentation are all retained.

---

## 2. Stage 2 — Baseline (recorded before any change)

Run on the unmodified tree.

| Check | Command | Result |
|---|---|---|
| Backend regression | `python -m pytest chatbot/query_understanding/tests chatbot/retrieval_engine/tests chatbot/text_to_sql/tests chatbot/backend/tests -q` | **237 passed, 1 skipped** in 171.29s |
| Frontend production build | `cd frontend && npm run build` (`tsc --noEmit && vite build`) | **exit 0**, 310 modules, built in 18.68s |
| Retrieval benchmark integrity | `sha256(chatbot/retrieval_evaluation/benchmark_questions.json)` | `09ee25bf61bb077aed89323aac80574ca9de60c9767533a534587f04a64f94e5` |
| SQL benchmark | `python build_benchmark.py --check` | **92 questions, 0 warnings**, writes nothing |
| Backend health | `GET http://127.0.0.1:8001/healthz` | `{"status":"ok","enabled":true,"execution_enabled":true,"db_role_check":{"ok":true,"role":"jiit_chatbot_ro","issues":[]}}` |

These numbers are the yardstick for Stage 8. Any deviation is a regression.

---

## 3. Target structure

```text
chatbot/
│
├── src/
│   └── jiit_chatbot/
│       ├── __init__.py
│       ├── api/
│       │   ├── __init__.py
│       │   └── app.py                 FastAPI app, routes, CORS, envelope
│       ├── core/
│       │   ├── __init__.py
│       │   ├── config.py              environment-driven BackendConfig
│       │   ├── contracts.py           ApiEnvelope / ChatAnswer / SqlMetadata
│       │   └── paths.py               single source of repo / KB path resolution
│       ├── orchestration/
│       │   ├── __init__.py
│       │   ├── chat_orchestrator.py   routing, gates, SQL lifecycle, answer kind
│       │   └── answer_generation.py   grounded RAG / SQL / hybrid answer text
│       ├── query_understanding/       QueryRouter + session/intent/entity/ambiguity
│       ├── retrieval/                 BM25 + dense + RRF hybrid retriever
│       └── text_to_sql/               grounding → generation → validation → execution
│
├── evaluation/
│   ├── retrieval/                     retrieval benchmark suite + gold dataset
│   ├── text_to_sql/                   SQL benchmark suite + metrics + provider
│   └── query_understanding/           intent/entity/decomposition evaluations
│
├── tests/
│   ├── unit/{query_understanding,retrieval,text_to_sql}/
│   ├── integration/                   FastAPI app + SQL executor
│   ├── security/                      access boundary, validator, read-only guarantees
│   └── regression/                    metric-stability tests
│
├── docs/
│   ├── architecture/                  request lifecycle + module map
│   └── development/                   this file, baseline, standards
│
├── database-knowledge-base/           NOT moved (see §5.1)
├── pyproject.toml                     package metadata, dependencies, pytest/ruff config
├── README.md  BACKEND_REPORT.md  END_TO_END_SETUP.md
```

Deliberately **not** created, because nothing in the codebase needs them:

* `providers/` — the only LLM provider module (`query_understanding/llm_classifier.py`)
  imports `query_understanding.models`; relocating it into a separate top-level
  package would create an import cycle for no gain.
* `shared/` — `core/` already holds the two shared modules (config, contracts).
  A third package would be an empty abstraction.
* `api/routes/`, `api/middleware/`, `api/dependencies.py` — `app.py` is 139
  lines with four endpoints; splitting it would add indirection only.
* `knowledge_base/`, `scripts/`, `deployment/` — the knowledge base stays where
  its path literals point (§5.1), there are no standalone setup/maintenance
  scripts outside `evaluation/`, and the chatbot has no Docker/CI artefacts of
  its own (verified: no workflow, Dockerfile or compose service references it).

---

## 4. Non-goals

* No behaviour change: routing, refusal policy, retrieval ranking, SQL
  generation/validation/execution, session isolation, placement calculations,
  provider fallback, API payloads, frontend integration.
* No benchmark/gold/KB edits.
* No weakening of SQL validation or the access boundary.
* No frontend redesign; only import/config references if a path changes.

---

## 5. Decisions and rationale

### 5.1 `database-knowledge-base/` is not moved

`retrieval_engine/enrichment.py` writes literal strings such as
`chatbot/database-knowledge-base/business_knowledge/business_rules.md` into
chunk `source_refs`, and those are rendered verbatim in the answer *Sources*
disclosure. Moving the directory would either stale those strings (visible
answer change) or require editing retrieval output. Ingestion, KB grounding and
five evaluation scripts also resolve it by path. The directory name already
describes its content, so it stays.

### 5.2 Gold datasets stay beside their scripts

`benchmark_questions.json` and the SQL benchmark JSONs are not relocated into a
separate `datasets/` folder: keeping them next to the script that owns them
keeps `--check` / `--write` commands stable and makes the "no gold edits"
invariant trivially checkable by SHA-256.

### 5.3 One package, one import root

All runtime code becomes `jiit_chatbot.*`, so `sys.path` manipulation
disappears from library modules. Evaluation code lives outside `src/` but is
still importable because `chatbot/` itself is added to `sys.path` by
`pyproject.toml` (`pythonpath = ["src", "."]`) for pytest, and by a one-line
bootstrap in the handful of scripts that are executed directly.

### 5.4 Dependencies: one source of truth

`pyproject.toml` declares the dependencies. `requirements.txt` is removed
instead of being kept as a second, drifting copy; the three chatbot documents
that mention it are updated to `pip install -e chatbot/`.

---

## 6. Stage log

### Stage 3 — File moves (executed by `stage3_moves.py`)

- 4 top-level packages relocated: `backend/`→`src/jiit_chatbot/{api,core,orchestration}`,
  `query_understanding/`→`src/jiit_chatbot/query_understanding/`,
  `retrieval_engine/`→`src/jiit_chatbot/retrieval/`,
  `text_to_sql/`→`src/jiit_chatbot/text_to_sql/`.
- Evaluation suites → `evaluation/{retrieval,text_to_sql,query_understanding}/`.
- Tests → `tests/{unit,integration,security,regression}/`.
- 9 `__init__.py` markers created; 4 obsolete test/backend markers deleted.
- `query_understanding/ARCHITECTURE.md` → `docs/architecture/query-understanding.md`.
- `database-knowledge-base/`, `src/jiit_chatbot/retrieval/config.py` (KB root), manifest
  and gold datasets left in place (see §5.1, §5.2).

### Stage 4 — Import rewrites (executed by `stage4_imports.py`)

- 122 import lines rewritten across 32 files, single-pass ordered regex.
- Cross-package `backend` split handled in `stage4c_fixups.py` (14 more edits):
  `api/app.py`, `orchestration/chat_orchestrator.py` (config/contracts/orchestrator
  now point at `core` / `orchestration`).
- `mock.patch("retrieval_engine.ingestion.SourceEnricher")` →
  `"jiit_chatbot.retrieval.ingestion.SourceEnricher"` (provenance key rename
  only — answer payload preserved).

### Stage 4b — Path computations and `sys.path` (executed by `stage4b_paths.py`)

- `core/paths.py` added: `find_repo_root()` walks upward for `chatbot/`+`frontend/`,
  exposes `REPO_ROOT`, `CHATBOT_ROOT`, `KNOWLEDGE_BASE_ROOT`, `RETRIEVAL_CACHE_DIR`.
- `core/config.py`, `retrieval/config.py`, `query_understanding/kb_grounding.py`
  switched to `paths.*` (eliminates every `parents[N]` guess in library code).
- Test files: `REPO_ROOT = parents[3]` → `parents[4]` + `/"src"` on sys.path.
- `router.py` `try/except ImportError` `sys.path` fallback deleted.
- `build_generated_kb.py` bootstrap updated for the new depth.
- Evaluation scripts: `parents[2]`→`parents[3]`, CWD literals
  `chatbot/retrieval_evaluation/` → `chatbot/evaluation/retrieval/`,
  `chatbot/query_understanding/evaluation/` → `chatbot/evaluation/query_understanding/`.
- `test_enrichment_ingestion.py` mock target updated.
- `test_text_to_sql.py` `text_to_sql` → `jiit_chatbot.text_to_sql` module ref.
- `test_evaluation.py` `EVAL_DIR`/`CHATBOT`/`REPO_ROOT` recalculated.

### Stage 5 — Lint clean-up (`ruff`, executed by `stage5_lint.py`)

- BOM stripped from 3 files.
- `ruff --fix` removed 55 unused imports (F401) and 13 mechanical fixes.
- Remaining 66 hand-fixed: 16 F841 dead locals (calls with side effects kept),
  1 F811 shadowed `has_db_credentials` property (second definition wins →
  removed the first, behaviour-identical), 11 E701/E702 one-liners, 4 E741
  ambiguous names, 2 B023 loop-variable bindings, 2 B007 unused loop vars.
- 1 mid-file `import threading` hoisted to the top of `sql_executor.py`.
- 29 legitimate E402 (`sys.path` bootstrap preceding imports in evaluation scripts
  and tests) handled via `[tool.ruff.lint.per-file-ignores]` in `pyproject.toml`.
- Final: `ruff check chatbot` → **All checks passed!**

### Stage 6 — Documentation (`stage6_notes.py` + manual)

- `requirements.txt` deleted; `pyproject.toml` `[project.dependencies]` is the
  single source of truth.
- `pyproject.toml` carries `[tool.pytest.ini_options] pythonpath = ["src", "."]`
  and `[tool.ruff]` config.
- `README.md` rewritten for the new tree (layout, module map, run/test commands).
- `END_TO_END_SETUP.md` and `BACKEND_REPORT.md` commands updated to
  `python -m uvicorn jiit_chatbot.api.app:app --app-dir chatbot/src --port 8001`
  and `python -m pytest chatbot/tests`.
- `docs/architecture/query-understanding.md` paths updated.
- Evaluation READMEs (`evaluation/retrieval/`, `evaluation/text_to_sql/`) updated.
- Historical reports annotated with a "pre-refactor layout" note.
- `core/paths.py` added as the single source of repo/KB/cache path resolution.

### Stage 7 — Baseline verification after refactor

- `python -m pytest chatbot/tests -q` → **237 passed, 1 skipped** (matches baseline
  exactly).
- `python -m ruff check chatbot` → All checks passed!
- Retrieval benchmark sha256 unchanged:
  `09ee25bf61bb077aed89323aac80574ca9de60c9767533a534587f04a64f94e5`.
- SQL benchmark `--check`: 92 questions, 0 warnings.
- Frontend `npm run build`: exit 0 (310 modules).

### Stage 8 — Full regression and smoke test

- Old backend process (port 8001, old structure) stopped.
- Backend restarted from the new structure:
  `python -m uvicorn jiit_chatbot.api.app:app --app-dir chatbot/src --host 127.0.0.1 --port 8001`
  with `CHATBOT_ENABLED=true`, `CHATBOT_SQL_EXECUTION_ENABLED=true`, user
  `jiit_chatbot_ro` → `/healthz` returns
  `{"status":"ok","enabled":true,"execution_enabled":true,"db_role_check":{"ok":true,"role":"jiit_chatbot_ro","issues":[]}}`.
- 10-question smoke across Verified / Ambiguous / Unsupported / hybrid kinds:
  all returned the expected `Kind` and executed SQL where applicable.
- `npm run build`: exit 0.

### Stage 9 — Final audit

- Stale-path scan: no remaining `retrieval_engine/`, `retrieval_evaluation/`,
  `backend/` literals in library/test code (only historical docs + the
  deliberately preserved provenance keys in `ingestion.py` and the manifest).
- Provenance keys `src/jiit_chatbot/retrieval/{ingestion,enrichment,models}.py`
  and the manifest's `generator` label repointed; chunk-content hashes untouched.
- Circular-import check: `python -c "import jiit_chatbot.api.app"` succeeds; import
  graph is acyclic (`api → core, orchestration → query_understanding, retrieval, text_to_sql`).
- No secrets committed; `.env` not tracked.
- No empty directories created; `providers/`, `shared/`, `routes/` not created.

## 7. Rollback

Pre-refactor backup: `C:\Users\HP\AppData\Local\Temp\opencode\chatbot_backup_before_refactor.zip`
(2.4 MB, taken before any move). Restore with `unzip` into the repo root.
Working branch: `feature/chatbot-refactor` (cut from `feature/chatbot-rebuild`).
Nothing committed or pushed; all chatbot changes remain untracked.

---

**Final verdict: REFACTORING COMPLETE — ALL REGRESSIONS PASSED**

