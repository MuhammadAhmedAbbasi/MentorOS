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
python scripts/seed_exercises.py     # install 10 authored math exercises (safe to re-run)
python scripts/seed_learning_patterns.py # install 4 Day 8 pattern exercises and catalog entries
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
the persisted student message and a structured teaching decision. Conversation turns
do not generate a teaching response. The UUID header is rejected
outside `APP_ENV=development` and is not production authentication.

### Day 6 exercises and answers

Request an authored exercise with `POST /api/v1/sessions/{session_id}/exercises`:

```json
{"topic_code":"linear_equations","difficulty":4}
```

The response contains an `assignment_id`, public question, and exercise identifier.
The server selects the exercise and keeps its reference answer private. Resume a
session to retrieve its `active_assignment_id`, or repeat the assignment request
to retrieve the existing question without creating another message.

Submit to `POST /api/v1/sessions/{session_id}/answer` using the returned assignment ID
and a new UUID `submission_id` for each new answer:

```json
{"assignment_id":"<returned UUID>","submission_id":"<new UUID>","answer":"x = 3"}
```

Results are `correct`, `incorrect`, or `ambiguous`, with an attempt ID, bounded
reason code, and Day 7 `mastery` metadata. Retry the same submission with the same UUID and identical
payload to receive the same result without another attempt. An ambiguous result
keeps the assignment active for clarification with a new submission ID. Correct or
incorrect evaluation completes it; a subsequent exercise request creates a new
assignment. Answer intent on the conversation endpoint is rejected; use `/answer`.

The evaluator accepts exact integers, decimals, fractions, arithmetic, polynomials
in `x`, `y`, `z`, and configured numeric assignments such as `x=3`. Functions,
general equations, symbolic denominators, root sets, percentages as notation,
scientific notation, and LaTeX are currently unsupported and yield `ambiguous`.
It checks mathematical equivalence, without enforcing a particular written form or
applying floating-point tolerances. Each worker has a 1–30 second admission/startup/
evaluation budget (`SYMPY_TIMEOUT_SECONDS`, default 5), a bounded grammar, and a
terminable process; Unix additionally imposes CPU/memory limits. Windows uses grammar
limits and process termination. Day 7 connects evaluated attempts to mastery and
auditable evidence, as described below.

### Day 7 mastery and progress

For a new student, one correct difficulty-4 answer with no hints changes the heuristic
score from `0.000` to `0.080`. An incorrect answer reduces the score; ambiguous
answers leave both the score and the count of decisive attempts unchanged. The
answer response includes the original per-attempt change, even on a later retry.
Scores use exact Decimal arithmetic and are serialized as decimal strings.

Read the current student's topic progress with
`GET /api/v1/progress/math/linear_equations`. `mastery_score` is `null` when no
correct/incorrect evidence exists, including after ambiguous attempts. Progress
persists across sessions and process restarts. Conversation messages such as
"I understand" cannot change mastery.

Read the audit with `GET /api/v1/progress/math/linear_equations/history?limit=20`.
Entries are ordered newest first and include prior/new scores, the policy version,
and structured scoring evidence. Page older results using the returned
`next_before_sequence` as `before_sequence`. The maximum page size is 50. Both
endpoints require the same development UUID header as sessions.

The scoring policy uses `+0.08` for correct and `−0.04` for incorrect, weighted by
difficulty, hints, and spaced correct performance, then clamps to `[0,1]` and rounds
to three decimals. See [the exact policy](docs/architecture/ai-workflow.md#implemented-on-day-7).
Legacy submissions are not automatically backfilled; a replay with no historical
mastery audit returns `mastery: null`. This transparent heuristic is not a calibrated
probability of competence, and repeated authored questions can still earn credit.

### Day 8 misconception evidence and learning memory

The four additional authored exercises cover two possible error patterns: adding
fraction numerators/denominators separately and partial distribution in algebra.
The bounded evaluator compares a wrong response with authored signatures; it does
not infer a cause from every incorrect answer. The server prefers unseen exercises
for the current student before selecting by nearest difficulty.

One matching error creates an internal hypothesis at confidence `0.400`. Evidence
from a second distinct exercise raises it to `0.600` and makes the pattern available
to teaching decisions; further distinct exercises add `0.200`, capped at `0.900`.
Network retries and repeated attempts on the same exercise cannot add support.
Correct, ambiguous, and unmatched answers do not create misconception observations.
These confidence values are transparent policy scores, not calibrated probabilities.

Read confirmed patterns with
`GET /api/v1/progress/math/fractions/misconceptions?limit=20`. Use `next_after_id`
as `after_id` for another page (maximum 50 rows). Unconfirmed hypotheses are excluded.
Future turns default to a worked example when confirmed patterns exist; explicit
student requests, hint requests, and prerequisite review retain priority. This
selects an action; generated explanations remain Day 9 work.

Read structured assessment/mastery events with
`GET /api/v1/progress/learning-events?limit=20`, paging with `next_before_id` as
`before_id`. Observation events remain internal so a single-error hypothesis is
not revealed. Payloads contain identifiers, results, and scores—no answer text,
reference expressions, prompts, or full conversation history. All memory APIs remain
development-only and student-scoped. Events, observations, summaries, mastery,
attempts, and checkpoints commit together; retries cannot duplicate their effects.

Day 8 uses deterministic authored patterns; general LLM-assisted detection is deferred.
There is no automated resolution or confidence decay after later correct answers.
Deleting a student removes its memory; deleting a session removes its events and
attempt-linked support. If deletion leaves a stale summary, it is hidden until
support is recomputed. Existing legacy hypotheses are not promoted without the new
observation ledger. Schema upgrades may fail on invalid legacy topic/ownership rows;
the migration does not silently rewrite or delete such data.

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
mypy src/mentoros/domains/assessment src/mentoros/domains/tutoring src/mentoros/infrastructure/llm
```

## Day 4 Graph Development

```bash
python scripts/inspect_tutoring_graph.py
```

This synthetic run returns an intent route, diagnosis, and structured teaching
decision. For application-side invocation, construct `TutoringState` and call
`await build_tutoring_graph(loader).ainvoke(state.model_dump())` with a read-only,
authorized `ContextLoader`. This synthetic script has no persistence; the session
API adds PostgreSQL messages/checkpoints and Day 6 answer evaluation around the same
graph. Mastery updates and generated teaching responses remain later milestones.
See [the workflow design](docs/architecture/ai-workflow.md).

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
