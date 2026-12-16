# AgentInsure

Stage 1 foundation and Stage 2 RAG pipeline for an AI-powered insurance voice-and-chat assistant. The RAG stage provides PDF ingestion, clause-aware chunking, embeddings, persistent FAISS retrieval, grounded question answering, citations, and retrieval evaluation. It intentionally does not include LangGraph, voice processing, recommendation ranking, or frontend business workflows.

## Requirements

- Python 3.11
- Node.js 20+ and npm
- Docker Desktop with Compose

## Run locally

Copy `.env.example` to `.env` and set a private local PostgreSQL password. Never commit `.env`.

Install backend dependencies in a Python 3.11 virtual environment:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Start PostgreSQL, apply the initial Alembic migration, the two APIs, and the Vite shell:

```powershell
docker compose up --build
```

The API is available at `http://localhost:8000`, the CRM at `http://localhost:8001`, and the frontend at `http://localhost:5173`. Interactive API docs are available at `/docs` on both APIs.

## Stage 2 live workflow

Create or place a PDF under `data/raw/policies`, then upload it with an absolute Windows path:

```powershell
curl.exe -F "file=@C:\Users\Admin\Music\Agentinsure\data\raw\policies\agentinsure_health_policy.pdf" `
  -F "insurer=Agent Insure" `
  -F "product_name=Complete Health Shield" `
  -F "insurance_type=health" `
  http://localhost:8000/api/v1/documents/upload
```

Then open `http://localhost:5173` to use the RAG document upload, search, and question panel. Swagger is available at `http://localhost:8000/docs`.

The initial database schema is included as an Alembic migration and is applied by the Compose `migrate` service. When running the API processes outside Compose, apply it manually:

```powershell
$env:DATABASE_URL = "postgresql+psycopg://agentinsure:your-local-password@localhost:5432/agentinsure"
alembic upgrade head
```

For later model changes, create a migration with `alembic revision --autogenerate -m "describe change"` and review it before applying.

The Compose stack shares PostgreSQL between services. It does not expose customer data or credentials in source; configure actual secret values only in local environment files or a secret manager.

## API endpoints

Both services expose `GET /api/v1/health`, which checks database connectivity.

Mock CRM endpoints:

- `POST /api/v1/leads` and `PATCH /api/v1/leads/{lead_id}`
- `POST /api/v1/interactions`
- `POST /api/v1/callbacks`
- `POST /api/v1/renewals`
- `GET /api/v1/claims/{claim_number}`

## Tests

The unit tests use an isolated in-memory SQLite database and do not require a running PostgreSQL server:

```powershell
pip install -r requirements.txt
pytest
```

## Architecture

- `apps/web`: minimal React/Vite/Tailwind project shell; no business functionality.
- `apps/services/api`: versioned public FastAPI application.
- `apps/services/crm_mock`: separate CRM FastAPI application and business operations.
- `apps/services/core/agentinsure_core`: shared environment settings, SQLAlchemy models/session, Pydantic schemas, logging, errors, and Alembic environment.
- `apps/services/agents`: empty extension points for later orchestration, voice, recommendation, and CRM integrations.
- `data`: empty raw, processed, indexes, and evaluation data locations.
- `tests`: API foundation and CRM tests.
