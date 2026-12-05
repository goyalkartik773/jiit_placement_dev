# JIIT Placement Chatbot

Python backend for the JIIT placement assistant: query understanding, hybrid
retrieval over the placement knowledge base, and Text-to-SQL against the
placement database.

## Status

Backend implemented (HTTP + orchestration + controlled SQL execution behind a
feature flag). The API contract mirrors the previously documented shape
(`POST /api/chat`, `GET /api/chat/capabilities`, `{status, Message, Data}`
envelope, PascalCase fields) so the frontend widget calls it unchanged.

## Layout

```
chatbot/
├── src/jiit_chatbot/          Installable package (the application)
│   ├── api/                   FastAPI app, routes, lifespan
│   ├── core/                  Config, contracts, path resolution
│   ├── orchestration/         Chat orchestrator, answer generation
│   ├── query_understanding/   Intent, entities, session, ambiguity, routing
│   ├── retrieval/             BM25 + dense + RRF hybrid RAG, ingestion
│   └── text_to_sql/           Schema grounding, generation, validation,
│                              controlled execution, result processing
├── evaluation/                Benchmark suites and gold datasets
│   ├── query_understanding/   Intent / session / ambiguity evaluation
│   ├── retrieval/             Retriever benchmark, ablations, scripts/
│   └── text_to_sql/           SQL benchmark builder and metrics
├── tests/                     unit/ integration/ security/ regression/
├── docs/                      architecture/ and development/ notes
└── database-knowledge-base/   Authoritative KB artefacts
```

`src/` layout means the package is imported as `jiit_chatbot.*` everywhere;
`pyproject.toml` wires `src` onto the import path for pytest and installs.

### Module map (what used to live where)

| Before | After |
| --- | --- |
| `backend/app.py`, `config.py`, `contracts.py` | `src/jiit_chatbot/api/app.py`, `core/config.py`, `core/contracts.py` |
| `backend/orchestator.py`, `answer_generation.py` | `src/jiit_chatbot/orchestration/` |
| `query_understanding/` | `src/jiit_chatbot/query_understanding/` |
| `retrieval_engine/` | `src/jiit_chatbot/retrieval/` |
| `text_to_sql/` | `src/jiit_chatbot/text_to_sql/` |
| `retrieval_evaluation/` | `evaluation/retrieval/` |
| `*/evaluation/`, `*/tests/` | `evaluation/<domain>/`, `tests/<kind>/` |

See `docs/development/refactoring.md` for the full audit and decision log.

## Run locally

```bash
cd <repo-root>
pip install -e chatbot            # or: pip install -r requirements handled by pyproject
# make sure .env is populated (Gemini__ApiKey / QU_LLM_MODEL / CHATBOT_PG_*)
python -m uvicorn jiit_chatbot.api.app:app --app-dir chatbot/src \
    --host 127.0.0.1 --port 8001
```

Execution is disabled by default (`CHATBOT_SQL_EXECUTION_ENABLED=false`). To
enable it, configure a dedicated read-only PostgreSQL role and set the
`CHATBOT_PG_*` variables (see `.env.example`). Verify the role with:

```bash
python -c "import sys; sys.path.insert(0,'chatbot/src'); from jiit_chatbot.text_to_sql.sql_executor import verify_readonly_role; print(verify_readonly_role())"
```

## Tests

```bash
cd <repo-root>
python -m pytest chatbot/tests -q
```

Baseline: **237 passed, 1 skipped**.

## Benchmarks (must not change)

```bash
# Text-to-SQL benchmark: validate only, writes nothing
cd chatbot/evaluation/text_to_sql && python build_benchmark.py --check   # 92 questions, 0 warnings

# Retrieval benchmark integrity (gold dataset)
sha256(chatbot/evaluation/retrieval/benchmark_questions.json)
# 09ee25bf61bb077aed89323aac80574ca9de60c9767533a534587f04a64f94e5  (123 items)
```

## Deployment

The service is intentionally NOT wired into `docker-compose.yml` / `Caddyfile`
to preserve existing deployment compatibility. To expose it publicly, add a
`chatbot` service (same image family, uvicorn `jiit_chatbot.api.app:app` with
`--app-dir chatbot/src`) and a Caddy `handle /api/chat*` block pointing at it.
Until then it runs as a standalone service reachable on its own port.
