# JIIT Placement

Single repository for the JIIT placement system: the React front end, the
ASP.NET Core API, and the mail/pipeline service, consolidated from three
separate repositories so one clone, one build and one history cover the
whole product.

## Layout

| Path | What it is |
|---|---|
| `frontend/` | React 19 + Vite + TypeScript SPA. Talks only to the API's `/api/*` routes. |
| `backend/` | ASP.NET Core 10 API (`JIITPlacement`). Owns authentication, the public/admin REST surface, document storage and the three supervised background workers. |
| `services/placement_pipeline/` | Python service: IMAP watcher, email parsing, classification/extraction and the FastAPI side used by the pipeline's own tooling. Talks to PostgreSQL directly. |
| `docs/` | Architecture and cross-check notes for the whole workspace. |

No `/shared` or `/scripts` directory: nothing is shared between the three
stacks (TypeScript, C#, Python), and every script belongs to the component
that runs it (`frontend/` uses npm scripts, `backend/` uses `dotnet`, the
pipeline keeps `services/placement_pipeline/scripts/`).

## How the pieces connect

```
browser ──> frontend (Vite, :5173)
                └── /api/* ──> backend (:5104)
                                 ├── PostgreSQL (jiit_placement)
                                 ├── SuperSet portal
                                 └── supervises ──> services/placement_pipeline
                                                      └── IMAP mailbox → PostgreSQL
```

- The front end never talks to the pipeline directly; it reads rows the
  pipeline and the API both write to PostgreSQL.
- The API's worker supervisor starts/stops `scripts/watch_mail.py` from the
  pipeline's working directory (`Workers:Imap:WorkingDirectory`, which
  resolves from the repository layout when it is not configured).

## Getting started

Each component keeps its own example environment file — copy it and fill in
real values. Nothing here is committed with secrets.

```bash
# frontend
cd frontend && cp .env.example .env   # sets VITE_API_BASE_URL
npm install && npm run dev            # :5173

# backend
cd backend && cp appsettings.example.json appsettings.json
#   .env.example documents the `Section__Key` names only: the API reads process
#   environment variables, not a .env file. Set them in your launcher/shell.
dotnet run                           # :5104

# pipeline
cd services/placement_pipeline && cp .env.example .env
pip install -r requirements.txt
pip install -e .                # exposes the `placement_pipeline` package
python scripts/watch_mail.py
```

`appsettings.json`, `.env`, `credentials.json` and `token.json` are ignored
by git at every level. The example files carry empty or placeholder values
only.

## Checks

```bash
cd frontend               && npx tsc --noEmit && npx vite build
cd backend                && dotnet build
cd services/placement_pipeline && python -m pytest
```

## Git history

The three original repositories are grafted into this one: `origin/frontend`,
`origin/main` and `origin/backend` are the pre-consolidation branches, and
their tips are parents of the import commits here, so
`git log --oneline --graph` still shows the original line of development.
