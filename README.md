# Vidhya AI Assistant

Production-oriented, asynchronous **FastAPI** backend for a private agentic AI assistant:
JWT authentication, conversation history, token streaming (SSE), a tool-calling agent
runtime, long-term memory, and document RAG over PostgreSQL, Redis, and a local vector
store.

The project ships with an offline-capable default configuration (deterministic mock LLM,
hash embeddings, in-memory or local Chroma vectors), so it can be developed, tested, and
demoed without external API keys.

## Highlights

- **Async everywhere** - FastAPI, SQLAlchemy 2.0 (`asyncpg`), Redis, httpx.
- **Layered design** - routers -> services -> repositories -> models, with a composition
  root (`Container`) and request-scoped dependency injection.
- **Authentication** - bcrypt password hashing, access/refresh JWTs, refresh-token
  rotation, replay detection, per-user token versioning, logout-all.
- **Agentic chat** - a bounded orchestrator loop supports LLM tool calls with JSON-schema
  validated tools (`calculator`, `current_time`, `knowledge_search`, `remember_fact`).
- **RAG pipeline** - upload PDF/TXT/Markdown/HTML, extract, normalize, chunk, embed, store,
  retrieve with user/knowledge-base scoping, and persist citations on messages.
- **Long-term memory** - explicit CRUD memories plus fact extraction through a tool.
- **Consistent API** - one success/error envelope, request IDs, pagination metadata.
- **Operational hardening** - request size/time limits, rate limiting, trusted hosts, CORS,
  security headers, structured logging, health/readiness probes.
- **Database lifecycle** - Alembic migrations, PostgreSQL schema isolation, startup seeding
  (default public agent, built-in tools, optional admin bootstrap).
- **Tested offline** - 45 pytest tests covering auth, CRUD, streaming, RAG, agents, memory,
  admin flows, repositories, and pure utilities.

## Architecture

```text
HTTP client
   |
   v
Middleware: RequestID -> SecurityHeaders -> CORS -> TrustedHost -> RateLimit
            -> RequestSizeLimit -> RequestTimeout -> RequestLogging
   |
   v
API routers (/api/v1 + /health, /ready)
   |
   v
Services (auth, chat, agent, document, memory, usage, admin)
   |            |                 |                  |
   |            |                 |                  +--> PostgreSQL (repositories)
   |            |                 +--> Tools / AgentOrchestrator
   |            +--> RAG (chunk -> embedding -> vector store -> retrieval)
   +--> LLM provider (mock | OpenAI-compatible)
   |
   v
Redis (rate limits, cached reads) with in-process fallback
```

Request flow for chat:

1. Resolve the conversation, agent, and optional knowledge base for the current user.
2. Retrieve relevant chunks and inject them into the prompt (if RAG is enabled).
3. Load long-term memories and recent history, then call the LLM (or the agent orchestrator).
4. Persist user/assistant messages, citations, token usage, and execution steps.
5. Return a JSON response or stream `meta`/`token`/`done` SSE events.

## Repository layout

```text
agentic-ai/
  docker-compose.yml          # PostgreSQL, Redis, backend image
  backend/
    main.py                   # app factory and global app instance
    run.py                    # uvicorn entry point (reads .env)
    alembic/                  # async migration environment + versions
    src/
      api/                    # dependencies + v1 routers
      agents/                 # orchestrator and built-in agent definitions
      chunking/               # text normalization and chunking
      core/                   # settings, container, security, middleware, logging
      database/               # engine, session factory, Base
      embeddings/             # hash and sentence-transformers providers
      ingestion/              # PDF/TXT/MD/HTML text extraction
      llm/                    # provider interface, mock and OpenAI clients
      models/                 # SQLAlchemy models
      prompts/                # system/agent prompt builders
      repositories/           # persistence layer (flush-only, service commits)
      retrieval/              # RAG orchestration and citation assembly
      schemas/                # Pydantic request/response models
      services/               # business logic and unit-of-work boundaries
      tools/                  # tool base class, registry, built-in tools
      utils/                  # storage, hashing, tokens, text helpers
      vectordb/               # memory and Chroma vector stores
    tests/                    # offline API, unit, and repository tests
    requirements.txt          # runtime dependencies
    requirements-dev.txt      # test/lint dependencies
    requirements-ml.txt       # optional sentence-transformers stack
```

## Prerequisites

- Python **3.13** (3.11+ should work, but 3.13 is the supported target).
- Docker Desktop (recommended for PostgreSQL and Redis).
- No OpenAI key is required for the default `mock` provider.

## Quick start (local backend + Docker infrastructure)

```powershell
# 1. Install dependencies
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt -r requirements-dev.txt

# 2. Create configuration
Copy-Item .env.example .env
# Edit .env:
#   JWT_SECRET_KEY=<python -c "import secrets; print(secrets.token_urlsafe(48))">
#   DB_PASSWORD=<your local password>
#   DB_PORT=5434
#   REDIS_URL=redis://localhost:6380/0

# 3. Start infrastructure (compose reads the password from backend/.env)
cd ..
docker compose --env-file backend/.env up -d postgres redis

# 4. Apply migrations
cd backend
python -m alembic upgrade head

# 5. Run the API
python run.py
```

The API is served at `http://127.0.0.1:8000` with interactive docs at
`http://127.0.0.1:8000/docs`. If port 8000 is already in use, set `SERVER_PORT=8010`
in `backend/.env`.

### Run everything in Docker

```powershell
Copy-Item backend\.env.example backend\.env
# Set DB_PASSWORD and a strong JWT_SECRET_KEY in backend\.env first.
docker compose --env-file backend/.env up --build -d
```

The compose backend runs with `APP_ENV=production`, applies `alembic upgrade head` at
container start, connects to the `postgres`/`redis` service names, and publishes port
`${BACKEND_PORT:-8000}`. PostgreSQL and Redis are bound to loopback only (`5434` and
`6380` on the host) so local tools can use them without exposing them on the network.

Useful commands:

```powershell
docker compose --env-file backend/.env ps
docker compose --env-file backend/.env logs -f backend
docker compose --env-file backend/.env down        # stop, keep volumes
docker compose --env-file backend/.env down -v     # stop and delete all data
```

## Configuration

Configuration is loaded from environment variables and `backend/.env`. See
[`backend/.env.example`](backend/.env.example) for the full list. The most important
settings are:

| Group | Variables |
| --- | --- |
| Application | `APP_ENV`, `DEBUG`, `API_V1_PREFIX`, `DOCS_URL`, `BASE_URL` |
| Server | `SERVER_HOST`, `SERVER_PORT`, `SERVER_RELOAD` |
| Database | `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_SCHEMA`, `AUTO_CREATE_TABLES`, `DATABASE_URL_OVERRIDE` |
| Cache | `REDIS_URL`, `REDIS_ENABLED`, `CACHE_TTL_SECONDS` |
| Security | `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `JWT_ISSUER`, `ACCESS_TOKEN_EXPIRE_MINUTES`, `REFRESH_TOKEN_EXPIRE_DAYS`, `BCRYPT_ROUNDS`, `PASSWORD_MIN_LENGTH`, `ADMIN_EMAIL`, `ADMIN_PASSWORD` |
| HTTP protections | `CORS_ORIGINS`, `TRUSTED_HOSTS`, `RATE_LIMIT_*`, `REQUEST_TIMEOUT_SECONDS`, `MAX_REQUEST_SIZE_BYTES`, `MAX_UPLOAD_SIZE_MB` |
| LLM | `LLM_PROVIDER` (`mock` or `openai`), `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`, `LLM_TEMPERATURE`, `LLM_MAX_TOKENS`, `MAX_HISTORY_MESSAGES` |
| RAG | `EMBEDDING_PROVIDER` (`hash`/`sentence_transformers`), `EMBEDDING_MODEL`, `EMBEDDING_DIMENSION`, `VECTOR_STORE_PROVIDER` (`chroma`/`memory`), `CHROMA_PATH`, `RAG_TOP_K`, `RAG_CHUNK_SIZE`, `RAG_CHUNK_OVERLAP`, `RAG_MIN_CHUNK_SIZE` |
| Agents | `AGENT_MAX_STEPS`, `DEFAULT_AGENT_NAME` |
| Logging | `LOG_LEVEL`, `LOG_JSON`, `DOCUMENT_PROCESSING_BACKGROUND` |

Notes:

- `DB_SCHEMA` is optional for local PostgreSQL and ignored by SQLite test databases.
- `DATABASE_URL_OVERRIDE` is intended for tests or managed database URLs.
- `AUTO_CREATE_TABLES=True` is convenient in development but migrations are the source of
  truth; production deployments should set it to `False` (as compose does).
- Set `ADMIN_EMAIL`/`ADMIN_PASSWORD` only to bootstrap an administrator, then remove them.
- Installing `requirements-ml.txt` enables `EMBEDDING_PROVIDER=sentence_transformers`.

## API overview

Base prefix: `/api/v1`. All routes except registration/login/refresh require
`Authorization: Bearer <access_token>`.

| Area | Endpoints |
| --- | --- |
| Auth | `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /auth/me` |
| Chat | `POST/GET /chat/conversations`, `GET/PATCH/DELETE /chat/conversations/{id}`, `GET/POST /chat/conversations/{id}/messages`, `POST /chat/conversations/{id}/messages/stream` |
| Knowledge bases | `POST/GET /knowledge-bases`, `GET/PATCH/DELETE /knowledge-bases/{id}`, `POST/GET /knowledge-bases/{id}/documents` |
| Documents | `GET /documents`, `GET/DELETE /documents/{id}`, `POST /documents/{id}/reindex` |
| Agents | `POST/GET /agents`, `GET/PATCH/DELETE /agents/{id}`, `POST /agents/{id}/run`, `GET /agents/executions`, `GET /agents/tools` |
| Memories | `POST/GET /memories`, `GET/PATCH/DELETE /memories/{id}` |
| Usage | `GET /usage/summary` |
| Admin | `GET /admin/users`, `PATCH /admin/users/{id}/status`, `GET /admin/audit-logs` |
| Operations | `GET /health`, `GET /ready`, `GET /docs`, `GET /redoc`, `GET /openapi.json` |

Paginated endpoints accept `page` (default `1`) and `page_size` (`1..100`, default `20`)
and return `pagination: {page, page_size, total, total_pages}`.

### Response envelope

Success:

```json
{
  "success": true,
  "message": "OK",
  "data": {},
  "error": null,
  "request_id": "..."
}
```

Failure:

```json
{
  "success": false,
  "message": "Conversation not found",
  "data": null,
  "error": {"code": "not_found", "details": null},
  "request_id": "..."
}
```

Validation failures return `422` with `error.code = "validation_error"` and per-field
details. Every response carries `X-Request-ID`; incoming `X-Request-ID` headers are
propagated.

### Streaming chat

`POST /api/v1/chat/conversations/{id}/messages/stream` returns `text/event-stream`:

```text
event: meta
data: {"conversation_id": "...", "user_message_id": "...", "message_id": "..."}

event: token
data: {"delta": "Hello"}

event: done
data: {"message_id": "...", "conversation_id": "...", "status": "completed",
       "citations": [], "usage": {"provider": "mock", "model": "mock-1", ...}}
```

`done.status` can be `completed`, `stopped` (client disconnected), or `error`. Errors are
also emitted as an `error` event. Assistant output is persisted with the same content that
was streamed.

## Agents, memory, and RAG

- **Agent orchestration** - `AgentOrchestrator` runs a bounded loop (`AGENT_MAX_STEPS`):
  it calls the LLM with tool schemas, validates tool arguments, executes requested tools
  with a per-request `ToolContext`, appends observations, and asks the model for a final
  answer. Tool calls/results are stored as agent execution steps for auditing.
- **Agent visibility** - users own their agents; `is_public` agents are readable by other
  users but only the owner can modify or delete them. The seeded "General Assistant" is
  public and owned by the bootstrap/system user.
- **Memory** - memories are user-scoped rows with an optional key and importance score.
  The `remember_fact` tool lets agents store facts; relevant memories are injected into
  chat prompts.
- **RAG** - documents are owned through a knowledge base. On upload the file is validated
  and stored, text is extracted, normalized, chunked with overlap, embedded, and written to
  the configured vector store with `user_id`, `knowledge_base_id`, `document_id`, and
  `document_name` metadata. Retrieval filters by user (and knowledge base when bound to the
  conversation); citations include document name, chunk index, score, and snippet.
- **Processing modes** - with `DOCUMENT_PROCESSING_BACKGROUND=True` uploads return
  immediately and indexing runs in the background; set it to `False` for synchronous
  indexing (used by tests).

## Database and migrations

The initial migration creates 12 application tables plus `alembic_version` in the
configured schema (default `development`): `users`, `refresh_tokens`, `conversations`,
`messages`, `agents`, `agent_executions`, `tools`, `knowledge_bases`, `documents`,
`memories`, `usage_logs`, and `audit_logs`.

```powershell
cd backend
python -m alembic upgrade head
python -m alembic current
python -m alembic check                      # detect drift between models and migrations
python -m alembic revision --autogenerate -m "describe change"
```

The Alembic environment uses the async engine, creates the configured schema when missing,
sets `search_path`, and excludes `alembic_version` from autogenerate comparisons.

## Testing and linting

```powershell
cd backend
python -m pytest                 # 45 tests, no Postgres/Redis/OpenAI required
python -m pytest -k agents -v
python -m ruff check src tests main.py run.py alembic
python -m compileall -q src tests main.py run.py alembic
```

Tests use an in-memory SQLite database (shared async connection), the deterministic mock
LLM, hash embeddings, the in-memory vector store, and disabled Redis/rate limiting. The
same settings factory is used to build production/tests apps, so failures surface in the
same code paths as real requests.

## Security notes

- Never commit `.env` or real credentials; `.gitignore` excludes it and `env.txt` contains
  no secrets. Rotate any password or JWT secret that has ever been shared.
- Generate a unique `JWT_SECRET_KEY`; production mode rejects `change-me` placeholders.
- Access tokens are short-lived; refresh tokens rotate on every use and reuse revokes all
  sessions. Logout with `all_sessions=true` invalidates outstanding access tokens through
  `token_version`.
- Rate limiting is fixed-window and uses Redis when enabled, with an in-process fallback.
  The fallback is per-process, so multi-instance deployments should keep Redis healthy.
- Uploads are extension- and size-validated, stored outside the web root, and owned by the
  uploading user. Path traversal is prevented by discarding client paths.
- Compose binds PostgreSQL/Redis to `127.0.0.1` and runs the backend as a non-root user.
  Terminate TLS at a reverse proxy in production and restrict `CORS_ORIGINS`,
  `TRUSTED_HOSTS`, and `BASE_URL` to real domains.

## Known limitations / next steps

- The default LLM is a deterministic mock; configure `LLM_PROVIDER=openai` with a real
  endpoint/key for actual generation.
- Hash embeddings are lexical, not semantic. Install the ML extras and switch to
  `sentence_transformers` for production retrieval quality.
- Background document indexing uses in-process tasks, not a durable job queue (e.g.
  Celery/RQ). A restart can leave a document in a non-terminal state; reindex it.
- The in-memory vector store and Redis fallback are process-local; use Chroma/Redis-backed
  services for multi-instance deployments.
- Supported ingestion formats are PDF, plain text, Markdown, and HTML.
- There is no per-user quota enforcement yet; usage is recorded and summarized only.
