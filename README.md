# MentorOS

Agentic AI-powered personalized learning operating system. MentorOS provides every student with a persistent AI tutor that understands their learning history, tracks topic mastery, and adapts its teaching strategy across sessions.

## Project Status

**v0.1 — AI backend in active development.** Mathematics subject only. API-only (no frontend). See [docs/roadmap.md](docs/roadmap.md) for the 12-day plan.

---

## Prerequisites

- Python 3.12+
- Docker Desktop (for PostgreSQL)
- [Ollama](https://ollama.com) with `qwen3.5:9b` for future generated tutoring responses;
  the Day 4 graph, health endpoint, and unit tests do not require it

Pull the model before making real LLM calls:
```bash
ollama pull qwen3.5:9b
```

---

## Installation

```bash
# Clone the repository
git clone https://github.com/MuhammadAhmedAbbasi/MentorOS.git
cd MentorOS

# Create and activate a virtual environment
python -m venv mentorenv
# Windows
mentorenv\Scripts\activate
# macOS / Linux
source mentorenv/bin/activate

# Install the package and all dependencies
pip install -e ".[dev]"
```

---

## Environment Configuration

Copy `.env.example` to `.env` and review the values:

```bash
cp .env.example .env
```

Key variables:

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `postgresql+asyncpg://mentoros:mentoros@localhost:5433/mentoros` | Async PostgreSQL URL |
| `TEST_DATABASE_URL` | `postgresql+asyncpg://mentoros:mentoros@localhost:5433/mentoros_test` | Database used by `tests/test_database.py` |
| `LLM_PROVIDER` | `ollama` | Only `ollama` is implemented; other providers raise a clear error |
| `LLM_MODEL` | `qwen3.5:9b` | Model name for the chosen provider |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Local Ollama server |
| `LLM_TIMEOUT_SECONDS` | `60` | Per-attempt timeout, 1–300 seconds |
| `LLM_MAX_RETRIES` | `2` | Additional transient-failure attempts, 0–5 |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, or `ERROR` |

---

## Database (Docker)

Start PostgreSQL with the pgvector extension:

```bash
docker compose up -d
```

Verify it is healthy:
```bash
docker compose ps
```

Stop it:
```bash
docker compose down
```

Data is persisted in the `mentoros_pgdata` Docker volume between restarts.

The container publishes PostgreSQL on host port **5433**, so it does not clash with a natively installed PostgreSQL on 5432. Set `POSTGRES_HOST_PORT` to change it.

### Migrations and seed data

```bash
alembic upgrade head                 # create / update all tables
python scripts/seed_curriculum.py    # load the 10 mathematics topics (safe to re-run)
```

After changing ORM models, generate a migration and review it before applying:
```bash
alembic revision --autogenerate -m "describe the change"
```

After upgrading, create the sample mathematics curriculum before opening a session.
Session context is scoped to the authenticated development identity and subject.

### Session API (development stub identity only)

On Windows use the selector-loop launcher for the PostgreSQL checkpoint driver:

```powershell
python scripts/run_api.py
```

Provide a development UUID through `X-Student-Id`:

```http
POST /api/v1/sessions
Content-Type: application/json
X-Student-Id: 11111111-1111-4111-8111-111111111111

{"subject_code":"math"}
```

Resume with `GET /api/v1/sessions/{session_id}` and post a conversation turn to
`POST /api/v1/sessions/{session_id}/messages`, for example
`{"content":"Help me with fractions","topic_code":"fractions"}`. Turn results contain
the persisted student message and a structured teaching decision. Day 5 still does
not generate an assistant response or evaluate answers. The UUID header is rejected
outside `APP_ENV=development` and is not production authentication.

Rolling back revision `36aa5d9d7496` restores globally unique topic codes. Rollback
fails if different subjects now share a topic code; resolve those conflicts before
attempting it. PostgreSQL rolls back that migration atomically on failure. Perform
destructive migration checks only on disposable databases, as the migration tests do.

---

## Running the API

```bash
uvicorn mentoros.main:app --reload --host 0.0.0.0 --port 8000
```

Health check:
```bash
curl http://localhost:8000/api/v1/health
# {"status":"ok","version":"0.1.0"}
```

Interactive API docs: [http://localhost:8000/api/docs](http://localhost:8000/api/docs)

---

## Running Tests

Database tests need a separate test database (created once):
```bash
docker exec mentoros_db psql -U mentoros -d mentoros -c "CREATE DATABASE mentoros_test"
```

```bash
pytest -q
```
If PostgreSQL is unreachable locally, database tests are skipped. With `CI=true`,
connection failures fail the suite. Migration tests create and remove uniquely named
`mentoros_migration_*` databases on the test server, so the test role needs `CREATEDB`
permission. They never downgrade the development or existing test database.

Run just the deterministic tutoring and mocked LLM tests without PostgreSQL or Ollama:

```bash
pytest tests/test_tutoring.py tests/test_llm.py -q
```

Run with verbose output:
```bash
pytest tests/ -v
```

Run linting:
```bash
ruff check src tests scripts migrations
mypy src/mentoros/domains/tutoring src/mentoros/infrastructure/llm
```

## Day 4 Graph Development

```bash
python scripts/inspect_tutoring_graph.py
```

This synthetic run returns an intent route, diagnosis, and structured teaching
decision. For application-side invocation, construct `TutoringState` and call
`await build_tutoring_graph(loader).ainvoke(state.model_dump())` with a read-only,
authorized `ContextLoader`. No public tutoring endpoint is exposed yet. Persistence,
checkpointing, assessment, mastery updates, and generated responses remain later
milestones. See [the workflow design](docs/architecture/ai-workflow.md).

---

## Project Structure

```
src/mentoros/
├── api/              # FastAPI routes and dependency providers
├── core/             # Config, logging, exceptions (no domain logic)
├── domains/
│   ├── tutoring/     # LangGraph workflow, teaching strategies, prompts
│   ├── students/     # Student identity and profile
│   ├── curriculum/   # Subjects, topics, prerequisites
│   ├── assessment/   # Math evaluation (SymPy)
│   └── memory/       # Sessions, mastery, misconceptions
├── infrastructure/
│   ├── database/     # SQLAlchemy engine and session factory
│   ├── llm/          # LLM provider abstraction (Ollama / Anthropic)
│   └── vector_store/ # pgvector adapter (prepared for v0.2)
└── main.py           # FastAPI app factory
```

---

## Architecture Decisions

See [docs/decisions/](docs/decisions/) for Architecture Decision Records:
- [ADR-001 — Technology Stack](docs/decisions/ADR-001-technology-stack.md)
- [ADR-002 — LLM Provider Abstraction](docs/decisions/ADR-002-llm-provider-abstraction.md)
