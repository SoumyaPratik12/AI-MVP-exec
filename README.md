# AI Executive Decision System - Executive Intelligence MVP

A Python service that ingests system and product metrics, runs OpenAI-powered CTO and
CPO agents, compiles a recommendation package for human CEO review, stores run history,
and now includes audit logging, a knowledge-document layer, Postgres-ready migration
scaffolding, and a separate React frontend shell.

## Runtime Entry Points

- `backend_app.py`: canonical FastAPI backend
- `api/app.py`: compatibility alias to `backend_app`
- `main.py`: CLI runner
- `frontend/`: React dashboard shell
- `alembic/`: migration scaffold for SQLite or Postgres

## Quickstart

Install backend dependencies:

```bash
pip install -r requirements.txt
```

Copy env template:

```bash
cp .env.example .env
```

Run backend locally:

```bash
python scripts/run_migrations.py
python -m uvicorn backend_app:app --reload
```

Open the built-in HTML dashboard:

```text
http://127.0.0.1:8000/dashboard
```

## Frontend Shell

The repo now includes a React dashboard shell under [frontend/package.json](/c:/ai_exec_mvp/frontend/package.json).

Start it with:

```bash
cd frontend
npm install
npm run dev
```

The frontend expects the backend at `http://127.0.0.1:8000` by default.

## Productization Additions

### Security and governance

- optional API key protection via `APP_API_KEY`
- role gating for mutating actions via `WRITE_ALLOWED_ROLES`
- audit log persistence for runs, approvals, overrides, execution, and knowledge ingestion

### Knowledge layer foundation

- `knowledge_documents` and `knowledge_chunks` tables
- API endpoints to add, list, and search knowledge documents
- contextual runs can pull matching knowledge snippets into the orchestration context

### Persistence and migrations

- Postgres-ready dependency set with `psycopg`
- Alembic scaffold under [alembic/env.py](/c:/ai_exec_mvp/alembic/env.py)
- baseline migration in [20260320_000001_initial_productization.py](/c:/ai_exec_mvp/alembic/versions/20260320_000001_initial_productization.py)

## API Endpoints

Core execution:

- `GET /health`
- `GET /auth/config`
- `POST /runs/execute`
- `POST /runs/contextual`
- `POST /runs/upload`
- `GET /runs`
- `GET /runs/{id}`
- `GET /runs/{id}/reports`
- `POST /runs/{id}/approve`
- `POST /runs/{id}/reject`
- `POST /runs/{id}/override`
- `POST /runs/{id}/execute`

Governance and knowledge:

- `GET /audit-logs`
- `POST /knowledge/documents`
- `GET /knowledge/documents`
- `GET /knowledge/documents/{id}`
- `GET /knowledge/search`
- `GET /frontend`

## Docker

The compose setup now includes Postgres plus the API service:

```bash
docker compose up --build
```

## Tests

Run the backend test suite:

```bash
python -m unittest tests.test_backend
```

## Example PowerShell Calls

Create a mock run:

```powershell
Invoke-RestMethod -Method POST -Uri "http://127.0.0.1:8000/runs/execute" -Headers @{"X-Actor-Name"="CEO";"X-Actor-Role"="CEO"} -ContentType "application/json" -Body '{"mock_mode": true, "save_artifact": false}'
```

Create a knowledge document:

```powershell
Invoke-RestMethod -Method POST -Uri "http://127.0.0.1:8000/knowledge/documents" -Headers @{"X-Actor-Name"="CEO";"X-Actor-Role"="CEO"} -ContentType "application/json" -Body '{"domain":"product","source_type":"support_ticket","title":"Onboarding friction","content":"Users report confusion in onboarding.","tags":["onboarding","support"]}'
```

List audit logs:

```powershell
Invoke-RestMethod -Method GET -Uri "http://127.0.0.1:8000/audit-logs" -Headers @{"X-Actor-Name"="CEO";"X-Actor-Role"="CEO"}
```
