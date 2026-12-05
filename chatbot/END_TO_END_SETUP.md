# Chatbot End-to-End Setup

## Scope
This setup runs the existing JIIT Placement frontend and the Python chatbot backend. It does not create a second chatbot or frontend.

## Prerequisites
- Python 3.11+ (repo venv recommended)
- Node.js 18+
- PostgreSQL only for real SQL execution. SQL execution stays disabled by default.
- A Gemini API key (`Gemini__ApiKey` / `GEMINI_API_KEY` / `GEMINI_API_KEY_1..12`) for LLM routing, answer generation and Text-to-SQL. Without a key the backend still starts; LLM-dependent answers degrade to non-LLM paths.

## Backend (FastAPI chatbot)
From repo root:

```powershell
.\.venv\Scripts\Activate.ps1
pip install -e chatbot
python -m uvicorn jiit_chatbot.api.app:app --app-dir chatbot/src --host 127.0.0.1 --port 8001 --reload
```

Endpoints:
- `GET /healthz`
- `GET /readyz`
- `GET /api/chat/capabilities`
- `POST /api/chat`

`/healthz` reports `enabled`, `execution_enabled` and `db_role_check`. A healthy
execution-enabled instance looks like:

```json
{"status":"ok","enabled":true,"execution_enabled":true,
 "db_role_check":{"ok":true,"role":"jiit_chatbot_ro","issues":[]}}
```

If `db_role_check.ok` is `false`, generated queries are never executed.

## Frontend (existing Vite app)
From `frontend/`:

```powershell
npm install
$env:VITE_CHATBOT_API_BASE_URL="http://127.0.0.1:8001"
npm run dev
```

`VITE_CHATBOT_API_BASE_URL` is optional; if omitted, chat uses `VITE_API_BASE_URL` and then same-origin. Do not hardcode localhost in components.

## Environment
Copy `.env.example` values into `.env` as needed. Relevant chatbot variables:

- `CHATBOT_ENABLED`
- `CHATBOT_CORS_ORIGINS`
- `CHATBOT_SQL_EXECUTION_ENABLED` (default false)
- `CHATBOT_DATABASE_HOST|PORT|NAME|USER|PASSWORD` or `CHATBOT_PG_*` aliases
- `CHATBOT_SQL_STATEMENT_TIMEOUT_MS`
- `CHATBOT_SQL_MAX_ROWS`
- `CHATBOT_SQL_MAX_PAYLOAD_BYTES`
- `CHATBOT_SQL_CONNECTION_TIMEOUT_SECONDS`
- `CHATBOT_SQL_MAX_CONCURRENT_EXECUTIONS`
- `CHATBOT_PG_REQUIRE_READONLY_ROLE`

## Read-only DB role (required before enabling execution)
Do not auto-create roles at startup. Create a dedicated read-only role manually, for example:

```sql
CREATE ROLE jiit_chatbot_ro LOGIN PASSWORD 'replace-me';
GRANT CONNECT ON DATABASE jiit_placement TO jiit_chatbot_ro;
GRANT USAGE ON SCHEMA public, hist TO jiit_chatbot_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO jiit_chatbot_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA hist TO jiit_chatbot_ro;
ALTER ROLE jiit_chatbot_ro SET default_transaction_read_only = on;
```

Verify effective permissions before enabling execution. The app checks role flags and write grants; execution remains blocked if verification fails.

Verified on this machine: `verify_readonly_role` returns
`{'ok': True, 'role': 'jiit_chatbot_ro', 'issues': []}`; a `DELETE` attempt fails with
`cannot execute DELETE in a read-only transaction` while reads succeed.

## Enable SQL execution (optional, disabled by default)

```powershell
$env:CHATBOT_ENABLED='true'
$env:CHATBOT_SQL_EXECUTION_ENABLED='true'
$env:CHATBOT_DATABASE_HOST='localhost'
$env:CHATBOT_DATABASE_PORT='5432'
$env:CHATBOT_DATABASE_NAME='jiit_placement'
$env:CHATBOT_DATABASE_USER='jiit_chatbot_ro'
$env:CHATBOT_DATABASE_PASSWORD='***'
$env:CHATBOT_CORS_ORIGINS='http://localhost:5173,http://127.0.0.1:5173'
python -m uvicorn jiit_chatbot.api.app:app --app-dir chatbot/src --host 127.0.0.1 --port 8001
```

With execution disabled, answers still state the validated tables but never claim a
row count, and never fabricate an execution result.

## CORS
Set `CHATBOT_CORS_ORIGINS` to the actual frontend origin(s), comma-separated. Default includes `http://localhost:5173`.

## Smoke tests
With backend running:

```powershell
Invoke-RestMethod http://127.0.0.1:8001/healthz
Invoke-RestMethod http://127.0.0.1:8001/api/chat/capabilities
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8001/api/chat -ContentType 'application/json' -Body '{"Message":"What CGPA is required for Amazon?"}'
```

Expected response envelope (PascalCase fields inside `Data`):

```json
{"status":"success","Message":null,"Data":{"Kind":"Verified","Intent":"INT-005",
 "Text":"...","Session":"2026-27","AnswerSource":"hybrid","SqlMetadata":{...},
 "RequestId":"..."}}
```

Execution-disabled behavior is expected unless SQL execution is safely enabled and DB role verification passes.

## Frontend verification checklist
Open `http://localhost:5173`, press **Open Placement Assistant** and confirm:

1. Suggestion chips submit and render a **Verified** answer with a SQL table.
2. `Sources` disclosure expands to chunk ids only (no ids inside the answer text).
3. Ambiguous questions show **Clarification needed** with readable buttons that route
   to a real answer.
4. Out-of-domain questions (`What is the weather in Noida today?`) return **Unsupported**.
5. PII questions (`email and phone number of students placed at Google`) return
   **Unsupported**.
6. Stopping the backend shows a readable error with a **Retry** button; restarting the
   backend and pressing Retry recovers the answer.
7. While a request is in flight the input and Send button are disabled (no duplicate
   requests); one `POST /api/chat` per user message.
8. No chatbot console errors. (`localhost:5104` connection errors are the unrelated
   .NET API, not the chatbot.)

## Tests
```powershell
.\.venv\Scripts\python.exe -m pytest chatbot/tests -q
cd frontend; npm run build
```

Baseline: **237 passed, 1 skipped**. `npm run build` runs `tsc --noEmit` first.

## Benchmarks (must not change)

```powershell
# Text-to-SQL benchmark: validate only, writes nothing
cd chatbot/evaluation/text_to_sql; python build_benchmark.py --check   # 92 questions, 0 warnings

# Retrieval benchmark integrity
python -c "import hashlib,pathlib;print(hashlib.sha256(pathlib.Path('chatbot/evaluation/retrieval/benchmark_questions.json').read_bytes()).hexdigest())"
# 09ee25bf61bb077aed89323aac80574ca9de60c9767533a534587f04a64f94e5  (123 items)
```

## Evaluation

```powershell
python chatbot/evaluation/text_to_sql/run_evaluation.py --tag e2e_full
python chatbot/evaluation/text_to_sql/compute_metrics.py --results chatbot/evaluation/text_to_sql/results/e2e_full_results.jsonl --tag e2e_full
```

The run reports live-vs-cache attribution, e.g.
`"prompts": 70, "cache_hits": 4, "live_calls": 66, "failures": {"HTTP 429": 2}`.
Gemini free tier allows ~20 requests/day per model; the client falls back across
`GEMINI_MODEL_CANDIDATES` on 404/429/5xx, so quota exhaustion degrades rather than fails.

## Notes
- Port 8001 is the canonical port used by `frontend/.env.development`.
- PowerShell `Set-Content -Encoding UTF8` writes UTF-16LE and breaks Sass/Python; write
  text files as UTF-8 bytes instead.
- Always set `$env:PYTHONIOENCODING='utf-8'` for Python output in PowerShell.
